#!/usr/bin/env python3
"""Pack transparent PNG artwork onto one or more sticker sheets."""
import argparse
import json
import math
import random
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.signal import fftconvolve

from clean_stickers import has_solid_background
from compose import load_artwork, positive, nonnegative, scale_artwork

MASK_PPM = 4  # Model the contour on a sub-millimetre grid.
PREVIEW_PPM = 5


def load_calibration(path, files, short, sheet, sizes):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") not in (1, 2):
        raise ValueError(f"{path}: expected calibration version 1 or 2")
    version = data["version"]
    if version == 1 and (sizes or short is None or data.get("short_mm") != short):
        raise ValueError(f"{path}: calibration short_mm must match the fixed artwork size")
    if version == 2 and short is None and not sizes:
        raise ValueError(f"{path}: measured contours require fixed artwork sizes")
    entries = data.get("motifs")
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{path}: expected a nonempty motifs list")

    contours = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
            raise ValueError(f"{path}: every motif needs an artwork file")
        artwork = (path.parent / entry["file"]).resolve()
        angle = entry.get("angle")
        points = entry.get("points_mm")
        if artwork not in files:
            raise ValueError(f"{path}: calibrated artwork is not a packing input: {artwork}")
        if version == 2 and entry.get("short_mm") != sizes.get(artwork, short):
            raise ValueError(f"{path}: calibration short_mm must match the fixed size for {artwork}")
        if type(angle) is not int or not 0 <= angle < 360:
            raise ValueError(f"{path}: expected an integer angle from 0 to 359 for {artwork}")
        if not isinstance(points, list) or len(points) < 3 or any(
            not isinstance(point, list) or len(point) != 2 or any(
                type(value) not in (int, float) or not -max(sheet) <= value <= max(sheet)
                for value in point
            )
            for point in points
        ):
            raise ValueError(f"{path}: expected at least three finite, in-range [x, y] points for {artwork}")
        area = math.fsum(
            x * next_y - y * next_x
            for (x, y), (next_x, next_y) in zip(points, points[1:] + points[:1])
        )
        if area == 0:
            raise ValueError(f"{path}: zero-area polygon for {artwork} at {angle} degrees")
        by_angle = contours.setdefault(artwork, {})
        if angle in by_angle:
            raise ValueError(f"{path}: duplicate calibration for {artwork} at {angle} degrees")
        by_angle[angle] = points
    return contours


def load_sizes(path, files):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise ValueError(f"{path}: expected an object mapping artwork paths to short sides in mm")
    sizes = {}
    for name, size in data.items():
        artwork = (path.parent / name).resolve()
        if artwork not in files or artwork in sizes:
            raise ValueError(f"{path}: unknown or repeated packing input: {artwork}")
        if type(size) not in (int, float) or not 0 < size <= 1000:
            raise ValueError(f"{path}: expected a short side between 0 and 1000 mm for {artwork}")
        sizes[artwork] = size
    missing = files - sizes.keys()
    if missing:
        raise ValueError(f"{path}: missing sizes for " + ", ".join(sorted(str(item) for item in missing)))
    return sizes


