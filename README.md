# dm-sticker-layout

Pack PNG designs into transparent print sheets for [dm Foto Freiform Sticker](https://foto.dm.de/fotogeschenke/konfigurator.html#/configure;productId=5247).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python nest.py ~/Stickers --short 40 --pages 1 --out out
.venv/bin/python compose.py out/layout.json
```

Open `out/preview.png` to check estimated cut lines and read `out/layout.json` for any unplaced designs. Upload `out/page.png` as one photo in the dm editor. The PNG includes 3 mm bleed on each edge. Use `--maximize-size` to search for a common size that fits all designs.

The [skill](SKILL.md) covers packing, editor placement, checkout, and Express self-print pickup codes. See [setup](docs/setup.md) for product-specific sheet sizes, multi-sheet output and optional Playwright alignment, and [ordering](docs/ordering.md) for standard and Express pickup.

MIT. Independent project for dm Foto.
