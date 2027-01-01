#!/usr/bin/env python3
"""Render a layout or multi-sheet manifest as transparent print PNGs."""
import argparse
import json
import math
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image, ImageCms
from scipy import ndimage as ndi

from clean_stickers import HAZE_MAX_ALPHA, haze_mask, stained_edge_mask

MAX_FAINT_ALPHA = 8
RESAMPLE_RING = 4


def nonnegative(value):
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("expected a finite nonnegative number")
    return value


def positive(value):
    value = nonnegative(value)
    if value == 0:
        raise argparse.ArgumentTypeError("expected a positive number")
    return value


def load_artwork(path):
    with Image.open(path) as source:
        if source.format != "PNG":
            raise ValueError(f"{path}: expected a PNG image")
        image = source.convert("RGBA")
    box = image.getchannel("A").point(lambda alpha: 255 if alpha > 8 else 0).getbbox()
    if box is None:
        raise ValueError(f"{path}: no visible artwork (alpha greater than 8/255)")
    return image.crop(box)


def scale_artwork(image, short, angle, pixels_per_mm):
    factor = short * pixels_per_mm / min(image.size)
    size = tuple(max(1, round(length * factor)) for length in image.size)
    image = image.resize(size, Image.Resampling.LANCZOS)
    if angle % 360:
        image = image.rotate(-angle, resample=Image.Resampling.BICUBIC, expand=True)
    return image


def express_artwork(image):
    pixels = np.array(image)
    alpha = pixels[:, :, 3]
    near_artwork = ndi.binary_dilation(alpha > HAZE_MAX_ALPHA, structure=np.ones((3, 3)), iterations=RESAMPLE_RING)
    alpha[haze_mask(alpha) & near_artwork] = 0
    alpha[haze_mask(alpha, MAX_FAINT_ALPHA)] = 0
    pixels[stained_edge_mask(pixels), :3] = 255
    return Image.fromarray(pixels)


def compose(layout, output, dpi, bleed, layers=False):
    ppm = dpi / 25.4
    page = Image.new("RGBA", tuple(round((length + 2 * bleed) * ppm) for length in layout["sheet_mm"]))
    output.parent.mkdir(parents=True, exist_ok=True)
    if layers:
        layer_dir = output.with_name(f"{output.stem}-layers")
        layer_dir.mkdir(exist_ok=True)
        batch_id = uuid4().hex[:8]
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    for number, p in enumerate(layout["stickers"], 1):
        artwork = scale_artwork(load_artwork(p["file"]), p["short_mm"], p["angle"], ppm)
        if layers:
            artwork = express_artwork(artwork)
        x = round((p["cx_mm"] + bleed) * ppm - artwork.width / 2)
        y = round((p["cy_mm"] + bleed) * ppm - artwork.height / 2)
        alpha_box = artwork.getchannel("A").getbbox()
        if alpha_box is None:
            raise ValueError(f"{p['file']}: artwork disappears at the requested size or resolution")
        left, top, right, bottom = alpha_box
        if x + left < 0 or y + top < 0 or x + right > page.width or y + bottom > page.height:
            raise ValueError(f"{p['file']}: artwork extends outside the canvas")
        page.alpha_composite(artwork, (x, y))
        if layers:
            layer = Image.new("RGBA", page.size, (255, 255, 255, 0))
            layer.alpha_composite(artwork, (x, y))
            name = Path(p["file"]).stem
            target = layer_dir / f"{output.stem}-{number:02d}-{name}-{batch_id}.png"
            with Image.open(p["file"]) as source:
                source_profile = source.info.get("icc_profile") or profile
            layer.save(target, dpi=(dpi, dpi), icc_profile=source_profile)
            print(target)
    if layers:
        pixels = np.array(page)
        pixels[pixels[:, :, 3] == 0, :3] = 255
        Image.fromarray(pixels).save(output, dpi=(dpi, dpi), icc_profile=profile)
    else:
        page.save(output, dpi=(dpi, dpi))
    print(f"{output}: {page.width} × {page.height} px")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="layout.json or manifest.json from nest.py")
    parser.add_argument("output", nargs="?", type=Path, help="PNG path for a single layout")
    parser.add_argument("--dpi", type=positive, default=300)
    parser.add_argument("--bleed", type=nonnegative, default=3, help="bleed in mm per edge")
    parser.add_argument("--layers", action="store_true", help="also export one full-bleed PNG per motif")
    args = parser.parse_args()
    try:
        data = json.loads(args.layout.read_text(encoding="utf-8"))
        if "sheets" in data:
            if args.output is not None:
                parser.error("omit the output path for a multi-sheet manifest")
            for number, relative in enumerate(data["sheets"], 1):
                path = args.layout.parent / relative
                layout = json.loads(path.read_text(encoding="utf-8"))
                compose(layout, path.with_name(f"sheet-{number:02d}.png"), args.dpi, args.bleed, args.layers)
        else:
            compose(data, args.output or args.layout.with_name("page.png"), args.dpi, args.bleed, args.layers)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Could not compose: {error}\n")


if __name__ == "__main__":
    main()
