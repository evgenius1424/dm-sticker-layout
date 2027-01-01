#!/usr/bin/env python3
"""Compare an uploaded sticker with the image dm shows after its background removal."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_fill_holes

OPAQUE_ALPHA = 128
CLEAR_ALPHA = 16
WHITE_MIN = 215
COLOR_TOLERANCE = 40
PIXEL_TOLERANCE = 16
SOLID_BACKGROUND_SHARE = 0.99
NEXT_STEPS = {
    'intact': "No material pixel changes detected. Verify the artwork and contour in Vorschau.",
    'damaged': "dm's background removal damaged the artwork. The upload is fine: do not order, and place the same file "
               "again with dmSticker.placeSheet in a fresh project, which restores it. Look at both images and name "
               "the missing words, lines and white border to the user.",
    'solid-background': "The upload fills its whole rectangle. Do not order. Remove the background in a working copy, "
                        "unless the user confirms that the sticker is meant to be that rectangle.",
}


def compare(upload, placed):
    padding_only = upload.shape != placed.shape
    if padding_only:
        original, proof = map(trim_transparent_padding, (upload, placed))
        if original.size == 0 or not np.array_equal(original, proof):
            raise ValueError("The upload and dm's image have different sizes; verify crop and placement manually")
        placed = upload
    before, after = upload.astype(float), placed.astype(float)
    visible = before[:, :, 3] > OPAQUE_ALPHA
    art = visible & (before[:, :, :3].min(axis=2) < WHITE_MIN)
    border = visible & ~art
    lost_art = art & (np.abs(on_white(before) - on_white(after)) > COLOR_TOLERANCE).any(axis=2)
    lost_border = border & (after[:, :, 3] <= OPAQUE_ALPHA)
    added = (before[:, :, 3] <= CLEAR_ALPHA) & (after[:, :, 3] > OPAQUE_ALPHA)
    # Alpha catches white ink and changes in translucency that disappear on white.
    alpha_delta = after[:, :, 3] - before[:, :, 3]
    color_delta = np.abs(on_white(before) - on_white(after))
    changed = (np.abs(alpha_delta) >= PIXEL_TOLERANCE) | (color_delta >= PIXEL_TOLERANCE).any(axis=2)
    changed_pixels = int(changed.sum())
    # Pillow returns the smallest box containing the changed pixels.
    changed_bounds = Image.fromarray(changed).getbbox()
    damaged = changed_pixels > 0
    solid = fills(visible, visible.size) or (damaged and fills(visible, box_area(visible)))
    status = 'solid-background' if solid else 'damaged' if damaged else 'intact'
    newly_visible = (before[:, :, 3] <= CLEAR_ALPHA) & (alpha_delta >= PIXEL_TOLERANCE)
    enclosed = binary_fill_holes(before[:, :, 3] > CLEAR_ALPHA) if newly_visible.any() else None
    return {
        'status': status,
        'lostArtworkPercent': percent(lost_art, art),
        'lostBorderPercent': percent(lost_border, border),
        'addedPixels': int(added.sum()),
        'changedPixels': changed_pixels,
        'changedBounds': changed_bounds,
        'newVisiblePixels': int(newly_visible.sum()),
        'filledInteriorPixels': int((newly_visible & enclosed).sum()) if enclosed is not None else 0,
        'lostTranslucentPixels': int(((before[:, :, 3] > CLEAR_ALPHA) & (before[:, :, 3] <= OPAQUE_ALPHA)
                                      & (alpha_delta <= -PIXEL_TOLERANCE)).sum()),
        'transparentPaddingOnly': padding_only,
        'nextStep': NEXT_STEPS[status],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('upload', type=Path, help='the PNG that was uploaded')
    parser.add_argument('placed', type=Path, help="dm's image of the same sticker, at the same pixel size")
    args = parser.parse_args()
    try:
        result = compare(read(args.upload), read(args.placed))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps({'upload': str(args.upload), 'placed': str(args.placed), **result}, indent=2))


def read(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGBA'))


def trim_transparent_padding(image):
    alpha = image[:, :, 3]
    rows, columns = np.nonzero(alpha)
    if not rows.size:
        return image[:0, :0]
    trimmed = image[rows.min():rows.max() + 1, columns.min():columns.max() + 1].copy()
    trimmed[trimmed[:, :, 3] == 0] = 0
    return trimmed


def on_white(image):
    alpha = image[:, :, 3:] / 255
    return image[:, :, :3] * alpha + 255 * (1 - alpha)


def fills(mask, area):
    return bool(mask.any() and mask.sum() >= area * SOLID_BACKGROUND_SHARE)


def box_area(mask):
    if not mask.any():
        return 0
    rows, columns = np.where(mask)
    return (np.ptp(rows) + 1) * (np.ptp(columns) + 1)


def percent(part, whole):
    return round(100 * float(part.sum()) / max(1, int(whole.sum())), 1)


if __name__ == '__main__':
    main()
