# Setup and commands

Requires local file and command access and Python 3.9 or later. First-time dependency setup and dm Foto uploads need internet access.

Use the directory containing `SKILL.md` as the skill path. In these examples, replace `SKILL_DIR`, `INPUT` and `OUTPUT` with the actual paths and quote paths with spaces. Keep the environment, output and browser profile in a writable location outside the skill directory.

## Pack and render

First prepare and verify cleaned PNGs as described in [artwork cleanup](artwork.md); pass that working folder as `INPUT`. The packing and rendering scripts do not remove white outlines or fringe noise.

Reuse a compatible virtual environment or create one with `python3 -m venv ENV` (on Windows, `py -3 -m venv ENV`). With the environment’s Python, install the dependencies once.

```sh
python -m pip install -r SKILL_DIR/scripts/requirements.txt
python SKILL_DIR/scripts/nest.py INPUT --out OUTPUT
python SKILL_DIR/scripts/compose.py OUTPUT/layout.json
```

For multiple sheets, pass `OUTPUT/manifest.json` to the composer instead. It writes one upload PNG into each sheet directory. With one sheet, the composer writes `OUTPUT/page.png`. Use a fresh output directory for each run. Keep the input PNGs in place until rendering finishes.

| Request | Packer option |
| --- | --- |
| 5 cm short side | `--short 50` |
| Two nonempty sheets, with overflow reported | `--pages 2` |
| Resize all artwork to fit two sheets | `--maximize-size --pages 2` |
| Upright designs only | `--angles 0` |
| Landscape paper | `--sheet 170x126` |

Read `unplaced` from the generated layout or manifest to identify overflow. The size uses the artwork bounds at alpha greater than 8/255. The scripts trim padding outside those bounds. Preview PNGs show estimated cut lines. Print PNGs are transparent at 300 dpi; standard Freiform uses 3 mm bleed on every side by default.

For **Express Freiform**, the observed landscape editor has approximately 152.125 × 100.987 mm trim and 2 mm bleed per side. Verify the current editor geometry before relying on these values. Pack and render with matching dimensions and bleed, for example:

```sh
python SKILL_DIR/scripts/nest.py INPUT --sheet 152.125x100.987 --pages 2 --out OUTPUT
python SKILL_DIR/scripts/compose.py OUTPUT/manifest.json --bleed 2
```

Choose the page count based on the request. With a fixed page count, check for unplaced designs; do not silently shrink them. Each different sheet needs its own Express project.

## Upload and align in dm Foto

Install the browser dependency with the same environment’s Python when needed.

```sh
python -m pip install "playwright>=1.48"
python -m playwright install chromium
python SKILL_DIR/scripts/align_dm.py OUTPUT/manifest.json --profile OUTPUT/dm-browser
```

Use `OUTPUT/layout.json` for one sheet. The profile keeps the projects in a dedicated browser session. For an open review window, add `--show` and run the command in a background terminal session. The process stays open while the user reviews. Read `OUTPUT/dm-review.json` when placement finishes for project URLs, screenshots and review status. Use [editor checks](editor.md) when the report flags a problem.

The adapter targets standard Freiform; use the shared browser and [editor checklist](editor.md) for Express and for requests that continue to [ordering](ordering.md). A project URL in the adapter report identifies the observed editor page and may require the same browser session to resume.
