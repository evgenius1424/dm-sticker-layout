# Setup and commands

Requires local file and command access and Python 3.9 or later. First-time dependency setup and dm Foto uploads need internet access.

Use the directory containing `SKILL.md` as the skill path. In these examples, replace `SKILL_DIR`, `INPUT` and `OUTPUT` with the actual paths and quote paths with spaces. Keep the environment, output and browser profile in a writable location outside the skill directory.

## Pack and render

First prepare and verify cleaned PNGs as described in [artwork cleanup](artwork.md); pass that working folder as `INPUT`. The packing and rendering scripts do not remove white outlines or fringe noise.

Reuse a compatible virtual environment or create one with `python3 -m venv ENV` (on Windows, `py -3 -m venv ENV`). With the environment’s Python, install the dependencies once.

```sh
python -m pip install -r SKILL_DIR/scripts/requirements.txt
python SKILL_DIR/scripts/nest.py INPUT --sheet 152.125x100.987 --pages N --out OUTPUT
python SKILL_DIR/scripts/compose.py OUTPUT/manifest.json --bleed 2 --layers
```

Replace `N` with the requested sheet count. If the packer writes a single `OUTPUT/layout.json`, pass that file to the composer. Omit `--pages` when the user leaves sheet count open. The observed Express trim is 152.125 × 100.987 mm with 2 mm bleed per side. Verify the live editor if the geometry changes.

- Use `--short MM` for a specified size. The packer defaults to 50 mm and keeps all stickers upright if rotation fits the same number on the requested sheets. If the sheet count is open, rotation can also save a sheet. At equal capacity, `--maximize-size` stays upright unless you explicitly pass `--min-gain` to trade orientation for a larger size. Use `--angles 0` to require upright artwork.
- For a requested range, try the preferred size first, then the lower end. A second attempt with `--border 3 --gap 3` can fit more motifs. Use dm’s live print preview to verify spacing. If the requested size and count still leave any unplaced design, ask which constraint to change.
- Check every layout or manifest’s `unplaced` list and inspect each preview. Use a fresh output directory and keep the original input paths available until rendering finishes.
- The composer writes a composite for review and a `*-layers` folder for each sheet. Upload those uniquely named 300 dpi full-bleed layers to dm. Each contains one motif at its packed coordinates. The layer render also clears detached pixels of alpha 1–8 introduced by resampling and normalizes fully transparent RGB.

## Upload and align in dm Foto

Use the shared browser and follow the [Express editor checklist](editor.md). Continue to [Express ordering and pickup](ordering.md) when requested.