class Sticker:
    def __init__(self, path, contours=None, fixed_short=None, measured_only=False):
        self.path = path
        self.image = load_artwork(path)
        self.width, self.height = self.image.size
        self.masks = {}
        self.contours = contours or {}
        self.fixed_short = fixed_short
        self.measured_only = measured_only

    def mask(self, short, angle, border, smooth, half_gap):
        if angle in self.masks:
            return self.masks[angle]

        image = scale_artwork(self.image, short, angle, MASK_PPM)
        measured = self.contours.get(angle)
        alpha = np.asarray(image.getchannel("A")) > 8
        if not alpha.any():
            return None

        def grow(mask, radius):
            return ndi.distance_transform_edt(~mask) <= radius * MASK_PPM

        if measured is None:
            padding = int(np.ceil((border + smooth + half_gap) * MASK_PPM)) + 4
            left_pad = top_pad = padding
            alpha = np.pad(alpha, padding)
            contour = ndi.binary_fill_holes(grow(alpha, border))
            if smooth:
                closed = ndi.distance_transform_edt(grow(contour, smooth)) > smooth * MASK_PPM
                contour |= closed
            occupied = contour
        else:
            # The display measurement is already in its final orientation and includes the cut offset.
            points = [
                (round(image.width / 2 + x * MASK_PPM), round(image.height / 2 + y * MASK_PPM))
                for x, y in measured
            ]
            xs, ys = zip(*points)
            padding = int(np.ceil(half_gap * MASK_PPM)) + 4
            left_pad = padding + max(0, -min(xs))
            top_pad = padding + max(0, -min(ys))
            right_pad = padding + max(0, max(xs) - image.width + 1)
            bottom_pad = padding + max(0, max(ys) - image.height + 1)
            alpha = np.pad(alpha, ((top_pad, bottom_pad), (left_pad, right_pad)))
            raster = Image.new("1", (alpha.shape[1], alpha.shape[0]))
            ImageDraw.Draw(raster).polygon([(x + left_pad, y + top_pad) for x, y in points], fill=1)
            contour = np.asarray(raster)
            occupied = contour | alpha

        # Reserve a sub-millimetre allowance for differences at export resolution.
        footprint = grow(occupied, half_gap + 1 / MASK_PPM)
        ys, xs = np.where(footprint)
        left, top = xs.min(), ys.min()
        crop = np.s_[top:ys.max() + 1, left:xs.max() + 1]
        stamp = footprint[crop]
        stamp = np.pad(stamp, [(0, -n % MASK_PPM) for n in stamp.shape])
        cells = stamp.reshape(
            stamp.shape[0] // MASK_PPM, MASK_PPM,
            stamp.shape[1] // MASK_PPM, MASK_PPM,
        ).any(axis=(1, 3))
        cx = (image.width / 2 + left_pad - left) / MASK_PPM
        cy = (image.height / 2 + top_pad - top) / MASK_PPM
        result = cells, cx, cy, image.width / MASK_PPM, image.height / MASK_PPM, contour[crop]
        self.masks[angle] = result
        return result


