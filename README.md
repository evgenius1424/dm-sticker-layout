# dm Sticker Layout

Pack transparent PNG designs onto **dm Foto Freiform Sticker** sheets at a predictable print size. Start with a **40 mm short side per design**, set a sheet count if you have one, and get one transparent upload PNG per sheet.

- **Fit more at the same size.** The packer uses artwork silhouettes, accounts for estimated cut borders and spacing, and tries rotations when they improve capacity.
- **See exactly what fits.** Each sheet has a layout and a visual cut preview. A sheet limit produces an explicit list of any designs left over.
- **Prepare files locally.** The Python tools work from a terminal. [SKILL.md](SKILL.md) gives any compatible assistant the same workflow. The [dm editor checklist](docs/editor-notes.md) covers placement and the final cut check.

## Quick start

Requires Python 3.9 or later. Activate your virtual environment before running the examples. On Windows, use `.venv\Scripts\activate` in Command Prompt or `.venv\Scripts\Activate.ps1` in PowerShell.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python nest.py ~/Downloads/Stickers --short 40 --pages 2 --out out-two
python compose.py out-two/manifest.json
```

With two nonempty sheets, the upload files are `out-two/sheet-01/sheet-01.png` and `out-two/sheet-02/sheet-02.png`. Each directory also contains `preview.png` and `layout.json`. Whenever only one sheet is produced, compose `out-two/layout.json` to create `out-two/page.png`. Use a fresh output directory for each run, and keep the source PNGs in place until composition finishes.

| Goal | Options for `nest.py` |
| --- | --- |
| Fit as many designs as possible on one sheet at 4 cm | `--short 40 --pages 1` |
| Fit all designs at 4 cm, adding sheets as needed | Omit `--pages` and `--short` |
| Fit the full batch onto two sheets by changing the common size | `--maximize-size --pages 2` |
| Keep designs upright | `--angles 0` |
| Match the landscape editor | `--sheet 170x126` |

Input folders are scanned for PNGs at the top level. You can also pass individual PNG paths or pass a file more than once for duplicates. The short side is the smaller dimension of the visible artwork’s bounding box, excluding transparent padding and edge pixels at or below 8/255 alpha outside that box. The search is heuristic, so a difficult layout may benefit from more `--tries` or a larger `--budget`.

Portrait output uses a 126 × 170 mm trimmed sheet, 3 mm bleed on each edge, and 300 dpi (1559 × 2079 px). The local contours are estimates. Check dm’s generated magenta paths after placement, particularly for artwork with disconnected details. Upload the transparent print PNGs, leaving the cut-guide previews for review.

## Align in dm Foto from the terminal

Install the optional browser adapter and run it against the composed layout. Use `layout.json` for one sheet and `manifest.json` for multiple sheets.

```sh
python -m pip install "playwright>=1.48"
python -m playwright install chromium
python align_dm.py out-two/manifest.json --show
```

The command creates a separate project for each sheet, uploads the artwork, fits the frame to the bleed, and resets the zoom. It reports the cut count and saves a screenshot and project URL for each sheet in `dm-review.json`. Use `--show` to leave the aligned projects open for review. Omit it for a background run. The dedicated browser profile lives in `.dm-browser/` by default. Review the cut lines before adding sheets to the cart. See the [automation research](docs/automation-research.md) for related tools and vendor documentation.

## Use as a skill

Open [SKILL.md](SKILL.md) in any assistant with local file and command access, or install the entire folder as a skill using your assistant’s usual method. Use [editor.js](editor.js) optionally in the dm editor’s browser console.

## Development

```sh
python -m unittest discover -s tests -v
```

MIT licensed. Independent of dm-drogerie markt and CEWE.
