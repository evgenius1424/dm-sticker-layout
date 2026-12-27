---
name: dm-sticker-layout
description: Sticker folder → finished dm Foto "Freiform Sticker" page (foto.dm.de). Nest the PNGs, compose one page image, build it in the dm editor. Use when the user points at a folder of stickers to print at dm, asks what fits on a sheet, or wants stickers placed in the dm editor.
---

# dm Freiform Sticker: folder → finished page

Sheet: **126 × 170 mm Hochformat** (product 5247 `portrait`; Querformat 170 × 126 only on request), 3 mm bleed, 300 dpi, 2.95 € per sheet. dm cuts a magenta line around each opaque island of the uploaded image, 3–5 mm outside the artwork.

**Complete artwork:** every sticker shows its entire original image, uncropped, unmasked, unframed, unfiltered. A cropped sticker is a failed run.

## Run

1. **Setup (once).** `python3 -m venv .venv && .venv/bin/pip install numpy scipy pillow` in this skill's folder.
2. **Nest.** `.venv/bin/python nest.py FOLDER --out OUT` → `OUT/layout.json`, `OUT/preview.png`: the largest short side at which every PNG fits one sheet (rotations 0/90/180/270; `--short N` fixes the size; several sheets → split the folder). Done when the preview shows no two magenta lines touching.
3. **Compose.** `.venv/bin/python compose.py OUT/layout.json OUT/page.png` → one transparent 132 × 176 mm PNG (sheet + bleed). Done when you have opened it and every sticker is whole.
4. **Build in the editor** (preview browser; `preview_status` first; drive with `preview_evaluate`, one `preview_snapshot` in step 5). Paste `editor.js` once the editor is open (a reload loses it).
   1. `preview_navigate` to `https://foto.dm.de/fotogeschenke/konfigurator.html#/configure;productId=5247`; *Ausrichtung* = **Hochformat**; *Jetzt gestalten*. Re-read coordinates with `getBoundingClientRect` (dm's header can offset the page by 92 px).
   2. `__panel('Fotos')`; `preview_act upload` `page.png` on `input[type=file] >> nth=0`; wait until its thumbnail exists.
   3. `__addFrame()`, `__thumb('page.png')`. Done when the new frame is selected and uncropped.
   4. `await __fitBleed([x,y,w,h])` with the page `img` box incl. bleed (≈ `[654,87,452,602]` at 1280 × 800). Never move the frame.
   5. *Vergrößern, Ausschnitt wählen* → `Home` on the **Zoomstufe** slider → ✓. Done when `__check()` shows image box = page box.
   If a helper finds nothing, take one snapshot and click by coordinates; the helpers are not yet run end to end.
5. **Verify.** One `preview_snapshot` with image. Done when every sticker is complete, each has its own magenta line, no two lines touch, and every line is inside the page. A touching pair → redo from step 2 with `--gap` +1.
6. **Hand over.** Report layout, sheets, price, and that the cart may already hold items. The user presses *In den Warenkorb*.

Why the recipe is shaped this way, and editor quirks: [docs/editor-notes.md](docs/editor-notes.md), read when a step misbehaves.
