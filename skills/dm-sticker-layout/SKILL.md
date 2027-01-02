---
name: dm-sticker-layout
description: Cleans PNG or WebP sticker artwork, packs it onto dm Foto Express Freiform sheets at a chosen print size, places every motif in dm's web editor and prepares a verified basket for self-printing at a dm store kiosk. Use when the user wants to print custom or die-cut stickers at dm (dm Foto, dm-drogerie markt, CEWE editor, Freiform Sticker, Sticker Express-Abholung, Fotostation), fit many sticker images onto as few sheets as possible, remove stray pixels or gray fringe before printing stickers, check whether a dm preview is safe to order, or fix dm cut contours that clip, merge or drop artwork, even if they only say "print my stickers" in a German or dm context. Not for photo prints, photobooks, chat sticker packs or other print shops.
license: MIT
compatibility: Requires Python 3.9+ with numpy, scipy and Pillow (uv recommended), plus local file access. Uploading and basket preparation also need internet access and browser automation. Repairing artwork that dm damages needs JavaScript that can change dm's page, for example through the bundled Node.js 22+ browser helper.
---

# dm Foto Express Freiform sticker sheets

Use **Freiform Sticker Express-Abholung** for every dm order made with this skill. “dm print,” “pickup,” and “order” all mean self-printing at the dm photo station using the QR code. If Express Freiform is unavailable at the requested branch, stop and report it. Regular lab pickup with a delivery date cannot provide an Express QR code.

## Choose the scope

Do only the steps the user asked for.

