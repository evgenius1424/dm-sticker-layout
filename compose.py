"""compose.py LAYOUT_JSON OUT_PNG [--dpi 300] [--bleed 3]
Render layout.json (from nest.py) into ONE transparent page PNG covering the trimmed sheet PLUS bleed on every side
(126x170 mm sheet + 3 mm bleed = 132x176 mm), every sticker at its planned size/angle/centre. Upload this single PNG
to dm as one photo and stretch its frame over the whole editor page (the editor snaps the frame to the bleed edge)."""
import json, sys
from PIL import Image
lay = json.load(open(sys.argv[1])); out = sys.argv[2]
dpi = float(sys.argv[sys.argv.index('--dpi') + 1]) if '--dpi' in sys.argv else 300
ppm = dpi / 25.4
bl = float(sys.argv[sys.argv.index('--bleed') + 1]) if '--bleed' in sys.argv else 3.0
W, H = lay['sheet_mm']; W, H = W + 2 * bl, H + 2 * bl
page = Image.new('RGBA', (round(W * ppm), round(H * ppm)), (0, 0, 0, 0))
for p in lay['stickers']:
    im = Image.open(p['file']).convert('RGBA')
    im = im.crop(im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox())
    k = p['short_mm'] * ppm / min(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    if p['angle'] % 360: im = im.rotate(-p['angle'], resample=Image.BICUBIC, expand=True)
    x = round((p['cx_mm'] + bl) * ppm - im.width / 2); y = round((p['cy_mm'] + bl) * ppm - im.height / 2)
    page.alpha_composite(im, (max(x, 0), max(y, 0))) if x >= 0 and y >= 0 else page.paste(im, (x, y), im)
page.save(out, dpi=(dpi, dpi)); print(out, page.size)
