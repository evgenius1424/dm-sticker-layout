---
name: dm-sticker-layout
description: Pack sticker PNGs at a fixed physical size onto dm Foto Freiform Sticker sheets. Use for questions about how many stickers fit, arranging a folder across one or more sheets, exporting transparent print PNGs, or placing them in the dm Foto editor.
---

# dm Foto sticker sheets

1. **Resolve the job.** Use the supplied PNGs or folder. Default to a **40 mm short side per sticker**, measured across the visible artwork before rotation. Preserve each design’s aspect ratio and use 126 × 170 mm portrait sheets unless requested otherwise. With no sheet count, fit the batch across as few sheets as the search finds. A requested count sets the number of nonempty sheets and caps capacity. Keep the requested size and report any designs left over. Use `--maximize-size` only when the user asks to resize the batch to fill a fixed number of sheets.
2. **Pack and render.** Install [requirements.txt](requirements.txt) into a Python virtual environment. From this skill folder, run `python nest.py INPUT --short 40 --out OUTPUT` with that environment’s Python. Add `--pages N` for a sheet count, `--sheet 170x126` for landscape, or `--angles 0` to keep every design upright. Compose with `python compose.py OUTPUT/layout.json` for one sheet or `python compose.py OUTPUT/manifest.json` for several. Use a fresh output directory for each run. See the [README](README.md) for executable examples.
3. **Check the output.** Review every `preview.png` against its input designs and check the `unplaced` list in the layout or manifest. Confirm that complete motifs fit inside trim and have distinct estimated cut lines. Hand over the transparent page PNGs. The magenta outlines in previews are guides. If artwork has a solid background or stray detached pixels, call out any unwanted contours. Preserve visible artwork and ask before removing backgrounds or changing designs.
4. **For dm editor placement**, follow the [editor checklist](docs/editor-notes.md) for each sheet. Match the orientation, use one empty photo frame, stretch from its corners, reset **Zoomstufe** to minimum, and visually verify every magenta cut contour after the editor finishes processing. If the editor joins contours, increase `--gap` or `--border` and repack at the same size, then report any capacity change. Leave the cart and checkout to the user.

Report the artwork size, sheet count, number placed and any unplaced filenames. Quote a price only from the current configurator.
