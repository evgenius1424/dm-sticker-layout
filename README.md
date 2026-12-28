# dm Sticker Layout

Turn a folder of PNGs into **dm Foto sticker sheets**. Choose a sticker size or sheet count, and ask the skill to upload and align the result when you’re ready.

## Install

Requires Node.js 22.20+ for the installer. Run this once and select your assistant when prompted.

```sh
npx skills add https://github.com/evgenius1424/dm-sticker-layout --skill dm-sticker-layout -g --audit
```

If the installer offers `find-skills`, choose **No**. It is an optional add-on from the installer.

Then ask your assistant:

> Make sticker sheets from the PNGs in ~/Downloads/Stickers and show me what fits.

Ask for Express self-printing to prepare an order for a dm photo terminal and retrieve its pickup code. The skill also supports standard Freiform pickup.

[Skill](skills/dm-sticker-layout/SKILL.md) · [MIT license](skills/dm-sticker-layout/LICENSE)

## Clean transparency

Python 3.9+ is required. Install Pillow, NumPy and SciPy with `python -m pip install -r skills/dm-sticker-layout/scripts/requirements.txt`, then run:

```sh
python clean_stickers.py ./originals --output ./print-ready --mode print-safe
```

Use `--mode conservative` to retain edge colours, or `--mode analyse-only` to write diagnostics without a print image. PNG and WebP files are supported, including recursive directories. Output must be outside an input directory; existing results and original files are never overwritten. For each file the utility writes a lossless RGBA PNG, JSON alpha histogram, component locations and changed-pixel counts, plus before/after composites, amplified alpha and a difference map. Use `--help` for adjustable thresholds.

The cleaner only removes small, faint detached components away from the largest silhouette. Print-safe adjusts the colour of qualifying near-white translucent exterior edge pixels; it does not remove a baked-in white outline. Use `--mode white-rim` for unwanted gray fringe around a deliberately white border. It trims a narrow exterior band next to solid white and may soften even opaque gray pixels in that band. Fully transparent RGB values are made white. Review diagnostics and the dm preview before printing; no automatic method can guarantee a perfect cut or that every modified translucent pixel is unwanted. PNG output preserves source DPI where present and embeds the source ICC profile, or assumes and tags sRGB when the input has no profile; it does not transform colours between profiles.