def pack(stickers, short, angles, sheet, radii, pages, allow_partial, rng, trial, deadline):
    def artwork_area(sticker):
        if sticker.fixed_short is not None:
            return sticker.fixed_short * sticker.fixed_short * max(sticker.width, sticker.height) / min(sticker.width, sticker.height)
        return sticker.width * sticker.height

    order = sorted(stickers, key=artwork_area, reverse=True)
    if allow_partial and pages is not None and trial == 1:
        order.reverse()
    elif trial:
        order.sort(key=lambda sticker: -artwork_area(sticker) * rng.uniform(0.5, 1.5))
    metric = rng.choice(("down", "across", "diagonal")) if trial else "down"
    width, height = map(int, sheet)
    boards = [np.zeros((height, width), dtype=np.float32)]
    layouts = [[]]
    unplaced = []
    limit = pages if pages is not None else len(stickers)

    for sticker in order:
        if time.monotonic() >= deadline:
            return None
        motif_short = sticker.fixed_short if sticker.fixed_short is not None else short
        candidates = []
        for angle in angles:
            if sticker.measured_only and angle not in sticker.contours:
                continue
            # At right angles, avoid rasterizing artwork that already exceeds the sheet.
            long_side = motif_short * max(sticker.width, sticker.height) / min(sticker.width, sticker.height)
            if long_side > np.hypot(width, height) + 1:
                continue
            if angle % 90 == 0:
                w, h = sticker.width, sticker.height
                if angle % 180:
                    w, h = h, w
                factor = motif_short / min(w, h)
                if w * factor > width + 0.25 or h * factor > height + 0.25:
                    continue
            mask = sticker.mask(motif_short, angle, *radii)
            if mask is not None and mask[0].shape[0] <= height and mask[0].shape[1] <= width:
                candidates.append((angle, mask))
        page_order = list(range(len(boards)))
        if trial % 2:
            page_order.sort(key=lambda i: len(layouts[i]))
        for index in page_order + ([len(boards)] if len(boards) < limit else []):
            best = None
            for angle, (cells, cx, cy, art_w, art_h, _) in candidates:
                h, w = cells.shape
                if index == len(boards) or not layouts[index]:
                    x = y = 0
                    score = 0
                else:
                    overlap = fftconvolve(boards[index], cells[::-1, ::-1], mode="valid")
                    ys, xs = np.where(overlap < 0.5)
                    if not len(xs):
                        continue
                    if metric == "down":
                        scores = ys * width + xs
                    elif metric == "across":
                        scores = xs * height + ys
                    else:
                        scores = (xs + ys) * height + ys
                    first = scores.argmin()
                    x, y, score = int(xs[first]), int(ys[first]), int(scores[first])
                rank = score, angle != 0, h * w
                if best is None or rank < best[0]:
                    best = rank, angle, x, y, cells, cx, cy, art_w, art_h
            if best is None:
                continue
            if index == len(boards):
                boards.append(np.zeros_like(boards[0]))
                layouts.append([])
            _, angle, x, y, cells, cx, cy, art_w, art_h = best
            h, w = cells.shape
            boards[index][y:y + h, x:x + w] += cells
            layouts[index].append(dict(
                file=str(sticker.path), name=sticker.path.name, angle=angle, short_mm=motif_short,
                art_w_mm=art_w, art_h_mm=art_h, cx_mm=x + cx, cy_mm=y + cy,
                x_mm=x, y_mm=y, _size=(w, h),
            ))
            if sticker.contours:
                layouts[index][-1]["cut_source"] = "measured" if angle in sticker.contours else "estimated"
            break
        else:
            if not allow_partial:
                return None
            unplaced.append(str(sticker.path))

    placed = len(stickers) - len(unplaced)
    if not placed:
        return None
    # An exact sheet count can also be achieved by moving whole placements to empty sheets.
    while pages is not None and len(layouts) < min(pages, placed):
        fullest = max(layouts, key=len)
        layouts.append([fullest.pop()])
    for layout in layouts:
        left = min(p["x_mm"] for p in layout)
        top = min(p["y_mm"] for p in layout)
        right = max(p["x_mm"] + p["_size"][0] for p in layout)
        bottom = max(p["y_mm"] + p["_size"][1] for p in layout)
        dx = (width - right - left) // 2
        dy = (height - bottom - top) // 2
        for placement in layout:
            placement["x_mm"] += dx
            placement["y_mm"] += dy
            placement["cx_mm"] += dx
            placement["cy_mm"] += dy
            del placement["_size"]
    return layouts, unplaced


def feasible(stickers, short, angles, sheet, radii, pages, tries, deadline, allow_partial):
    for sticker in stickers:
        sticker.masks.clear()
    rng = random.Random(1)
    best = None
    for trial in range(tries):
        if time.monotonic() >= deadline:
            break
        result = pack(stickers, short, angles, sheet, radii, pages, allow_partial, rng, trial, deadline)
        if result is None:
            continue
        if best is None or trial_quality(result) < trial_quality(best):
            best = result
        layouts, unplaced = result
        if not unplaced and (pages is not None or len(layouts) == 1):
            if not allow_partial or rotation_count(result) == 0 or 0 not in angles:
                break
    return best


def quality(result):
    layouts, unplaced = result
    return len(unplaced), len(layouts)


def rotation_count(result):
    layouts, _ = result
    return sum(placement["angle"] != 0 for layout in layouts for placement in layout)


def trial_quality(result):
    return (*quality(result), rotation_count(result))


