#!/usr/bin/env python3
"""Compare an uploaded sticker with the image dm shows after its background removal."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

OPAQUE_ALPHA = 128
CLEAR_ALPHA = 16
WHITE_MIN = 215
COLOR_TOLERANCE = 40
MAX_CHANGED_SHARE = 0.002
SOLID_BACKGROUND_SHARE = 0.99
NEXT_STEPS = {
    'intact': "dm kept the artwork.",
    'damaged': "dm's background removal damaged the artwork. The upload is fine: do not order, and place the same file "
               "again with dmSticker.placeSheet in a fresh project, which restores it. Look at both images and name "
               "the missing words, lines and white border to the user.",
    'solid-background': "The upload fills its whole rectangle. Do not order. Remove the background in a working copy, "
                        "unless the user confirms that the sticker is meant to be that rectangle.",
}


def compare(upload, placed):
    if upload.shape != placed.shape:
        raise ValueError("The upload and dm's image have different sizes")
    before, after = upload.astype(float), placed.astype(float)
    visible = before[:, :, 3] > OPAQUE_ALPHA
    art = visible & (before[:, :, :3].min(axis=2) < WHITE_MIN)
    border = visible & ~art
    lost_art = art & (np.abs(on_white(before) - on_white(after)) > COLOR_TOLERANCE).any(axis=2)
    lost_border = border & (after[:, :, 3] <= OPAQUE_ALPHA)
    added = (before[:, :, 3] <= CLEAR_ALPHA) & (after[:, :, 3] > OPAQUE_ALPHA)
    limit = visible.sum() * MAX_CHANGED_SHARE
    damaged = any(mask.sum() > limit for mask in (lost_art, lost_border, added))
    solid = fills(visible, visible.size) or (damaged and fills(visible, box_area(visible)))
    status = 'solid-background' if solid else 'damaged' if damaged else 'intact'
    return {
        'status': status,
        'lostArtworkPercent': percent(lost_art, art),
        'lostBorderPercent': percent(lost_border, border),
        'addedPixels': int(added.sum()),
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
