# dm Sticker Layout

**You bring the stickers. The layout is done for you.**

Turn a folder of sticker images into real, die-cut stickers from your local dm. Your AI assistant cleans the files, fits them onto sheets and places them in dm's photo editor. You check the preview, pay at dm and print at the photo station.

![Six sticker files on the left, and the same six packed onto one dm sheet with a separate cut line around each](docs/images/hero.png)

_Demo artwork, packed by this tool at 34 mm. The pink lines are its estimated cut lines._

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg?logo=python&logoColor=white)](#requirements)
[![Agent skill](https://img.shields.io/badge/Agent_Skill-dm--sticker--layout-6E56CF.svg)](skills/dm-sticker-layout/SKILL.md)

[**Get started**](#get-started) · [Why use it](#why-use-it) · [How it compares](#how-it-compares) · [Clean artwork only](#standalone-sticker-cleaner)

## It starts with one sentence

> Put the stickers in my Downloads/Stickers folder on as few dm sheets as possible and show me the result.

When you like the preview:

> Prepare the Express order at my dm store.

There is no dragging, resizing or rotating, and no printer or cutting machine to buy. dm's Express sheet cost €2.95 when we checked on 1 January 2027.

## Why use it

- **It fits more onto each sheet.** Stickers are packed by their real shape, not as rectangles. You choose the size or the number of sheets, and anything that does not fit is reported.
- **It fills in dm's editor for you.** In our test, five stickers were uploaded and placed in about two seconds. Dragging them by script took eleven.
- **It protects your artwork.** dm runs its own background removal on every sticker, which can delete words and fine details. The skill puts your original back on every sticker and tells you what dm had damaged.
- **It finds the pixels you can't see.** Faint specks and gray fringes that look fine on screen can show up in print. They are cleaned before upload, and your originals stay untouched.
- **You stay in control of the order.** The assistant stops before the purchase. You review the basket, pay and get your pickup code directly from dm.

![The same four test stickers after dm's background removal on the left, and with the original artwork restored on the right](docs/images/cutout-vs-original.png)

_Left: dm's background removal deleted the caption, blackened the fence and added specks. Right: the same files with the original artwork restored. Screenshots from dm's editor with test shapes._

## How it compares

**As far as we know, this is the first tool that lays out and places stickers in dm's Freiform editor for you.** We searched GitHub and the web on 1 January 2027 and found no other. If you know of one, please [tell us](https://github.com/evgenius1424/dm-sticker-layout/issues).

| | Prints at a dm store | Packs by sticker shape | Places the stickers for you | Own cutter needed |
| --- | --- | --- | --- | --- |
| **dm Sticker Layout** | Yes | Yes | Yes, in dm's editor | No |
| dm's editor by hand | Yes | You arrange them | No | No |
| [StickerPix Agent Kit](https://gist.github.com/pedramamini/913f981bc1087bc87d0eb8ddd14765d9) | No | On a grid | Yes, in Cricut Design Space | Yes, a Cricut StickerPix |
| [StickerNest](https://github.com/4FCG/StickerNest) | No | Yes | No, it exports files | Yes |

## Get started

### 1. Install the skill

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

| I want to… | Example |
| --- | --- |
| Print a whole collection | “Pack these stickers onto two dm sheets. Try 45 to 50 mm.” |
| Check my files first | “Inspect the PNGs in ~/Downloads/Stickers for stray pixels and stained edges.” |
| Order | “Upload the sheets to dm Foto Express, check the preview and prepare checkout for my store.” |

Stickers are **50 mm on the short side** unless you ask for another size.

### 3. Print at dm

Check the basket, pay at dm, and use the code from dm's confirmation at the photo station.

### Requirements

- Python 3.9+ for the image cleanup, packing and rendering scripts. With [uv](https://docs.astral.sh/uv/) installed, their dependencies are set up automatically.
- Node.js 22.20+ for the `npx skills` installer and for the helper that opens a separate Chrome, Edge, Brave or Chromium window for dm.
- A compatible AI assistant with access to local files, command execution and browser automation (for dm upload and checkout preparation). dm's background removal often damages stickers, and the assistant can only repair them if it may run scripts on dm's page. Assistants that can run commands do this in the separate window, without a browser extension. If yours can't, [Playwright MCP](https://github.com/microsoft/playwright-mcp), [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp) and [T3 Code](https://t3.codes/download) are free alternatives.
- Internet access for installation, uploads and checkout. Express Freiform must be available at your selected dm store.

## How it works

```mermaid
flowchart LR
    A["Your images"] --> B["Clean"]
    B --> C["Pack onto sheets"]
    C --> D["Place in dm's editor"]
    D --> E["Check artwork and cut lines"]
    E --> F["You pay at dm"]
    F --> G["Print in store"]
```

Before uploading, the skill checks that dm's editor still works the way it expects. If dm has changed it, the skill switches to a slower method, and the assistant tells you.

### Why transparency matters

A sticker can look flawless on screen but still contain nearly invisible pixels beyond its intended silhouette. Gray fringes, detached alpha noise and contaminated transparent edges can also be difficult to spot against a white background.

The cleaner makes these issues inspectable before printing. It writes lossless RGBA PNGs and detailed diagnostics, including before/after composites on light and dark backgrounds, amplified alpha, component locations, and a pixel difference map.

The goal is to preserve the artwork, fine lettering and intentional white die-cut rim, not to erase every white or translucent pixel. Finally, the assistant checks the vendor's actual cut-contour preview, because pixel cleanup alone cannot guarantee a perfect physical cut.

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

[evals.json](skills/dm-sticker-layout/evals/evals.json) holds realistic tasks with pass criteria. [trigger-queries.json](skills/dm-sticker-layout/evals/trigger-queries.json) lists prompts that should and should not activate the skill. Evals 5 to 8 cover dm's background removal with synthetic stickers and modelled dm results, so they run without opening dm. Run both against your assistant when you change `SKILL.md`.

## License & affiliation

Released under the [MIT License](LICENSE).

An independent, open-source project for makers, sticker collectors, artists and anyone who wants to **print custom stickers at dm** without manually assembling sticker sheets. It is not affiliated with or endorsed by dm or CEWE.

If this saves you an evening of arranging stickers, consider giving the repository a **star** or [share feedback](https://github.com/evgenius1424/dm-sticker-layout/issues) about your print results.
