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
| 4 cm short side | `--short 40` |
| Two nonempty sheets, with overflow reported | `--pages 2` |
| Resize all artwork to fit two sheets | `--maximize-size --pages 2` |
| Upright designs only | `--angles 0` |
| Landscape paper | `--sheet 170x126` |

Read `unplaced` from the generated layout or manifest to identify overflow. The size uses the artwork bounds at alpha greater than 8/255. The scripts trim padding outside those bounds. Preview PNGs show estimated cut lines. Print PNGs are transparent at 300 dpi. Pass the Express bleed explicitly to the composer.

For **Express Freiform**, the observed landscape editor has approximately 152.125 × 100.987 mm trim and 2 mm bleed per side. Verify the current editor geometry before relying on these values. Pack and render with matching dimensions and bleed, for example:

```sh
python SKILL_DIR/scripts/nest.py INPUT --sheet 152.125x100.987 --pages 2 --out OUTPUT
python SKILL_DIR/scripts/compose.py OUTPUT/manifest.json --bleed 2
```

Choose the page count based on the request. With a fixed page count, check for unplaced designs; do not silently shrink them. Each different sheet needs its own Express project.

## Upload and align in dm Foto

Use the shared browser and follow the [Express editor checklist](editor.md). Continue to [Express ordering and pickup](ordering.md) when requested.
