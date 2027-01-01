# Setup and commands

Requires local file and command access and Python 3.9 or later. First-time dependency setup and dm Foto uploads need internet access.

Use the directory containing `SKILL.md` as the skill path. In these examples, replace `SKILL_DIR`, `INPUT` and `OUTPUT` with the actual paths and quote paths with spaces. Keep the environment, output and browser profile in a writable location outside the skill directory.

## Pack and render

First prepare and verify cleaned PNGs as described in [artwork cleanup](artwork.md); pass that working folder as `INPUT`. The packing and rendering scripts do not remove white outlines or fringe noise.

Use the `uv run` commands in [SKILL.md](../SKILL.md#scripts) when `uv` is available. They install the dependencies automatically, so skip the environment setup. Otherwise reuse a compatible virtual environment or create one with `python3 -m venv ENV` (on Windows, `py -3 -m venv ENV`). With the environment’s Python, install the dependencies once.

```sh
python -m pip install -r SKILL_DIR/scripts/requirements.txt
python SKILL_DIR/scripts/nest.py INPUT --sheet 152.125x100.987 --pages N --out OUTPUT
python SKILL_DIR/scripts/compose.py OUTPUT/manifest.json --bleed 2 --layers
```

Replace `N` with the requested sheet count. If the packer writes a single `OUTPUT/layout.json`, pass that file to the composer. Omit `--pages` when the user leaves sheet count open. The observed Express trim is 152.125 × 100.987 mm with 2 mm bleed per side. Verify the live editor if the geometry changes.

- Use `--short MM` for a specified size. The packer defaults to 50 mm and keeps all stickers upright if rotation fits the same number on the requested sheets. If the sheet count is open, rotation can also save a sheet. At equal capacity, `--maximize-size` stays upright unless you explicitly pass `--min-gain` to trade orientation for a larger size. Use `--angles 0` to require upright artwork.
- For a mix of exact sizes, pass `--sizes sizes.json` with an object mapping every artwork path to its visible short side in mm. Resolve paths relative to the JSON file. The composer uses the per-motif sizes in the layout. Use version 2 calibration to apply measured cuts to mixed sizes.
- For a requested range, try the preferred size first, then the lower end. A second attempt with `--border 3 --gap 3` can fit more motifs. Use dm’s live print preview to verify spacing. If the requested size and count still leave any unplaced design, ask which constraint to change.
- Check every layout or manifest’s `unplaced` list and inspect each preview. Use a fresh output directory and keep the original input paths available until rendering finishes.
- The composer writes a composite for review and a `*-layers` folder for each sheet. Upload those uniquely named 300 dpi full-bleed layers to dm. Each contains one motif at its packed coordinates. The layer render also clears the haze and tinted white edges introduced by resampling and normalizes fully transparent RGB.

## Pack with measured cuts

For a layout with fixed per-motif sizes, pass `--calibration cuts.json` to use cut silhouettes you measured from the dm editor. Start with a visible, unclipped magenta outline for an isolated motif at the intended size, angle and upload padding. Use the same cleaned artwork and layer preparation as the run you are calibrating. A merged outline represents multiple motifs and cannot be assigned to one.

Use `dmSticker.measureCuts()` for sampled displayed outlines in trim-relative millimeters. For a manual trace, use the displayed trim and its physical width and height to convert coordinates. Trace the center of the magenta stroke in order around the cut, including concavities. Subtract the placed artwork center before converting each point. That center is the center of the alpha-cropped source before rotation, carried through rotation and placement. For a non-right angle, use the placement center rather than the center of the tight visible bounds. Positive x is right and positive y is down. Record the clockwise angle used by `nest.py` relative to the input artwork, including any rotation baked into the uploaded layer.

Save the trace as a version 1 JSON file. The coordinates below illustrate the format.

```json
{
  "version": 1,
  "short_mm": 40,
  "motifs": [
    {
      "file": "cleaned/motif.png",
      "angle": 0,
      "points_mm": [[-22, -27], [21, -25], [22, 27], [-18, 26], [-22, 9]]
    }
  ]
}
```

```sh
python SKILL_DIR/scripts/nest.py INPUT --sheet 152.125x100.987 --short 40 --calibration cuts.json --out OUTPUT
```

- Paths are relative to the calibration file or absolute. Each path must identify a packing input. Supply one simple closed outline per file and angle. The final point is connected to the first automatically.
- Version 1 accepts one common `short_mm`. Version 2 puts `short_mm` inside each motif entry and supports both `--short` and `--sizes sizes.json`. Every recorded size must match its requested size. Use `--measured-only` to leave unsampled files or angles unplaced. Otherwise the packer estimates their contours. Check `unplaced` and each placement's `cut_source`.
- Measured outlines already include dm's cut offset. `--border` and `--smooth` apply to estimated cuts. The packer reserves clearance using `--gap` and includes any visible artwork outside the traced cut in its occupied area.
- The preview shows the outline used for each placement. Tracing precision, rasterization, orientation and upload padding can affect the result. Verify the magenta contours, the artwork and the trim in dm’s live print preview before proceeding.

## Replay an existing proof

Archive each sheet's exact full-bleed upload PNGs, file hashes, trim and bleed, layout and measured cuts. To repeat the proven result, verify the SHA-256 values and upload those PNGs into fresh Express drafts with the same geometry. Reuse the proof's canvas position, angle and size. Rerendering from layout JSON produces a new upload and requires a fresh proof.

In a 24-motif repeat test with unchanged PNGs, 23 sampled outlines matched exactly and the worst measured boundary difference was 0.082 mm. A separate 1 mm translation trial changed the recorded shape by up to 0.63 mm after accounting for the move. Use measured outlines to plan viable changes and verify every changed upload in dm before ordering.

## Upload and align in dm Foto

Use the shared browser and follow the [Express editor checklist](editor.md). Continue to [Express ordering and pickup](ordering.md) when requested.

## Enlarge after a clean proof

Use the last visually verified dm layout as the baseline. Record the visible artwork short side of each motif in millimeters, the accepted upload angle, and the minimum cut-to-cut and cut-to-trim gaps. Compute the preview scale using the visible trim dimensions. Measure between the magenta paths at their closest points. White space in the middle cannot establish clearance along the sheet edges.

Try a larger common size if the user requests uniform sizing. Otherwise also try enlarging individual motifs whose neighbors and trim leave room. Move motifs into open areas before shrinking the whole sheet. Use contour geometry to choose candidates, preserve proportions and verified orientations, and keep the required sheet and design counts. A bounded packer result is a candidate size. Confirm each revised sheet in dm and report the last clean sizes and tightest measured gaps.