| Request | Steps | Read first |
| --- | --- | --- |
| Check or clean artwork | 1, 5 | [artwork.md](references/artwork.md) |
| Fit stickers onto sheets | 1, 2, 5 | [setup.md](references/setup.md) |
| Judge a dm preview before ordering | 3, 5 | [editor.md](references/editor.md#check-the-artwork-dm-shows) |
| Place sheets in dm, or repair a bad dm preview | 1, 2, 3, 5 | [editor.md](references/editor.md) |
| Prepare an order, or ask about pickup | 1 to 5, or answer the question | [ordering.md](references/ordering.md) |

## Workflow

Copy this checklist and track it for multi-step jobs:

```
- [ ] 1. Artwork cleaned and every upload PNG passes preflight
- [ ] 2. Sheets packed, previews inspected, unplaced list empty
- [ ] 3. Motifs placed and dm's Vorschau verified for every sheet
- [ ] 4. Basket, store and Express fulfillment verified, handed to the user
- [ ] 5. Result reported
```

1. **Pass the artwork check before uploading.** Follow [artwork cleanup](references/artwork.md) for every source, clean working copies with `--mode dm-ready`, and run exact-file preflight on every upload PNG. Inspect faint disconnected pixels, transparent RGB and visible edges. Flag affected filenames and defects to the user as soon as they are found, explain the proposed fixes, then recheck the rendered files. If the cleaner reports a solid background, do not pack the file yet: say that the background would be printed and cut with the sticker, and offer to remove it in a working copy. Never assume that it is intentional. Pack it only after the user confirmed the rectangle. Never deliver a file that fails preflight without naming what is left. Confirm the artwork also passes in dm’s print preview before adding the batch to the basket. Stop the order if a visible artifact remains or any sheet is unverified.
2. **Select the product and pack.** Use a 50 mm short side for the cleaned visible artwork unless the user specifies otherwise. Follow [packing and rendering](references/setup.md#pack-and-render) for the chosen sheet geometry. Preserve proportions and inspect every preview and the unplaced list. For enlargement, compare candidate sizes against the last clean proof and check the closest cut-line and trim clearances. If the requested size and sheet count cannot accommodate every design, name every file that was left out and ask which constraint to change.
3. **Place and verify.** If you can run commands on the user's computer, run `browser.mjs place` once per sheet and follow [place a sheet with one command](references/editor.md#place-a-sheet-with-one-command). It does every step up to **Vorschau**. Do not write your own browser code or click through dm's pages. Otherwise pass the [browser access check](references/editor.md#browser-access) with your own browser tool before uploading. If neither can change dm's page, explain that dm's background removal is unreliable and ask the user to allow scripts, keep the local sheets, or continue at their own risk. With your own browser tool, use [batch placement](references/editor.md#batch-placement) for all motifs on each sheet. Both routes put every uploaded file back after dm's background removal. Tell the user what dm had damaged, and do not continue while `artworkVerified` is `false` unless the user accepted the damage you listed. When `contourCountMatches` is `false`, find the extra or missing cut in **Vorschau** before ordering. [Compare every sheet in **Vorschau** with its uploaded layers](references/editor.md#compare-vorschau-at-the-same-scale), including separate magenta contours inside trim. If damage remains or dm adds extra contours, follow [cutout recovery](references/editor.md#recover-artwork-changed-by-dm). Repack at the requested size if spacing resolves merged contours. Do not order a partial batch unless authorized.
4. **Prepare checkout and hand off.** After `browser.mjs place`, give the user the [steps to finish in the dm window](references/ordering.md#finish-in-the-separate-dm-window). With your own browser tool, follow [Express checkout](references/ordering.md) to verify the basket, selected store and Express fulfillment. Stop before any binding action and hand control to the user to complete checkout directly with dm. The user accesses pickup codes privately in dm’s confirmation or email. Keep confirmation screens and pickup codes outside agent inspection, captures, files and chat.
5. **Report.** If the sheet waits in the dm window, start with that and the steps to finish the order. Name every sticker with a preflight finding, even a small one. Give size, sheet count, unplaced filenames, artwork output links and the last verified pre-purchase dm screen. Identify any blocked step or placement issue.

## Scripts

Run these rather than reimplementing them. Each supports `--help`. `SKILL_DIR` is the directory containing this file. Run the last two commands on each layers folder: `page-layers` for a single sheet, `sheet-01-layers`, `sheet-02-layers` and so on for several. Check first if `uv` is installed. Without it, create the [virtual environment](references/setup.md#pack-and-render) before the first command and replace everything up to `requirements.txt` with its `python`.

```sh
uv run --no-project --with-requirements SKILL_DIR/scripts/requirements.txt SKILL_DIR/scripts/clean_stickers.py INPUT --output CLEANED --mode dm-ready
uv run --no-project --with-requirements SKILL_DIR/scripts/requirements.txt SKILL_DIR/scripts/nest.py CLEANED --sheet 152.125x100.987 --out SHEETS
uv run --no-project --with-requirements SKILL_DIR/scripts/requirements.txt SKILL_DIR/scripts/compose.py SHEETS/manifest.json --bleed 2 --layers
uv run --no-project --with-requirements SKILL_DIR/scripts/requirements.txt SKILL_DIR/scripts/clean_stickers.py LAYERS --output PREFLIGHT --mode preflight --fail-on-findings
node SKILL_DIR/scripts/browser.mjs place LAYERS VORSCHAU.png
```

- `scripts/compare_artwork.py UPLOAD DM_IMAGE` reports what dm's background removal deleted. Run it whenever you have both images, because missing borders and lines are easy to overlook.
- A job that fits on one sheet writes `layout.json` instead of `manifest.json`. Pass that file to `compose.py`.
- `scripts/editor.js` is evaluated inside dm’s editor page. `browser.mjs` loads it by itself. See [editor.md](references/editor.md#batch-placement).
- `scripts/browser.mjs place` opens a separate browser window, places one sheet in a new dm draft and saves a picture of **Vorschau**. It needs Node.js 22+ and no browser extension. It orders nothing.

## Gotchas

- `nest.py` and `compose.py` default to the lab product (126 × 170 mm, 3 mm bleed). Always pass the Express `--sheet` and `--bleed` values shown above.
- `nest.py` exits with status 0 even when artwork did not fit. Read `unplaced` in the JSON output.
- `scripts/align_dm.py` opens the lab-pickup product. Do not use it for Express orders.
- A matching contour count does not prove the artwork survived. dm’s background removal can drop lettering, scenery, fine lines or the white border inside a correct outline. The uploaded files are then fine: place the same files again with `placeSheet` in a fresh project. Read `artworkChecks` from `placeSheet`, then compare each motif in **Vorschau** with its upload.
- In `artworkChecks`, `restored` means that dm damaged the motif and it is already repaired. `solid-background` means that its background must be removed in a working copy, or confirmed by the user and passed in `allowRectangles`, before it is placed again. `not-checked` means that you must compare it with its upload in **Vorschau**. See the [status table](references/editor.md#check-the-artwork-dm-shows).
- The cleaner refuses to reuse existing results. Use a fresh output directory for each run.
