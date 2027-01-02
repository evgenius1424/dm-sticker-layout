#!/usr/bin/env python3
"""Conservative, inspectable transparency cleanup for sticker artwork."""
import argparse
import hashlib
import json
from io import BytesIO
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


# Fixed limits for the targeted pass, independent of legacy cleanup thresholds.
RIM_MAX_WIDTH = 3
RIM_GRAY_MIN = 150
RIM_GRAY_MAX = 234
RIM_MAX_SPREAD = 8
RIM_WHITE_MIN = 250
HAZE_MAX_ALPHA = 32
SOLID_ALPHA = 128
EDGE_WIDTH = 2
EDGE_WHITE_MIN = 235
SOLID_BACKGROUND_SHARE = 0.99
SPECK_MAX_SPREAD = 16
SPECK_MIN_PIXELS = 16
SPECK_IMAGE_DIVISOR = 25000
SPECK_MIN_DISTANCE = 3


def haze_mask(alpha, max_alpha=HAZE_MAX_ALPHA):
    visible = alpha > max_alpha
    if not visible.any():
        return np.zeros(alpha.shape, dtype=bool)
    faint = (alpha > 0) & ~visible
    haze = faint & ~ndi.binary_dilation(visible, structure=STRUCTURE)
    return haze & ~soft_artwork(alpha, alpha >= SOLID_ALPHA, faint)