def search(stickers, angles, args, radii):
    deadline = time.monotonic() + args.budget

    def fit(short):
        return feasible(stickers, short, angles, args.sheet, radii, args.pages, args.tries, deadline, not args.maximize_size)

    if args.short is not None:
        layout = fit(args.short)
        return (args.short, layout) if layout else None

    low, high = min(4.0, min(args.sheet)), min(args.sheet)
    first = fit(low)
    best = (low, first) if first else None
    while high - low > 0.25 and time.monotonic() < deadline:
        mid = (low + high) / 2
        result = fit(mid)
        if result:
            low, best = mid, (mid, result)
        else:
            high = mid
    return best


def render_preview(layout, sheet, radii, path, stickers):
    px = PREVIEW_PPM
    preview = Image.new("RGBA", (round(sheet[0] * px), round(sheet[1] * px)), "white")
    for p in layout:
        sticker = stickers[p["file"]]
        sticker.masks.clear()
        _, _, _, _, _, contour = sticker.mask(p["short_mm"], p["angle"], *radii)
        edge = contour & ~ndi.binary_erosion(contour)
        outline = Image.fromarray((edge * 255).astype("uint8"))
        outline = outline.resize(
            (round(outline.width * px / MASK_PPM), round(outline.height * px / MASK_PPM)),
            Image.Resampling.NEAREST,
        )
        preview.paste("#e000a3", (p["x_mm"] * px, p["y_mm"] * px), outline)
    for p in layout:
        artwork = scale_artwork(stickers[p["file"]].image, p["short_mm"], p["angle"], px)
        preview.alpha_composite(artwork, (
            round(p["cx_mm"] * px - artwork.width / 2), round(p["cy_mm"] * px - artwork.height / 2),
        ))
    preview.convert("RGB").save(path)


def sheet_size(value):
    try:
        width, height = map(float, value.lower().split("x"))
        if 1 <= width <= 1000 and 1 <= height <= 1000:
            return width, height
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use WIDTHxHEIGHT in mm (1 to 1000 per side)")


