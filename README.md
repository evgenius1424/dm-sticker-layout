# dm Sticker Layout — AI-powered sticker printing at dm Foto

**From a folder of PNGs to real, die-cut stickers at your local dm — just by asking your AI assistant.**

Clean your artwork, fit it onto sticker sheets, let the assistant upload and align every motif in the dm Foto editor, then finish checkout on dm and use the pickup code dm gives you at the photo terminal. No more manually dragging, resizing or positioning stickers in the editor.

Built for **dm Foto Freiform Sticker Express-Abholung** in Germany.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg?logo=python&logoColor=white)](#requirements)
[![Agent skill](https://img.shields.io/badge/Agent_Skill-dm--sticker--layout-6E56CF.svg)](skills/dm-sticker-layout/SKILL.md)

[**Get started**](#get-started) · [See how it works](#how-it-works) · [Clean artwork](#standalone-sticker-cleaner)

## Give your stickers a life outside the screen

You've designed a collection of stickers — perhaps with an AI image generator, a drawing app, or your own artwork. Getting beautiful physical stickers shouldn't mean spending an evening fighting a photo editor.

This skill bridges that gap: it combines image processing, automatic sheet layout and browser automation into a single, conversational print workflow.

> Clean the stickers in my Downloads/Stickers folder, fit them onto as few dm sticker sheets as possible at a 50 mm short side, and show me the result.

Then, when you're happy with the previews:

> Prepare the Express self-printing order at my chosen dm store.

Your assistant can take care of the repetitive work. Review the basket and complete checkout directly with dm. Use the QR code or Abholcode from dm’s confirmation or email at the photo station.

## What makes it different?

| | Capability |
| --- | --- |
| **Clean artwork** | Inspect transparency, detect faint disconnected pixels, repair qualifying edge contamination and trim unwanted gray fringe around an intentional white sticker border. |
| **Intelligent sheet layout** | Pack mixed shapes and sizes efficiently, preserve proportions, choose sticker size or sheet count, and report any artwork that does not fit. |
| **Print-ready output** | Render review composites and individual 300 DPI full-bleed PNG layers for precise placement in the dm editor. |
| **Automatic editor placement** | Batch-upload motifs, align them to the bleed and reset crop zoom instead of manually placing each sticker. |
| **Artwork protection** | Compare dm's background-removed image with your file and restore your artwork when dm deletes lettering, details or the white border. |
| **Quality verification** | Check dm's actual preview for readable artwork, complete motifs and separate cut contours before checkout. |
| **Express ordering and pickup** | Prepare and verify the basket and intended store so you can complete checkout directly with dm. |

## Get started

### 1. Install the agent skill

In **Claude Code**, install it as a plugin:

```text
/plugin install dm-sticker-layout --marketplace evgenius1424/dm-sticker-layout
```

For other assistants that support [Agent Skills](https://agentskills.io), use the skills installer:

```sh
npx skills add https://github.com/evgenius1424/dm-sticker-layout --skill dm-sticker-layout -g --audit
```

Select your AI assistant when prompted. If the installer offers `find-skills`, select **No** unless you also want that optional add-on.

### 2. Ask your assistant

Use natural language instead of learning a new UI:

| I want to… | Example prompt |
| --- | --- |
| Check whether my images are ready to print | “Inspect all PNGs in ~/Downloads/Stickers for transparency noise and white-edge artifacts.” |
| Repair imperfect white borders | “Clean up the gray fringe around my stickers, but preserve their white borders and artwork.” |
| Fit a whole collection | “Pack these stickers onto two dm sheets. Try a short side of 45–50 mm.” |
| Prepare a real print order | “Upload the sheets to dm Foto Express, verify the preview and prepare checkout for my chosen store.” |
| Print at a photo terminal | “Where do I find my pickup code after I place the order?” |

The default sticker size is **50 mm on the short side**. You can specify a different size, a fixed number of sheets or a range. Originals are preserved.

### Requirements

- Python 3.9+ for the image cleanup, packing and rendering scripts. With [uv](https://docs.astral.sh/uv/) installed, their dependencies are set up automatically.
- Node.js 22.20+ if you use the `npx skills` installer.
- A compatible AI assistant with access to local files, command execution and browser automation (for dm upload and checkout preparation).
- Internet access for installation, uploads and checkout. Express Freiform must be available at your selected dm store.

## How it works

```mermaid
flowchart TD
    A["Your PNG / WebP artwork"] --> B["Analyse transparency & clean working copies"]
    B --> C["Pack motifs & render print-ready PNGs"]
    C --> D["Batch upload & align in dm Foto Express"]
    D --> E["Verify artwork & cut contours"]
    E --> F["You review the basket & complete checkout on dm"]
    F --> G["You get the pickup code from dm"]
    G --> H["Print at the dm photo terminal"]
```

Use the skill to clean or lay out artwork, prepare a basket, or review checkout. You can use the local tools without placing an order.

### Why transparency matters

A sticker can look flawless on screen but still contain nearly invisible pixels beyond its intended silhouette. Gray fringes, detached alpha noise and contaminated transparent edges can also be difficult to spot against a white background.

The cleaner makes these issues inspectable before printing. It writes lossless RGBA PNGs and detailed diagnostics, including before/after composites on light and dark backgrounds, amplified alpha, component locations, and a pixel difference map.

The goal is to preserve the artwork, fine lettering and intentional white die-cut rim — not to erase every white or translucent pixel. Finally, the assistant checks the vendor's actual cut-contour preview, because pixel cleanup alone cannot guarantee a perfect physical cut.

## Standalone sticker cleaner

You don't need to install an agent skill to use the image-cleaning utility.

```sh
git clone https://github.com/evgenius1424/dm-sticker-layout.git
cd dm-sticker-layout
python -m pip install -r skills/dm-sticker-layout/scripts/requirements.txt
python clean_stickers.py ./originals --output ./print-ready --mode dm-ready
```

Choose the cleanup mode that matches the artwork:

| Mode | Purpose |
| --- | --- |
| `dm-ready` | Recommended for dm. Remove background-removal haze, whiten stained edges of a white rim and repair its gray fringe. |
| `analyse-only` | Generate diagnostics without modifying the artwork or writing a print PNG. |
| `conservative` | Remove qualifying small, faint detached components and normalize hidden RGB while retaining visible edge colors. |
| `print-safe` | Also repair qualifying near-white, translucent exterior edge colors. |
| `white-rim` | Trim a narrow unwanted gray fringe next to a deliberate solid white rim. Review carefully: even opaque gray pixels in that band may be affected. |

Supports PNG and WebP files, including recursive directories. Output must be outside the input directory; neither originals nor existing results are overwritten. Source DPI is retained where present. The PNG output embeds the original ICC profile, or assumes and tags sRGB when no profile exists; it does not convert colors between profiles.

Use `python clean_stickers.py --help` for adjustable thresholds. Always inspect the diagnostics and the final dm preview. Cleanup is deliberately conservative, and an intentional detail may resemble unwanted noise.

## Built for real-world sticker printing

- **Private checkout and pickup.** You submit the purchase yourself on dm and access pickup codes privately through dm.
- **Express, not lab pickup.** The chosen product is Freiform Sticker Express-Abholung for self-printing at a dm photo terminal. Regular lab pickup with a delivery date is not a substitute.
- **No silent omissions.** Unplaced artwork or unavailable Express service must be reported, not silently dropped or replaced.
- **Browser automation, not an official dm API.** The skill operates the live dm Foto editor and checkout, so changes to the site or access challenges may require intervention.
- **No guaranteed perfect cut.** Image diagnostics and contour previews help catch issues, but the vendor determines the final cut; test prints can still be worthwhile.

## Documentation

- [Agent skill instructions](skills/dm-sticker-layout/SKILL.md)
- [Image cleanup and alpha diagnostics](skills/dm-sticker-layout/references/artwork.md)
- [Sheet packing, rendering and command-line setup](skills/dm-sticker-layout/references/setup.md)
- [dm Foto editor automation and recovery](skills/dm-sticker-layout/references/editor.md)
- [Express checkout and pickup](skills/dm-sticker-layout/references/ordering.md)

## Development

Run the tests and the skill format check from the repository root:

```sh
uv run --no-project --with-requirements skills/dm-sticker-layout/scripts/requirements.txt python -m unittest discover -s tests
uvx --from "git+https://github.com/agentskills/agentskills#subdirectory=skills-ref" skills-ref validate skills/dm-sticker-layout
```

[evals.json](skills/dm-sticker-layout/evals/evals.json) holds realistic tasks with pass criteria. Evals 5 to 8 cover dm's background removal with synthetic stickers and modelled dm results, so they run without opening dm. [trigger-queries.json](skills/dm-sticker-layout/evals/trigger-queries.json) lists prompts that should and should not activate the skill. Run both against your assistant when you change `SKILL.md`.

## License & affiliation

Released under the [MIT License](LICENSE).

An independent, open-source project for makers, sticker collectors, artists and anyone who wants to **print custom stickers at dm** without manually assembling sticker sheets. It is not affiliated with or endorsed by dm or CEWE.

If this saves you an evening of arranging stickers, consider giving the repository a **star** — or [share feedback](https://github.com/evgenius1424/dm-sticker-layout/issues) about your print results.