def gray_speck_mask(arr):
    alpha = arr[:, :, 3]
    labels, count, _ = components(alpha > 0)
    specks = np.zeros(count + 1, dtype=bool)
    if not (alpha >= SOLID_ALPHA).any():
        return specks[labels]
    limit = max(SPECK_MIN_PIXELS, alpha.size // SPECK_IMAGE_DIVISOR)
    visible = np.bincount(labels[alpha > HAZE_MAX_ALPHA], minlength=count + 1)
    strongest = np.zeros(count + 1, dtype=np.uint8)
    np.maximum.at(strongest, labels.ravel(), alpha.ravel())
    specks = (visible > 0) & (visible <= limit) & (strongest < SOLID_ALPHA)
    specks[0] = False
    weight = np.maximum(np.bincount(labels.ravel(), weights=alpha.ravel()), 1)
    colours = np.array([np.bincount(labels.ravel(), weights=(arr[:, :, channel].astype(float) * alpha).ravel()) / weight
                        for channel in range(3)])
    specks &= np.ptp(colours, axis=0) <= SPECK_MAX_SPREAD
    artwork = (alpha > HAZE_MAX_ALPHA) & ~specks[labels]
    beside_artwork = ndi.distance_transform_edt(~artwork) < SPECK_MIN_DISTANCE
    specks[np.unique(labels[beside_artwork])] = False
    return specks[labels]


def has_solid_background(alpha):
    solid = alpha >= SOLID_ALPHA
    rows, columns = np.flatnonzero(solid.any(axis=1)), np.flatnonzero(solid.any(axis=0))
    if not rows.size:
        return False
    area = (rows[-1] - rows[0] + 1) * (columns[-1] - columns[0] + 1)
    return bool(np.count_nonzero(solid) >= area * SOLID_BACKGROUND_SHARE)


def stained_edge_mask(arr):
    alpha = arr[:, :, 3]
    opaque = alpha == 255
    partial = (alpha > 0) & ~opaque
    if not opaque.any() or not partial.any():
        return np.zeros(alpha.shape, dtype=bool)
    darkest = arr[:, :, :3].min(axis=2)
    distance, nearest = ndi.distance_transform_edt(~opaque, return_indices=True)
    beside_white = darkest[tuple(nearest)] >= EDGE_WHITE_MIN
    outside = np.pad(alpha <= HAZE_MAX_ALPHA, 1, constant_values=True)
    labels, _ = ndi.label(outside)
    exterior = (labels == labels[0, 0])[1:-1, 1:-1]
    at_edge = ndi.binary_dilation(exterior, structure=STRUCTURE, iterations=EDGE_WIDTH)
    edge = partial & at_edge & beside_white & (distance < EDGE_WIDTH + 1)
    return edge & (darkest < EDGE_WHITE_MIN) & ~soft_artwork(alpha, opaque, partial)


def soft_artwork(alpha, solid, mask):
    if not solid.any():
        return mask
    translucent = (alpha > HAZE_MAX_ALPHA) & ~solid
    seed = translucent & (ndi.distance_transform_edt(~solid) >= EDGE_WIDTH + 1)
    return ndi.binary_propagation(seed, structure=STRUCTURE, mask=mask | seed)


def gray_rim_candidates(arr):
    alpha = arr[:, :, 3]
    rgb = arr[:, :, :3]
    brightness = rgb.min(axis=2)
    gray = ((alpha > 0) & (brightness >= RIM_GRAY_MIN) & (brightness <= RIM_GRAY_MAX)
            & (rgb.max(axis=2) - brightness <= RIM_MAX_SPREAD))
    if not gray.any():
        return gray

    # Flood from outside the canvas. An enclosed transparent opening cannot
    # serve as exterior evidence, even when it touches gray or white artwork.
    transparent = np.pad(alpha == 0, 1, constant_values=True)
    seed = np.zeros_like(transparent)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    exterior = ndi.binary_propagation(seed, mask=transparent)[1:-1, 1:-1]
    white = (alpha == 255) & (brightness >= RIM_WHITE_MIN)
    white_core = ndi.binary_erosion(white, structure=STRUCTURE)

    # Each candidate belongs to a straight, short run from exterior alpha to
    # a solid 3x3 white backing. The intervening pixels must all be neutral gray.
    radius = RIM_MAX_WIDTH + 1
    height, width = alpha.shape
    gray_pad = np.pad(gray, radius)
    white_pad = np.pad(white_core, radius)
    exterior_pad = np.pad(exterior, radius, constant_values=True)

    def offset(padded, dy, dx):
        return padded[radius + dy:radius + dy + height, radius + dx:radius + dx + width]

    candidates = np.zeros_like(gray)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        run = gray & offset(exterior_pad, -dy, -dx)
        for length in range(1, RIM_MAX_WIDTH + 1):
            # One white pixel immediately behind the run, then the center of the
            # 3x3 backing. The erosion also guarantees that first white pixel.
            backed = run & offset(white_pad, (length + 1) * dy, (length + 1) * dx)
            if backed.any():
                backed_pad = np.pad(backed, radius)
                for step in range(length):
                    candidates |= offset(backed_pad, -step * dy, -step * dx)
            if length < RIM_MAX_WIDTH:
                run &= offset(gray_pad, length * dy, length * dx)
    return candidates


def is_diagnostic(path):
    return path.parent.name.endswith('-diagnostics') and (path.parent / 'report.json').is_file()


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
        'solid_background': has_solid_background(alpha),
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
    if mode == 'dm-ready':
        removed |= haze_mask(alpha)
    result[removed, 3] = 0
    specks = gray_speck_mask(result) if mode == 'dm-ready' else np.zeros(alpha.shape, dtype=bool)
    removed |= specks
    result[specks, 3] = 0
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
    if mode == 'dm-ready':
        repaired = stained_edge_mask(result)
        result[repaired, :3] = 255
    if mode in ('dm-ready', 'targeted-gray-rim'):
        trimmed = gray_rim_candidates(result) & ~removed
        brightness = before[trimmed, :3].min(axis=1).astype(float)
        coverage = (brightness - RIM_GRAY_MIN) / (RIM_GRAY_MAX + 1 - RIM_GRAY_MIN)
        result[trimmed, :3] = 255
        result[trimmed, 3] = np.rint(alpha[trimmed] * coverage).astype(np.uint8)
    result[result[:, :, 3] == 0, :3] = 255
    changed = np.any(before != result, axis=2)
    return Image.fromarray(result), {'modified_pixels': int(changed.sum()), 'modified_regions': region_summary(changed), 'removed_noise_pixels': int(removed.sum()), 'removed_gray_specks': region_summary(specks), 'repaired_edge_pixels': int(repaired.sum()), 'trimmed_fringe_pixels': int(trimmed.sum()), 'visible_pixels_changed': int(np.count_nonzero(changed & (alpha > 0))), 'opaque_pixels_changed': int(np.count_nonzero(changed & (alpha == 255)))}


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
    parser.add_argument('--mode', choices=['conservative', 'print-safe', 'white-rim', 'dm-ready', 'targeted-gray-rim', 'analyse-only', 'preflight'], default='conservative')
    parser.add_argument('--fail-on-findings', action='store_true',
                        help='with preflight, return status 2 when pixel findings need review')
    parser.add_argument('--near-alpha', type=int, default=3, help='maximum alpha for noise components, 0–254 (default: 3)')
    parser.add_argument('--max-component-pixels', type=int, default=16)
    parser.add_argument('--min-distance', type=float, default=3, help='minimum distance from main component in pixels')
    parser.add_argument('--white-min', type=int, default=235)
    parser.add_argument('--white-spread', type=int, default=10)
    args = parser.parse_args()
    if not (0 <= args.near_alpha < 255 and args.max_component_pixels >= 0 and args.min_distance >= 0 and 0 <= args.white_min <= 255 and 0 <= args.white_spread <= 255):
        parser.error('thresholds are out of range')
    if args.fail_on_findings and args.mode != 'preflight':
        parser.error('--fail-on-findings requires --mode preflight')
    read_only = args.mode in ('analyse-only', 'preflight')
    source, output = args.input.resolve(), args.output.resolve()
    if source.is_dir():
        if output == source or source in output.parents:
            parser.error('output directory must be outside the input directory')
        files = sorted(p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in ('.png', '.webp')
                       and not is_diagnostic(p))
        root = source
    elif source.is_file() and source.suffix.lower() in ('.png', '.webp'):
        files, root = [source], source.parent
    else:
        parser.error('input must be a PNG, WebP, or directory')
    if args.mode == 'preflight':
        files = [path for path in files if path.suffix.lower() == '.png']
    if not files and args.mode == 'preflight':
        parser.error('preflight requires an exact upload PNG or a directory containing PNGs')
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
        if (not read_only and target.exists()) or report_dir.exists():
            parser.error(f'output already exists: {target if target.exists() else report_dir}')
        used.update([target, report_dir]); planned.append((path, target, report_dir))
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    review_needed = False
    for path, target, report_dir in planned:
        if args.mode == 'preflight':
            # Decode and fingerprint the same bytes so the report identifies
            # the exact PNG that was inspected.
            payload = path.read_bytes()
            image_source = BytesIO(payload)
        else:
            image_source = path
        with Image.open(image_source) as src:
            if args.mode == 'preflight' and (src.format != 'PNG' or src.n_frames != 1):
                parser.error(f'preflight requires a single-frame PNG: {path}')
            src.load()
            before = src.convert('RGBA')
            dpi = src.info.get('dpi')
            profile = src.info.get('icc_profile') or srgb
            initial = analyse(before, args.near_alpha)
            if initial['solid_background']:
                print(f'{path}: the artwork is a solid rectangle, so a leftover background would be printed. This cleaner does not remove it.')
            if read_only:
                after = before.copy()
                changes = {'modified_pixels': 0, 'modified_regions': {'count': 0, 'regions': [], 'truncated': False}}
            else:
                after, changes = clean(before, args.mode, args.near_alpha, args.max_component_pixels, args.min_distance, args.white_min, args.white_spread)
                if changes['removed_gray_specks']['count']:
                    print(f"{path}: removed {changes['removed_gray_specks']['count']} faint gray specks. Compare difference.png with the source.")
                target.parent.mkdir(parents=True, exist_ok=True)
                options = {'icc_profile': profile}
                if dpi: options['dpi'] = dpi
                after.save(target, format='PNG', **options)
            report = {'source': str(path), 'output': str(target) if not read_only else None, 'mode': args.mode, 'thresholds': {'near_alpha': args.near_alpha, 'max_component_pixels': args.max_component_pixels, 'min_distance': args.min_distance, 'white_min': args.white_min, 'white_spread': args.white_spread}, 'input': initial, 'output_analysis': initial if read_only else analyse(after, args.near_alpha), 'changes': changes, 'colour_profile': 'source ICC retained' if src.info.get('icc_profile') else 'sRGB assigned (untagged source assumed sRGB)'}
            if args.mode == 'preflight':
                report['sha256'] = hashlib.sha256(payload).hexdigest()
                report['colour_profile'] = 'source ICC present' if src.info.get('icc_profile') else 'untagged source'
            write_previews(before, after, report_dir)
            if args.mode in ('preflight', 'targeted-gray-rim'):
                candidates = gray_rim_candidates(np.asarray(before))
                report['gray_rim_candidates'] = {
                    'pixels': int(candidates.sum()),
                    'regions': region_summary(candidates),
                    'thresholds': {
                        'max_run_pixels': RIM_MAX_WIDTH, 'gray_min': RIM_GRAY_MIN,
                        'gray_max': RIM_GRAY_MAX, 'max_rgb_spread': RIM_MAX_SPREAD,
                        'opaque_white_min': RIM_WHITE_MIN,
                    },
                }
                Image.fromarray(candidates.astype(np.uint8) * 255).save(report_dir / 'gray-rim-candidates.png')
                if args.mode == 'preflight':
                    findings = {
                        'solid_background': initial['solid_background'],
                        'haze_pixels': int(haze_mask(np.asarray(before)[:, :, 3]).sum()),
                        'stained_edge_pixels': int(stained_edge_mask(np.asarray(before)).sum()),
                        'gray_rim_candidate_pixels': report['gray_rim_candidates']['pixels'],
                        'hidden_nonwhite_pixels': initial['nonwhite_transparent_pixels'],
                        'faint_disconnected_pixels': initial['near_invisible_outside_main'],
                        'disconnected_regions': initial['visible_components_outside_largest']['count'],
                    }
                    report['review_findings'] = findings
                    if any(findings.values()):
                        review_needed = True
                        print(f'{path}: review pixel findings {findings}')
            (report_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
            print(f'{path} -> {report_dir}' + (f' and {target}' if not read_only else ''))

    if args.fail_on_findings and review_needed:
        parser.exit(2, 'Preflight found pixels that require visual review. See the reports.\n')


if __name__ == '__main__':
    main()
