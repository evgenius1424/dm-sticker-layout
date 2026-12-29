#!/usr/bin/env python3
"""Pack transparent PNG artwork onto one or more sticker sheets."""
import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.signal import fftconvolve

from compose import load_artwork, positive, nonnegative, scale_artwork

MASK_PPM = 4  # Model the contour on a sub-millimetre grid.
PREVIEW_PPM = 5


class Sticker:
    def __init__(self, path):
        self.path = path
        self.image = load_artwork(path)
        self.width, self.height = self.image.size
        self.masks = {}

    def mask(self, short, angle, border, smooth, half_gap):
        if angle in self.masks:
            return self.masks[angle]

        image = scale_artwork(self.image, short, angle, MASK_PPM)
        padding = int(np.ceil((border + smooth + half_gap) * MASK_PPM)) + 4
        alpha = np.pad(np.asarray(image.getchannel("A")) > 8, padding)
        if not alpha.any():
            return None

        def grow(mask, radius):
            return ndi.distance_transform_edt(~mask) <= radius * MASK_PPM

        contour = ndi.binary_fill_holes(grow(alpha, border))
        if smooth:
            closed = ndi.distance_transform_edt(grow(contour, smooth)) > smooth * MASK_PPM
            contour |= closed
        # Reserve a sub-millimetre allowance for differences at export resolution.
        footprint = grow(contour, half_gap + 1 / MASK_PPM)
        ys, xs = np.where(footprint)
        left, top = xs.min(), ys.min()
        crop = np.s_[top:ys.max() + 1, left:xs.max() + 1]
        stamp = footprint[crop]
        stamp = np.pad(stamp, [(0, -n % MASK_PPM) for n in stamp.shape])
        cells = stamp.reshape(
            stamp.shape[0] // MASK_PPM, MASK_PPM,
            stamp.shape[1] // MASK_PPM, MASK_PPM,
        ).any(axis=(1, 3))
        cx = (image.width / 2 + padding - left) / MASK_PPM
        cy = (image.height / 2 + padding - top) / MASK_PPM
        result = cells, cx, cy, image.width / MASK_PPM, image.height / MASK_PPM, contour[crop]
        self.masks[angle] = result
        return result


def pack(stickers, short, angles, sheet, radii, pages, allow_partial, rng, trial, deadline):
    order = sorted(stickers, key=lambda s: -s.width * s.height)
    if allow_partial and pages is not None and trial == 1:
        order.reverse()
    elif trial:
        order.sort(key=lambda s: -s.width * s.height * rng.uniform(0.5, 1.5))
    metric = rng.choice(("down", "across", "diagonal")) if trial else "down"
    width, height = map(int, sheet)
    boards = [np.zeros((height, width), dtype=np.float32)]
    layouts = [[]]
    unplaced = []
    limit = pages if pages is not None else len(stickers)

    for sticker in order:
        if time.monotonic() >= deadline:
            return None
        candidates = []
        for angle in angles:
            # At right angles, avoid rasterizing artwork that already exceeds the sheet.
            long_side = short * max(sticker.width, sticker.height) / min(sticker.width, sticker.height)
            if long_side > np.hypot(width, height) + 1:
                continue
            if angle % 90 == 0:
                w, h = sticker.width, sticker.height
                if angle % 180:
                    w, h = h, w
                factor = short / min(w, h)
                if w * factor > width + 0.25 or h * factor > height + 0.25:
                    continue
            mask = sticker.mask(short, angle, *radii)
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
                file=str(sticker.path), name=sticker.path.name, angle=angle, short_mm=short,
                art_w_mm=art_w, art_h_mm=art_h, cx_mm=x + cx, cy_mm=y + cy,
                x_mm=x, y_mm=y, _size=(w, h),
            ))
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
    sizing.add_argument("--maximize-size", action="store_true", help="find a large common size that fits every input")
    parser.add_argument("--sheet", type=sheet_size, default="126x170", help="trimmed dimensions in mm")
    parser.add_argument("--border", type=nonnegative, default=4, help="estimated cut offset in mm")
    parser.add_argument("--gap", type=nonnegative, default=4, help="gap between estimated cuts in mm")
    parser.add_argument("--smooth", type=nonnegative, default=4, help="contour closing radius in mm")
    parser.add_argument("--angles", type=angles_list, default="0,90,180,270")
    parser.add_argument("--min-gain", type=nonnegative,
                        help="allow rotation in maximize-size mode for this relative size gain")
    parser.add_argument("--tries", type=int, default=12, help="packing attempts per candidate size")
    parser.add_argument("--budget", type=positive, default=30, help="seconds per search (upright and allowed angles)")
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
    if args.tries < 1:
        parser.error("--tries must be positive")

    try:
        stickers = [Sticker(path.resolve()) for path in files]
    except (OSError, ValueError) as error:
        parser.error(str(error))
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
    sheet_count = len(layouts)
    by_path = {str(sticker.path): sticker for sticker in stickers}
    written = []
    for index, layout in enumerate(layouts, 1):
        output = args.out if sheet_count == 1 else args.out / f"sheet-{index:02d}"
        output.mkdir(parents=True, exist_ok=True)
        render_preview(layout, args.sheet, radii, output / "preview.png", by_path)
        data = dict(mode="fixed" if args.short is not None else mode, short_mm=short,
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
    print(f"{len(files) - len(unplaced)}/{len(files)} stickers on {sheet_count} sheet(s), "
          f"common short side {short:.2f} mm ({mode})")
    if args.pages is not None and sheet_count != args.pages:
        print(f"Requested {args.pages} nonempty sheets, produced {sheet_count}.")
    for path in unplaced:
        print(f"Unplaced: {path}")


if __name__ == "__main__":
    main()
