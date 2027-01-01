# Artwork cleanup

## Required checks for print orders

- Review every source diagnostic, then inspect every exact upload file at full resolution over light and dark backgrounds. Include handoff exports. Re-run the analysis on the upload files and verify that fully transparent pixels use white RGB. Review faint disconnected pixels and verify that any remaining islands are intentional.
- If you find stray pixels, gray fringe, halos or clipped details, tell the user which filenames or sheets are affected, what you observed, and which fix you recommend before continuing. Distinguish visible defects from diagnostic findings such as hidden RGB. Recommend `dm-ready` cleanup for haze, stained edges, faint specks or hidden RGB, white-rim cleanup for verified gray fringe on an intentional white rim, or correcting crop and placement for clipped artwork. Clean working copies and regenerate the affected upload layers. Compare the result against the source at full resolution. Preserve intentional white rims, detached details and lettering, and recheck size and spacing if cleanup changes the silhouette.
- Check every dm print preview for visible artifacts and extra, doubled or merged cut contours. Re-upload corrected layers and verify the resulting preview again. If any motif or preview still fails or cannot be inspected, stop before adding the batch to the basket or submitting it.

## Default cleanup for dm

Use `dm-ready` for background-removed and AI-generated artwork. Background removal often leaves haze that is invisible on screen and edge pixels that keep the old background colour.

```sh
python SKILL_DIR/scripts/clean_stickers.py INPUT --output CLEANED --mode dm-ready
python SKILL_DIR/scripts/clean_stickers.py CLEANED --output PREFLIGHT --mode preflight --fail-on-findings
```

- **Haze.** Removes pixels with alpha 1–32 that do not touch a more visible pixel, whether they are detached or joined to the sticker. `conservative` keeps haze that is joined, clustered or above alpha 3.
- **Faint gray specks.** Removes detached neutral specks that stay below half opacity, sit at least three pixels from the artwork and are no larger than 16 pixels, or about 42 pixels in a 1024 × 1024 image. `removed_gray_specks` lists their positions. If they are an intended pattern, such as gray dust or dots, tell the user and keep the source pixels.
- **Stained edges.** Recolours partly transparent outer edge pixels to white when the nearest opaque pixel is white. Alpha and the silhouette stay unchanged.
- **Gray rim and hidden RGB.** Applies the `targeted-gray-rim` repair and sets transparent pixels to white RGB.

dm's background removal reacts to the colour stored behind transparent pixels. In draft tests with one white-rimmed disc, grey haze became a solid speckled ring, and black or grey behind the transparency left dark flecks. White left none. Upload the PNGs from `compose.py --layers` unchanged, because exporting them again through a browser canvas stores black. With white behind the transparency, dm can also drop the white rim and cut about 2 mm outside the coloured art, so check the rim width in **Vorschau**.

Coloured art that reaches the edge, soft shadows and glows wider than two pixels, and detached details above alpha 32 stay, except faint gray specks. Coloured specks and specks with at least half opacity stay, and preflight reports them for review. A detached detail that is fainter than alpha 32 is removed, so compare `difference.png` with the source. Preflight reports the same defects as `haze_pixels` and `stained_edge_pixels`. `compose.py --layers` repeats the haze and edge repair after scaling, because resampling creates both again.

## Diagnostics and cleanup modes

Analyse every PNG and WebP before packing. Read the alpha histogram, `near_invisible_outside_main`, `visible_components_outside_largest`, `nonwhite_transparent_pixels`, and the transparent-region report. Inspect the amplified alpha and the image on light and dark backgrounds, especially around the perimeter and intentional detached details. Component counts alone do not prove defects: faint or disconnected pixels can be antialiasing or artwork, and hidden RGB is valid PNG data. A file without transparency may have a solid background; every mode prints a warning and reports `solid_background`, and the cleaner cannot remove it. Treat it as unwanted unless the user says the sticker is meant to be that rectangle. Tell them it would be printed and cut with the sticker, and remove it in a working copy with a segmentation or image-editing tool before packing. `nest.py` refuses such a file. Pass `--allow-rectangles` only after the user confirmed that the rectangle is intended. Preflight then still reports its layers.

When analysis or visual inspection suggests unwanted faint noise, fringe or non-white hidden RGB, explain the findings and recommend cleaning a copy. Start with `dm-ready`. Use `conservative` when only faint disconnected noise and hidden RGB may change; suggest `print-safe` only if a near-white outer edge appears contaminated and the user wants it repaired. If preparing artwork for printing is already requested, continue with the appropriate cleanup and show the result rather than asking permission for a routine reversible edit. State that analysis does not prove what caused a physical printing defect.

