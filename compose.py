#!/usr/bin/env python3
"""Render a layout or multi-sheet manifest as transparent print PNGs."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image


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


def compose(layout, output, dpi, bleed):
    ppm = dpi / 25.4
    page = Image.new("RGBA", tuple(round((length + 2 * bleed) * ppm) for length in layout["sheet_mm"]))
    for p in layout["stickers"]:
        artwork = scale_artwork(load_artwork(p["file"]), p["short_mm"], p["angle"], ppm)
        x = round((p["cx_mm"] + bleed) * ppm - artwork.width / 2)
        y = round((p["cy_mm"] + bleed) * ppm - artwork.height / 2)
        alpha_box = artwork.getchannel("A").getbbox()
        if alpha_box is None:
            raise ValueError(f"{p['file']}: artwork disappears at the requested size or resolution")
        left, top, right, bottom = alpha_box
        if x + left < 0 or y + top < 0 or x + right > page.width or y + bottom > page.height:
            raise ValueError(f"{p['file']}: artwork extends outside the canvas")
        page.alpha_composite(artwork, (x, y))
    output.parent.mkdir(parents=True, exist_ok=True)
    page.save(output, dpi=(dpi, dpi))
    print(f"{output}: {page.width} × {page.height} px")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="layout.json or manifest.json from nest.py")
    parser.add_argument("output", nargs="?", type=Path, help="PNG path for a single layout")
    parser.add_argument("--dpi", type=positive, default=300)
    parser.add_argument("--bleed", type=nonnegative, default=3, help="bleed in mm per edge")
    args = parser.parse_args()
    try:
        data = json.loads(args.layout.read_text(encoding="utf-8"))
        if "sheets" in data:
            if args.output is not None:
                parser.error("omit the output path for a multi-sheet manifest")
            for number, relative in enumerate(data["sheets"], 1):
                path = args.layout.parent / relative
                layout = json.loads(path.read_text(encoding="utf-8"))
                compose(layout, path.with_name(f"sheet-{number:02d}.png"), args.dpi, args.bleed)
        else:
            compose(data, args.output or args.layout.with_name("page.png"), args.dpi, args.bleed)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Could not compose: {error}\n")


if __name__ == "__main__":
    main()