def angles_list(value):
    try:
        return list(dict.fromkeys(int(angle) % 360 for angle in value.split(",")))
    except ValueError:
        raise argparse.ArgumentTypeError("use a comma-separated list of integer angles") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="PNG files or folders of PNGs")
    parser.add_argument("--pages", type=int, help="requested number of nonempty sheets")
    sizing = parser.add_mutually_exclusive_group()
    sizing.add_argument("--short", type=positive, help="fixed artwork short side in mm (default: 50)")
    sizing.add_argument("--sizes", type=Path, help="JSON mapping every input file to its exact short side in mm")
    sizing.add_argument("--maximize-size", action="store_true", help="find a large common size that fits every input")
    parser.add_argument("--sheet", type=sheet_size, default="126x170", help="trimmed dimensions in mm")
    parser.add_argument("--border", type=nonnegative, default=4, help="estimated cut offset in mm")
    parser.add_argument("--gap", type=nonnegative, default=4, help="gap between estimated cuts in mm")
    parser.add_argument("--smooth", type=nonnegative, default=4, help="contour closing radius in mm")
    parser.add_argument("--calibration", type=Path, help="local measured cut polygons for fixed artwork sizes")
    parser.add_argument("--measured-only", action="store_true", help="pack only measured file, size and angle combinations")
    parser.add_argument("--angles", type=angles_list, default="0,90,180,270")
    parser.add_argument("--min-gain", type=nonnegative,
                        help="allow rotation in maximize-size mode for this relative size gain")
    parser.add_argument("--tries", type=int, default=12, help="packing attempts per candidate size")
    parser.add_argument("--budget", type=positive, default=30, help="seconds per search (upright and allowed angles)")
    parser.add_argument("--allow-rectangles", action="store_true",
                        help="pack solid rectangles after the user confirmed that they are not leftover backgrounds")
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    files = []
    for path in args.inputs:
        if path.is_dir():
            files.extend(sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() == ".png"))
        else:
            files.append(path)
    if not files:
        parser.error("no PNG files found")
    if args.maximize_size and args.pages is None:
        args.pages = 1
    if not args.maximize_size and args.short is None:
        args.short = 50.0
    if args.pages is not None and not 1 <= args.pages <= len(files):
        parser.error(f"--pages must be between 1 and the number of inputs ({len(files)})")
    if max(args.border, args.gap, args.smooth) > max(args.sheet):
        parser.error("cut border, gap and smoothing must be within the sheet dimensions")
    if args.measured_only and not args.calibration:
        parser.error("--measured-only requires --calibration")
    if args.tries < 1:
        parser.error("--tries must be positive")

    try:
        files = [path.resolve() for path in files]
        sizes = load_sizes(args.sizes, set(files)) if args.sizes else {}
        contours = load_calibration(args.calibration, set(files), args.short, args.sheet, sizes) if args.calibration else {}
        stickers = [Sticker(path, contours.get(path), sizes.get(path), args.measured_only) for path in files]
    except (OSError, ValueError) as error:
        parser.error(str(error))
    rectangles = [sticker.path.name for sticker in stickers
                  if has_solid_background(np.asarray(sticker.image.getchannel("A")))]
    if rectangles and not args.allow_rectangles:
        parser.error(f"solid rectangle, probably a leftover background: {', '.join(rectangles)}. Remove the background "
                     "in a working copy, or ask the user and pass --allow-rectangles if the rectangle is intended")
    radii = args.border, args.smooth, args.gap / 2
    upright = search(stickers, [0], args, radii) if 0 in args.angles else None
    best, mode = upright, "upright"
    complete_on_target = upright and not upright[1][1] and (args.pages is not None or len(upright[1][0]) == 1)
    try_rotation = not complete_on_target or (args.maximize_size and args.min_gain is not None)
    if args.angles != [0] and try_rotation:
        rotated = search(stickers, args.angles, args, radii)
        if rotated and (
            upright is None
            or quality(rotated[1]) < quality(upright[1])
            or (args.maximize_size and args.min_gain is not None
                and rotated[0] > upright[0] and rotated[0] >= upright[0] * (1 + args.min_gain))
        ):
            best, mode = rotated, "rotated"
    if best is None:
        size = f" at {args.short:g} mm" if args.short else ""
        target = f" on {args.pages} sheet(s)" if args.pages is not None else ""
        parser.exit(1, f"No layout found for {len(files)} stickers{target}{size}. "
                    "Try more sheets, a smaller size, more angles, or a longer search.\n")

    short, (layouts, unplaced) = best
    if args.sizes:
        short = None
    sheet_count = len(layouts)
    by_path = {str(sticker.path): sticker for sticker in stickers}
    written = []
    for index, layout in enumerate(layouts, 1):
        output = args.out if sheet_count == 1 else args.out / f"sheet-{index:02d}"
        output.mkdir(parents=True, exist_ok=True)
        render_preview(layout, args.sheet, radii, output / "preview.png", by_path)
        data = dict(mode="mixed" if args.sizes else ("fixed" if args.short is not None else mode), short_mm=short,
                    sheet_mm=args.sheet, border=args.border, gap=args.gap,
                    smooth=args.smooth, stickers=layout)
        if sheet_count == 1:
            data["unplaced"] = unplaced
        (output / "layout.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        written.append(output)
        print(f"{output}: {len(layout)} stickers")

    if sheet_count > 1:
        manifest = {
            "short_mm": short,
            "sheets": [str(p.relative_to(args.out) / "layout.json") for p in written],
            "unplaced": unplaced,
        }
        (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    size_summary = "specified per-motif sizes" if args.sizes else f"common short side {short:.2f} mm"
    print(f"{len(files) - len(unplaced)}/{len(files)} stickers on {sheet_count} sheet(s), "
          f"{size_summary} ({mode})")
    if args.pages is not None and sheet_count != args.pages:
        print(f"Requested {args.pages} nonempty sheets, produced {sheet_count}.")
    for path in unplaced:
        print(f"Unplaced: {path}")


if __name__ == "__main__":
    main()