The cleaner normalises transparent pixels to white RGB and removes only small, faint disconnected components distant from the largest visible component. A detached detail may be intentional: compare diagnostics before use. `print-safe` additionally changes the RGB of qualifying near-white semitransparent pixels at an exterior edge adjoining opaque white. It retains alpha and leaves opaque pixels intact. When the user requests cleanup of a known white sticker rim, use `white-rim` to trim a narrow neutral-gray fringe beside solid white. This may soften or trim the outermost opaque gray pixels. Apply it only to artwork with an intentional white rim, and compare the result at full resolution. These modes preserve the white border.

```sh
python SKILL_DIR/scripts/clean_stickers.py INPUT --output ANALYSIS --mode analyse-only
python SKILL_DIR/scripts/clean_stickers.py INPUT --output CLEANED --mode white-rim
```

Use a different output directory for each run. Batch input is recursive. `analyse-only` writes diagnostics but no print PNG. `conservative` keeps existing visible edge colours; `print-safe` performs the limited white-edge repair. Review each `*-diagnostics/report.json`, before/after composites on white, black and red, amplified alpha images and the magenta difference map. The report counts trimmed fringe pixels separately. Compare the cleaned image with the source at full resolution, including white features, fine details, lettering and intentional detached elements. The report lists thresholds, alpha histogram, transparent regions, changed-pixel counts and component bounding boxes. Hidden RGB normalization appears in the difference map even though it is invisible.

The cleaner uses 8-neighbour connectivity; reported disconnected components are not automatically defects. Defaults are deliberately conservative and may leave noise connected to the main shape or more visible/larger detached fragments. A near-white edge can be intentional artwork; print-safe can alter those translucent RGB values. Adjust thresholds only after inspection. If the desired result requires removing a pre-existing white outline, use a separate image-editing or segmentation method and compare carefully; do not strip white globally. Never overwrite the original. These checks do not establish that a dm terminal will generate the desired cut contour: verify its preview and, if needed, a test print.

## Exact upload PNG preflight and targeted gray-rim cleanup

Run preflight after the last crop, rotation, scaling or export. Pass the file that will actually be uploaded, or a directory containing those PNGs. Preflight accepts single-frame PNGs, scans directories recursively for PNGs, and writes diagnostics without exporting a replacement. Match the report's `sha256` to the upload file if there are multiple working copies.

```sh
python SKILL_DIR/scripts/clean_stickers.py EXACT_UPLOAD.png --output PREFLIGHT --mode preflight --fail-on-findings
python SKILL_DIR/scripts/clean_stickers.py INPUT.png --output CLEANED --mode targeted-gray-rim
```

Status 2 means the exact file needs review for a solid background, haze, stained edges, gray-rim candidates, nonwhite hidden RGB, or disconnected pixels. Review intentional artwork against the source before proceeding. A zero status still requires the visual proof.

Open `gray-rim-candidates.png` to locate the white marks in the mask. The `gray_rim_candidates` report lists pixel counts, bounds and thresholds. The scan looks for horizontal or vertical runs up to three pixels wide that lead directly from exterior transparency to solid opaque white backing. It requires neutral gray and a 3×3 block of nearly white backing. This can find gray still connected to the main shape. A clear mask can miss thicker, darker, coloured or irregular defects. Check the full perimeter and interior on both white and dark backgrounds regardless of the count.

Use `targeted-gray-rim` on a working copy after confirming the candidates are unwanted fringe around an intentional white rim. The mode applies conservative cleanup plus the targeted repair. It converts the marked gray to white and reduces its opacity according to the original brightness. Narrow intentional gray details along a white edge can meet the same conditions. Compare the candidate mask, difference map and full-resolution composites against the original. If the result loses any content, return to the saved source. Preflight the final exported replacement again.

Keep the exact upload PNGs and their diagnostics for each attempt. A clean local preflight only describes those PNGs. Inspect every motif in dm's print preview after placement or re-upload, including lettering and artwork inside the contour. If a new gray trace, speck or cut defect appears there, record the affected sheet and motif, preserve the last accepted upload and layout, and verify any replacement in a fresh preview. Stop before adding the batch to the basket if an artifact is visible or a sheet remains unverified.

## Solid-white rim proof

Use a working copy when dm removes content even though the upload has the complete artwork. The test changes alpha handling and preserves the appearance on white. Keep the approved source as the comparison reference.

- Crop to the visible alpha bounds, rotate the motif as a unit, and add transparent white-RGB padding. For proofing arbitrary angles, use high-quality interpolation in RGBA. Keep the padding and angle that passed when generating the next candidate.
- Build the silhouette from alpha at or above 110 and fill enclosed holes for the candidate. Composite the pixels inside it on white using the original alpha, set that interior fully opaque, and set the exterior fully transparent with white RGB. Alpha controls opacity. RGB controls the visible color of the rim. Review intentional holes, whiskers, and other fine edges before using this threshold. Keep the source if the proof loses any detail.
- Compare on white and dark backgrounds at full resolution, then check the exact rendered upload and dm print preview. Resampling for a sheet can introduce new partial alpha at the edge. Reject any visible speck, gray trace or missing artwork, including lettering and scenery inside the cut.
