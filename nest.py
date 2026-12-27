#!/usr/bin/env python3
"""Nest sticker PNGs on one dm Freiform Sticker sheet; find the LARGEST short side that fits.

  python nest.py FOLDER_OR_PNGS... [--border 4] [--gap 4] [--smooth 4]
        [--sheet 126x170] [--angles 0,90,180,270] [--short MM] [--out DIR]

Footprint = artwork dilated by --border, closed by --smooth, with --gap mm between cut lines.
Upright is tried first, then the rotations in --angles; rotation is recommended only when it grows
the short side by >= --min-gain (default 3 %). --short MM skips the search and lays out every
sticker at that short side. Writes layout.json + preview.png into --out. Units: mm, origin =
top-left of the trimmed page, angle = degrees clockwise.
"""
import argparse, json, os, random, sys, time
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.signal import fftconvolve

CELL = 1.0  # mm per search cell (masks are rounded outwards, so conservative)

class Sticker:
    def __init__(self, path):
        im = Image.open(path).convert('RGBA'); a = im.getchannel('A')
        box = a.point(lambda v: 255 if v > 8 else 0).getbbox()
        self.path, self.im = path, im.crop(box)
        self.w, self.h = self.im.size           # px of opaque bbox
        self.name = os.path.basename(path)
        self._cache = {}

    def mask(self, s, angle, r_border, r_smooth, r_gap):
        """Footprint mask (bool, cells) for short side s mm at angle; plus rotated RGBA at 1px=1/8mm... cached."""
        key = (round(s, 3), angle)
        if key in self._cache: return self._cache[key]
        k = s / min(self.w, self.h)             # mm per px
        im = self.im.resize((max(1, round(self.w * k * 4)), max(1, round(self.h * k * 4))), Image.LANCZOS)  # 4 px/mm
        if angle % 360: im = im.rotate(-angle, resample=Image.BICUBIC, expand=True)  # clockwise
        a = np.asarray(im.getchannel('A')) > 20
        pad = int(np.ceil((r_border + r_smooth + r_gap) * 4)) + 4
        a = np.pad(a, pad)
        grow = lambda m, r: ndi.distance_transform_edt(~m) <= r * 4      # dilate by r mm
        shrink = lambda m, r: ndi.distance_transform_edt(m) > r * 4      # erode by r mm
        m = ndi.binary_fill_holes(grow(a, r_border))                     # dm's cut line: outline, offset by border
        if r_smooth > 0: m = shrink(grow(m, r_smooth), r_smooth) | m     # closing: smooths concavities like dm's cut line
        m = grow(m, r_gap)                                               # half the gap each side
        # trim, then down-sample 4 px/mm -> CELL, rounding outwards
        ys, xs = np.where(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        m = m[y0:y1, x0:x1]
        f = int(4 * CELL); H = -(-m.shape[0] // f) * f; W = -(-m.shape[1] // f) * f
        m = np.pad(m, ((0, H - m.shape[0]), (0, W - m.shape[1])))
        cells = m.reshape(H // f, f, W // f, f).any(axis=(1, 3))
        # art-bbox centre inside the mask, in cells (centre of the padded rotated image is the artwork centre)
        cy = (im.size[1] / 2 + pad - y0) / 4 / CELL; cx = (im.size[0] / 2 + pad - x0) / 4 / CELL
        res = (cells, cx, cy, im.size[0] / 4, im.size[1] / 4)
        self._cache[key] = res
        return res

def attempt(stickers, s, angles, sheet, radii, rng, first):
    Wc, Hc = int(sheet[0] / CELL), int(sheet[1] / CELL)
    occ = np.zeros((Hc, Wc), np.float32); out = []
    order = sorted(stickers, key=lambda st: -st.w * st.h)
    if not first:
        order = sorted(order, key=lambda st: -st.w * st.h * rng.uniform(0.5, 1.5))
    metric = rng.choice(['y', 'x', 'sum']) if not first else 'y'
    for st in order:
        cand = angles if len(angles) <= 4 or first else rng.sample(angles, min(len(angles), 6))
        best = None
        for ang in cand:
            cells, cx, cy, aw, ah = st.mask(s, ang, *radii)
            h, w = cells.shape
            if h > Hc or w > Wc: continue
            ov = fftconvolve(occ, cells[::-1, ::-1].astype(np.float32), mode='valid')
            ok = np.argwhere(ov < 0.5)
            if not len(ok): continue
            key = {'y': ok[:, 0] * 1000 + ok[:, 1], 'x': ok[:, 1] * 1000 + ok[:, 0], 'sum': (ok[:, 0] + ok[:, 1]) * 1000 + ok[:, 0]}[metric]
            i = key.argmin(); sc = key[i] + (h * w) * 0.001
            if best is None or sc < best[0]: best = (sc, ang, ok[i][0], ok[i][1], cells, cx, cy, aw, ah)
        if best is None: return None
        _, ang, y, x, cells, cx, cy, aw, ah = best
        occ[y:y + cells.shape[0], x:x + cells.shape[1]] += cells
        out.append(dict(file=st.path, name=st.name, angle=ang, short_mm=round(s, 2),
                        art_w_mm=round(aw, 1), art_h_mm=round(ah, 1),
                        cx_mm=round((x + cx) * CELL, 1), cy_mm=round((y + cy) * CELL, 1),
                        x_mm=round(x * CELL, 1), y_mm=round(y * CELL, 1), _cells=(y, x)))
    return out

def feasible(stickers, s, angles, sheet, radii, tries, deadline):
    rng = random.Random(1)
    for t in range(tries):
        r = attempt(stickers, s, angles, sheet, radii, rng, t == 0)
        if r: return r
        if time.time() > deadline: break
    return None

def search(stickers, angles, sheet, radii, tries, budget):
    deadline = time.time() + budget
    area = sum(st.w * st.h for st in stickers)
    lo, hi, best = 4.0, 0.0, None
    # upper bound: the artwork alone must fit the sheet area (bbox area is generous)
    hi = min(sheet) * 0.9
    while hi - lo > 0.4 and time.time() < deadline:
        mid = (lo + hi) / 2; r = feasible(stickers, mid, angles, sheet, radii, tries, deadline)
        if r: lo, best = mid, (mid, r)
        else: hi = mid
    return best

def render(layout, sheet, radii, path, stickers):
    px = 5; img = Image.new('RGB', (int(sheet[0] * px), int(sheet[1] * px)), 'white'); dr = ImageDraw.Draw(img)
    by = {st.path: st for st in stickers}
    for p in layout:
        st = by[p['file']]; s, ang = p['short_mm'], p['angle']
        cells, cx, cy, aw, ah = st.mask(s, ang, *radii); y, x = p['_cells']
        ov = Image.fromarray((cells * 255).astype('uint8')).resize((cells.shape[1] * int(CELL * px), cells.shape[0] * int(CELL * px)), Image.NEAREST)
        edge = ov.filter(__import__('PIL.ImageFilter', fromlist=['x']).FIND_EDGES)
        img.paste((255, 0, 255), (int(x * CELL * px), int(y * CELL * px)), edge)
        k = s / min(st.w, st.h) * px
        im = st.im.resize((max(1, round(st.w * k)), max(1, round(st.h * k))), Image.LANCZOS)
        if ang % 360: im = im.rotate(-ang, resample=Image.BICUBIC, expand=True)
        img.paste(im, (int(p['cx_mm'] * px - im.size[0] / 2), int(p['cy_mm'] * px - im.size[1] / 2)), im)
    img.save(path)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('inputs', nargs='+')
    ap.add_argument('--border', type=float, default=4); ap.add_argument('--gap', type=float, default=4)
    ap.add_argument('--smooth', type=float, default=4); ap.add_argument('--sheet', default='126x170')
    ap.add_argument('--angles', default='0,90,180,270')
    ap.add_argument('--short', type=float); ap.add_argument('--min-gain', type=float, default=0.03)
    ap.add_argument('--tries', type=int, default=25); ap.add_argument('--budget', type=int, default=120, help='seconds per search')
    ap.add_argument('--out', default='.'); a = ap.parse_args()
    files = []
    for p in a.inputs:
        files += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith('.png')) if os.path.isdir(p) else [p]
    stickers = [Sticker(f) for f in files]
    sheet = tuple(float(v) for v in a.sheet.split('x')); radii = (a.border, a.smooth, a.gap / 2)
    rot_angles = [int(v) for v in a.angles.split(',')]
    os.makedirs(a.out, exist_ok=True)
    if a.short:
        r = feasible(stickers, a.short, [0], sheet, radii, a.tries, time.time() + a.budget) or \
            feasible(stickers, a.short, rot_angles, sheet, radii, a.tries, time.time() + a.budget)
        if not r: sys.exit(f'{len(stickers)} stickers at short side {a.short} mm do not fit one sheet')
        chosen, s, mode = r, a.short, 'fixed'
    else:
        up = search(stickers, [0], sheet, radii, a.tries, a.budget)
        ro = search(stickers, rot_angles, sheet, radii, a.tries, a.budget)
        if not up and not ro: sys.exit('nothing fits')
        s_up = up[0] if up else 0; s_ro = ro[0] if ro else 0
        print(f'upright only: short side {s_up:.1f} mm   with rotation: {s_ro:.1f} mm   (gain {100 * (s_ro / s_up - 1) if s_up else 0:+.1f} %)')
        if ro and s_ro >= s_up * (1 + a.min_gain): (s, chosen), mode = ro, 'rotated'
        else: (s, chosen), mode = up, 'upright'
    render(chosen, sheet, radii, os.path.join(a.out, 'preview.png'), stickers)
    for p in chosen: p.pop('_cells')
    json.dump(dict(mode=mode, short_mm=round(s, 1), sheet_mm=sheet, border=a.border, gap=a.gap, smooth=a.smooth, stickers=chosen),
              open(os.path.join(a.out, 'layout.json'), 'w'), indent=1)
    print(f'\nchosen: {mode}, short side {s:.1f} mm  -> {a.out}/layout.json, preview.png')
    for p in sorted(chosen, key=lambda p: (p['cy_mm'], p['cx_mm'])):
        print(f"  {p['name'][:34]:34} centre ({p['cx_mm']:6.1f},{p['cy_mm']:6.1f}) mm  box {p['art_w_mm']}x{p['art_h_mm']}  angle {p['angle']}")

if __name__ == '__main__': main()
