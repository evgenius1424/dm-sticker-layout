#!/usr/bin/env python3
"""Conservative, inspectable transparency cleanup for sticker artwork."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageCms
from scipy import ndimage as ndi

STRUCTURE = np.ones((3, 3), dtype=bool)


def components(mask):
    labels, count = ndi.label(mask, structure=STRUCTURE)
    sizes = np.bincount(labels.ravel(), minlength=count + 1)
    return labels, count, sizes


def region_summary(mask, limit=100):
    labels, count, sizes = components(mask)
    objects = ndi.find_objects(labels)
    order = sorted(range(1, count + 1), key=lambda x: int(sizes[x]), reverse=True)
    regions = []
    for i in order[:limit]:
        y, x = objects[i - 1]
        regions.append({'pixels': int(sizes[i]), 'bbox_xyxy': [x.start, y.start, x.stop, y.stop]})
    return {'count': count, 'regions': regions, 'truncated': count > limit}


def analyse(image, near_alpha):
    arr = np.asarray(image.convert('RGBA'))
    alpha = arr[:, :, 3]
    visible_labels, visible_count, sizes = components(alpha > 0)
    main = int(np.argmax(sizes[1:]) + 1) if visible_count else 0
    outside = (alpha > 0) & (visible_labels != main)
    return {
        'width': image.width, 'height': image.height,
        'alpha_histogram': np.bincount(alpha.ravel(), minlength=256).tolist(),
        'transparent_pixels': int(np.count_nonzero(alpha == 0)),
        'partial_pixels': int(np.count_nonzero((alpha > 0) & (alpha < 255))),
        'opaque_pixels': int(np.count_nonzero(alpha == 255)),
        'near_invisible_pixels': int(np.count_nonzero((alpha > 0) & (alpha <= near_alpha))),
        'near_invisible_outside_main': int(np.count_nonzero(outside & (alpha <= near_alpha))),
        'nonwhite_transparent_pixels': int(np.count_nonzero((alpha == 0) & np.any(arr[:, :, :3] != 255, axis=2))),
        'visible_components_outside_largest': region_summary(outside),
        'transparent_regions': region_summary(alpha == 0),
        'connectivity': 8,
    }


def clean(image, mode, near_alpha=3, max_component_pixels=16, min_distance=3, white_min=235, white_spread=10):
    before = np.asarray(image.convert('RGBA')).copy()
    result = before.copy()
    alpha = before[:, :, 3]
    labels, count, sizes = components(alpha > 0)
    main = int(np.argmax(sizes[1:]) + 1) if count else 0
    # Keep every component with visible-strength pixels, and every component near
    # the main silhouette. Neither holes nor opaque artwork are removed.
    faint_components = np.ones(count + 1, dtype=bool)
    if count:
        np.logical_and.at(faint_components, labels.ravel(), (alpha.ravel() <= near_alpha))
    faint_components[0] = False
    if main:
        faint_components[main] = False
    candidates = faint_components & (sizes <= max_component_pixels)
    candidate_pixels = candidates[labels]
    if main:
        distance = ndi.distance_transform_edt(labels != main)
        # A component is removed only if all of it lies outside the exclusion zone.
        near_labels = np.unique(labels[candidate_pixels & (distance < min_distance)])
        candidates[near_labels] = False
    removed = candidates[labels]
    result[removed, 3] = 0
    repaired = np.zeros(alpha.shape, dtype=bool)
    trimmed = np.zeros(alpha.shape, dtype=bool)
    if mode in ('print-safe', 'white-rim'):
        # Only near-white semitransparent pixels bordering opaque near-white
        # material and exterior transparency qualify. Coloured pixels are untouched.
        rgb = before[:, :, :3].astype(np.int16)
        near_white = (rgb.min(axis=2) >= white_min) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= white_spread)
        opaque_white = near_white & (alpha == 255)
        transparent = alpha == 0
        seed = np.zeros(alpha.shape, bool)
        seed[0, :] = seed[-1, :] = True
        seed[:, 0] = seed[:, -1] = True
        exterior = ndi.binary_propagation(seed & transparent, mask=transparent, structure=STRUCTURE)
        repaired = (alpha > 0) & (alpha < 255) & near_white & ndi.binary_dilation(opaque_white, structure=STRUCTURE) & ndi.binary_dilation(exterior, structure=STRUCTURE) & ~removed
        result[repaired, :3] = 255
        if mode == 'white-rim':
            # Require a continuous patch of solid white immediately behind a narrow
            # exterior band. Filled holes keep interior openings out of the trim.
            white_core = ndi.binary_erosion(opaque_white, structure=STRUCTURE)
            silhouette = ndi.binary_fill_holes(alpha >= 128)
            brightness = rgb.min(axis=2)
            band = ndi.distance_transform_edt(silhouette) <= 3
            if white_core.any() and white_min > 150:
                neutral = (rgb.max(axis=2) - brightness) <= white_spread
                adjacent_white = ndi.distance_transform_edt(~white_core) <= 5
                trimmed = (alpha > 0) & band & neutral & adjacent_white & ~near_white & ~removed
                trimmed &= (brightness >= 150) | (alpha < 128)
                coverage = np.clip((brightness[trimmed] - 150) / (white_min - 150), 0, 1)
                result[trimmed, :3] = 255
                result[trimmed, 3] = np.rint(alpha[trimmed] * coverage).astype(np.uint8)
    result[result[:, :, 3] == 0, :3] = 255
    changed = np.any(before != result, axis=2)
    return Image.fromarray(result), {'modified_pixels': int(changed.sum()), 'modified_regions': region_summary(changed), 'removed_noise_pixels': int(removed.sum()), 'repaired_edge_pixels': int(repaired.sum()), 'trimmed_fringe_pixels': int(trimmed.sum()), 'visible_pixels_changed': int(np.count_nonzero(changed & (alpha > 0))), 'opaque_pixels_changed': int(np.count_nonzero(changed & (alpha == 255)))}


def write_previews(before, after, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, colour in [('white', 'white'), ('black', 'black'), ('red', 'red')]:
        for label, image in [('before', before), ('after', after)]:
            base = Image.new('RGBA', image.size, colour)
            base.alpha_composite(image.convert('RGBA'))
            base.convert('RGB').save(directory / f'{label}-{name}.png')
    for label, image in [('before', before), ('after', after)]:
        alpha = np.asarray(image.convert('RGBA'))[:, :, 3]
        amplified = np.where(alpha == 0, 0, np.maximum(alpha, 96)).astype(np.uint8)
        Image.fromarray(amplified).save(directory / f'{label}-alpha-amplified.png')
    diff = ImageChops.difference(before.convert('RGBA'), after.convert('RGBA'))
    # RGB and alpha differences may occur separately, so combine them explicitly.
    differences = np.asarray(diff)
    magnitude = differences.max(axis=2)
    visual = np.zeros((*magnitude.shape, 3), dtype=np.uint8)
    visual[magnitude > 0] = [255, 0, 255]
    Image.fromarray(visual).save(directory / 'difference.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='PNG/WebP file or directory (recursive)')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mode', choices=['conservative', 'print-safe', 'white-rim', 'analyse-only'], default='conservative')
    parser.add_argument('--near-alpha', type=int, default=3, help='maximum alpha for noise components, 0–254 (default: 3)')
    parser.add_argument('--max-component-pixels', type=int, default=16)
    parser.add_argument('--min-distance', type=float, default=3, help='minimum distance from main component in pixels')
    parser.add_argument('--white-min', type=int, default=235)
    parser.add_argument('--white-spread', type=int, default=10)
    args = parser.parse_args()
    if not (0 <= args.near_alpha < 255 and args.max_component_pixels >= 0 and args.min_distance >= 0 and 0 <= args.white_min <= 255 and 0 <= args.white_spread <= 255):
        parser.error('thresholds are out of range')
    source, output = args.input.resolve(), args.output.resolve()
    if source.is_dir():
        if output == source or source in output.parents:
            parser.error('output directory must be outside the input directory')
        files = sorted(p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in ('.png', '.webp'))
        root = source
    elif source.is_file() and source.suffix.lower() in ('.png', '.webp'):
        files, root = [source], source.parent
    else:
        parser.error('input must be a PNG, WebP, or directory')
    if not files:
        parser.error('no PNG or WebP files found')
    planned = []
    used = set()
    for path in files:
        relative = path.relative_to(root).with_suffix('')
        target = output / relative.parent / (relative.name + '.png')
        report_dir = output / relative.parent / (relative.name + '-diagnostics')
        if target == path or target in used or report_dir in used:
            parser.error(f'output path conflicts with an input or another output: {target}')
        if (args.mode != 'analyse-only' and target.exists()) or report_dir.exists():
            parser.error(f'output already exists: {target if target.exists() else report_dir}')
        used.update([target, report_dir]); planned.append((path, target, report_dir))
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    for path, target, report_dir in planned:
        with Image.open(path) as src:
            src.load()
            before = src.convert('RGBA')
            dpi = src.info.get('dpi')
            profile = src.info.get('icc_profile') or srgb
            initial = analyse(before, args.near_alpha)
            if args.mode == 'analyse-only':
                after = before.copy()
                changes = {'modified_pixels': 0, 'modified_regions': {'count': 0, 'regions': [], 'truncated': False}}
            else:
                after, changes = clean(before, args.mode, args.near_alpha, args.max_component_pixels, args.min_distance, args.white_min, args.white_spread)
                target.parent.mkdir(parents=True, exist_ok=True)
                options = {'icc_profile': profile}
                if dpi: options['dpi'] = dpi
                after.save(target, format='PNG', **options)
            report = {'source': str(path), 'output': str(target) if args.mode != 'analyse-only' else None, 'mode': args.mode, 'thresholds': {'near_alpha': args.near_alpha, 'max_component_pixels': args.max_component_pixels, 'min_distance': args.min_distance, 'white_min': args.white_min, 'white_spread': args.white_spread}, 'input': initial, 'output_analysis': analyse(after, args.near_alpha), 'changes': changes, 'colour_profile': 'source ICC retained' if src.info.get('icc_profile') else 'sRGB assigned (untagged source assumed sRGB)'}
            write_previews(before, after, report_dir)
            (report_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
            print(f'{path} -> {report_dir}' + (f' and {target}' if args.mode != 'analyse-only' else ''))


if __name__ == '__main__':
    main()
