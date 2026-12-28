# Artwork cleanup

Use the deterministic cleaner on copies before packing. It supports PNG and WebP; transparent pixels are normalised to white RGB, and only small, faint disconnected components distant from the largest visible component are removed. A detached detail may be intentional: compare diagnostics before use. `print-safe` additionally changes the RGB of qualifying near-white semitransparent pixels at an exterior edge adjoining opaque white. It retains alpha and never changes opaque pixels. Neither mode performs background removal or removes a pre-existing sticker outline.

```sh
python SKILL_DIR/scripts/clean_stickers.py INPUT --output CLEANED --mode analyse-only
python SKILL_DIR/scripts/clean_stickers.py INPUT --output CLEANED --mode print-safe
```

Use a different output directory for each run. Batch input is recursive. `analyse-only` writes diagnostics but no print PNG. `conservative` keeps existing visible edge colours; `print-safe` performs the limited white-edge repair. Review each `*-diagnostics/report.json`, before/after composites on white, black and red, amplified alpha images and the magenta difference map. Compare the cleaned image with the source at full resolution, including white features, fine details, lettering and intentional detached elements. The report lists thresholds, alpha histogram, transparent regions, changed-pixel counts and component bounding boxes. Hidden RGB normalization appears in the difference map even though it is invisible.

The cleaner uses 8-neighbour connectivity; reported disconnected components are not automatically defects. Defaults are deliberately conservative and may leave noise connected to the main shape or more visible/larger detached fragments. A near-white edge can be intentional artwork; print-safe can alter those translucent RGB values. Adjust thresholds only after inspection. If the desired result requires removing a pre-existing white outline, use a separate image-editing or segmentation method and compare carefully; do not strip white globally. Never overwrite the original. These checks do not establish that a dm terminal will generate the desired cut contour: verify its preview and, if needed, a test print.
