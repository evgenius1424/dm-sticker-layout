# dm Foto editor checklist

## Batch placement

1. Open a fresh Express project per distinct sheet from the [Express configurator](https://foto.dm.de/onsite/freiform-sticker-konfigurator.html) → **Weiter**. Use a desktop-width viewport. Verify any store prompt against the requested branch. For multiple sheets, keep one tab per project and overlap uploads and placement when the tabs show distinct project IDs. Verify previews individually and add to the shared basket serially.
2. Pass the [browser execution gate](#browser-execution-gate) in that project before uploading.
3. Open **Fotos**, then upload the sheet’s entire `*-layers` folder in one file-input action. Pass the individual PNG paths to `.panel-toolbar-button.ed-cw-file-select input[type=file]` when several inputs are present. Dismiss an upload tip if it blocks the editor.
4. Run `dmSticker.placeSheet(["exact-first.png", "exact-second.png"], { method: "state" })` using the uploaded basenames. It waits for the uploads, sets every frame to the full bleed through dm's editor state, restores the crop after dm's background removal, and waits for the cut contours. No dragging, zooming or rotating is needed because each layer already holds its motif at the packed position and angle.
   - If placement times out or throws, inspect the existing thumbnails and frames before retrying. Reuse an empty draft when safe. If a partial placement needs a fresh draft, run the gate again.
   - Check `artworkVerified` and `artworkChecks`. The helper compares dm's image of every motif with its upload and puts the original back when dm changed it. See [check the artwork dm shows](#check-the-artwork-dm-shows).
5. Check the returned frame and contour counts, then inspect dm’s **Vorschau**. Each motif needs a complete, separate magenta contour inside trim and every letter must be readable. Compare the print preview directly with the source and verify interior scenery, lettering, fine details, and the white rim. Follow [cutout recovery](#recover-artwork-changed-by-dm) when they differ. Compare visible artwork size and position against the packed proof using trim-relative measurements. Check cut spacing and trim clearance with `dmSticker.measureCuts()`. Report verification for the exact layers and draft inspected. Continue to the [basket flow](ordering.md) only within the requested scope.

## Browser execution gate

dm changed the synthetic rim in both writable benchmark runs. The helper restored all three cleaned uploads in each run and dm regenerated their contours. In the UI proof, default crop hid the lettering. Resetting crop made it visible, but the available drag control failed to fit the frame and the proof missed the planned size and position.

1. Before opening drafts, confirm the session can upload local files, inspect **Vorschau**, and execute writable JavaScript in the dm page context. Use the shared browser or an explicitly selected, supported browser. A read-only DOM session can inspect results, but cannot run artwork restoration.
2. In each active dm project, evaluate [editor.js](../scripts/editor.js) and await `dmSticker.preflight()`. Opening panels during preflight is expected. Require `method === "state"` and `canRestoreArtwork === true` before uploading. Record the draft URL, result and any missing capabilities. The check confirms the restoration method is present. Use actual placement and **Vorschau** to confirm restoration and regenerated cuts.
3. If any capability is missing, stop automated placement before uploading. Preserve open drafts, provide any local composite and upload layers, and report each sheet's status and blocker. For an explicitly requested UI trial, follow [accessibility placement](#accessibility-placement). Keep an incomplete draft out of the basket.

### Choose a browser

- **T3 Code** is the preferred route when available. Its shared preview exposes writable page evaluation. Run the same preflight on dm before uploading.
- **ChatGPT or Codex**. Check the current browser tool and any workspace policy for `foto.dm.de`. In a managed desktop workspace, ask the administrator about the documented developer access, allowed origins and upload controls if those controls are the blocker. Verify that the session actually exposes writable page execution before retrying. With read-only access, return local proofs or move the job to T3 Code or another explicitly supported writable browser. [Browser documentation](https://developers.openai.com/codex/app/browser.md)
- **Claude Code**. If available, connect Claude in Chrome with `claude --chrome` and use `/chrome` to check the connection and permissions. Approve access to dm when prompted. Site permission alone does not establish writable page execution. Check the tools exposed in the session and run the same preflight. In Claude sessions without this capability, return local proofs or use T3 Code or another supported writable browser. [Claude Code Chrome integration](https://code.claude.com/docs/en/chrome)

## Run and measure a batch

- Start with a desktop-width viewport and one or two active editor tabs. Keep the sheet number, draft URL, upload filenames and proof status together. Close rejected scratch proofs before opening a new batch. A tab-capacity error means reuse or close an idle tab before another open.
- After **Weiter**, wait for the intended project URL and editor controls before opening **Fotos**. Verify that the toolbar uploader resolves to one input and upload the whole sheet in one action. If upload or placement times out, reconcile visible thumbnails and frames before retrying.
- The direct route reports upload wait, placement and cut wait for the whole sheet. The pointer route reports per-frame photo-ready, alignment and crop times and the final cut wait. It retries the selected crop once when the frame already matches the bleed. An error identifies the affected filename and frame and includes its observed edge deltas. Keep an earlier passing draft until its replacement passes inspection.
- Keep mutations serial within each sheet. Overlap independent uploads and renders only across distinct project IDs. Capture independent proof screenshots together. Record total wall time separately from the helper's timings to see whether tab opening, upload, placement or render dominates.
- After placement, call `dmSticker.measureCuts()` from the editor to capture the displayed magenta SVG outlines in millimeters relative to trim. Override trim width, height or bleed only when the live product geometry is known. Compare path count, minimum cut-to-cut gap and minimum cut-to-trim clearance. A geometric match cannot certify missing lettering, pale scenery or unwanted rim pixels. Compare every motif and rim with its exact upload in **Vorschau**.
- For a regression trial, keep the input set, size and angles, actual upload PNGs, planner layout, editor timings, measured cuts and final screenshot. Include one motif, two enlarged motifs, three at a fixed size, densely packed four or five, an infeasible layout, and hard silhouettes with lettering or light rims. Judge completeness, edge cleanliness and one in-trim cut per motif separately from geometric measurements. A reviewer should record the reason for each failed motif.

## Accessibility placement

Use this route only when the user explicitly requests manual placement after the browser execution gate identifies a blocker. It needs only the browser tool's accessibility tree, screenshots, and real clicks, keys and drags. Use a single motif in a fresh draft. Confirm local uploads, screenshots, keyboard input and coordinate dragging are supported before uploading. If dragging cannot move and fit an empty frame, stop and provide a local proof or label the editor draft incomplete.

1. Read the interactive accessibility tree and find controls by role and meaning. Names may have changed. On 1 January 2027 they were **Fotofläche hinzufügen und Fotos finden**, an option per photo that starts with its filename, **Vergrößern, Ausschnitt wählen**, **Zoomstufe einstellen** and **Übernehmen und Modus verlassen**. Use a screenshot for the **Fotofläche** toolbar button and the corner handles, which the tree did not list.
2. Click **Fotofläche** and keep the new frame empty. Drag its bottom-right corner, then its top-left corner, to the bleed edge just outside the white sheet. Take a screenshot after each drag and correct from the new position. Size the frame before adding the photo, because a drag on a filled frame overshot.
3. Upload the exact proof layer through the page's file input. Keep the empty frame available for inserting the photo.
4. Click the photo's option while the frame is selected. dm removes the background and zooms to the motif.
5. Open **Vergrößern, Ausschnitt wählen**, focus **Zoomstufe einstellen**, press **Home**, then choose **Übernehmen und Modus verlassen**. The motif returns to its packed position.
6. Inspect actual **Vorschau** against the exact upload and packed plan. Check lettering, fine details, rim, cut geometry, size and position. Report the single-motif result and mark the requested batch incomplete. If a capability is missing or dm damages the artwork, report the exact failure and use a supported writable session for recovery.

## Manual placement and recovery

1. Open the **Freiform Sticker Express-Abholung** landscape editor and use its geometry from [setup](setup.md#pack-and-render).
2. Open **Fotos**, then **Fotos hinzufügen** or the add-photos toolbar button. Upload the transparent sheet PNG and wait for its thumbnail. If using a browser driver, scope the upload to the active file input. The populated toolbar and empty-panel placeholders can each expose one. On the populated panel, use `.panel-toolbar-button.ed-cw-file-select input[type=file]` if this selector still matches the active uploader. Dismiss the first-upload **Ok** tip if it overlays controls.
3. Start with a blank project. Click **Fotofläche** (tooltip **Leere Fotofläche hinzufügen**), then click the exact uploaded thumbnail while the empty frame is selected. Thumbnail clicks replace the selected frame’s image. Click the grey workspace first when you need to deselect an unrelated frame.
4. Resize with corner handles. Grow from the bottom right first, align the top-left corner to the bleed boundary, then bring the bottom-right corner to the opposite bleed edge. The editor snaps the frame and can ignore very short drags. Moving the whole frame can re-snap and resize it. The white trim is inside the bleed. Use the actual frame and bleed positions on screen because browser size, header and panel changes move both. The header can collapse partway through sizing, so remeasure the bleed before each corner drag.
5. On the selected frame, open **Vergrößern, Ausschnitt wählen**. Set **Zoomstufe einstellen** to its minimum (focus the slider and press **Home**), then choose **Übernehmen und Modus verlassen**. Inserting, replacing or resizing a photo can leave its zoom above minimum. The **Fotooptionen** sidebar can open during the crop step. Leave **Masken**, **Rahmen**, **Filter** and other decorations alone. A small difference between image and frame bounds can remain from snapping and export rounding. Check the artwork as well as the geometry.
6. Wait for the magenta contours. Check that the entire motif is visible, the intended contour count matches, paths are separate, and each contour stays inside the white trimmed area. Transparent islands may produce multiple paths and closely spaced artwork may receive a merged contour. Repack with more spacing if the vendor merges neighboring designs. If the requested stage extends beyond placement, continue with [ordering and pickup](ordering.md).

If dm drops motifs from a multi-motif PNG, split the rendered sheet into per-motif PNGs with the same full bleed canvas and each motif at its packed coordinates. Insert and align each PNG in a separate photo frame. Remove any empty placeholder frame. Check the actual print preview for clipped lettering or missing details, even when the contour count matches.

## Individual frame helper

Paste [editor.js](../scripts/editor.js) into the editor page with the active browser’s JavaScript evaluation tool after upload, then call `dmSticker.place("sheet-01.png")` and `await dmSticker.fitBleed()`. The helper uses current SVG geometry and pointer events on the editor’s handles. Generic element drags can miss these handles. After a reload, paste the helper again. If it reports a missing element or the frame misses the bleed, follow the visible controls in steps 3–4. Keep the panel and viewport stable during the resize.

After resetting the crop in step 5, `dmSticker.inspect()` reports the bleed, selected frame, visible photo geometry and number of magenta SVG subpaths. Complete the visual check in step 6 as well. Uploads can persist within the same browser session, so use unique filenames and a fresh project for each design. Use **Fotos → Entfernen** only if asked to remove an upload.

## Check the artwork dm shows

When a sheet was placed by hand, or the user shows you dm's images, run the comparison for every pair and inspect the results visually:

```sh
python SKILL_DIR/scripts/compare_artwork.py UPLOAD.png DM_IMAGE.png
```

Report each sticker's status and name the affected details. Compare at the same orientation and inspect against both a light and a contrasting background. Check pale interior details, tight borders, intentional holes, translucent accents and the space outside the silhouette. `changedPixels` counts material alpha or color changes, including damage confined to a few pixels. Use the CLI’s `newVisiblePixels` and `filledInteriorPixels` to distinguish an added mark outside the silhouette from a filled transparent hole. `lostTranslucentPixels` flags fading and erased translucent detail. Zoom into `changedBounds` in both images to locate and name the defect. The bounds are pixel coordinates in left, top, right, bottom order. A `damaged` result blocks printing even when the legacy artwork and border percentages round to zero or you cannot name the defect yet. An `intact` result still needs visual review.

If image dimensions differ, the CLI can verify an exact crop of transparent padding and reports `transparentPaddingOnly`. Check placement and cut geometry separately. For any other size mismatch, reconcile the crop and orientation before judging the artwork. Hold printing if you cannot compare reliably.

For damaged artwork, keep the source and restore the same upload with `dmSticker.placeSheet` in a fresh project after checking that the upload passed preflight. Compare the recovered artwork and contour in **Vorschau**. If you have only exported images, report the diagnosis and recovery steps and leave the print verdict pending a verified live proof.

dm replaces every placed photo with its own cutout, which can delete lettering, fine details or the white border. `dmSticker.placeSheet(filenames)` compares each cutout with its upload, restores the uploaded photo when they differ, and waits for the new cut contours. Report each `artworkChecks` status to the user.

| Status | Meaning | Next step |
| --- | --- | --- |
| `intact` | No material pixel changes detected. | Inspect **Vorschau**. |
| `restored` | dm damaged the motif and the upload was put back. `lostArtworkPercent`, `lostBorderPercent`, `addedPixels` and `changedPixels` describe the damage. | Say what was repaired, then inspect **Vorschau**. |
| `original` | The upload was kept because you passed `{ artwork: "original" }`. | Inspect **Vorschau**. |
| `solid-background` | The upload fills its whole rectangle, so dm's cutout was kept in case the rectangle is a leftover background. | Do not order. Tell the user the background has to be removed in a working copy, then clean it and place it again. Only if the user confirms that the sticker is meant to be that rectangle, place it again with `{ artwork: "original" }`. |
| `damaged` | dm changed the motif and nothing was restored, because you passed `{ artwork: "cutout" }`. | Place it again in a fresh project with the default. |
| `not-checked` | The images could not be compared. The pointer and accessibility routes never compare them. | Compare every letter and detail with the upload in **Vorschau**. |

- Do not add the sheet to the basket while `artworkVerified` is `false`, unless you compared every affected motif in **Vorschau** yourself.
- If the helper throws because dm no longer offers the original or kept its cutout, do not use that draft. Continue with the recovery steps below.
- A restored motif keeps every leftover pixel, so use only layers that passed the artwork check. Its contour runs about 2 mm outside the white border. Detached lettering far from its motif can get its own contour.

## Recover artwork changed by dm

1. Compare the original, exact uploaded PNG, and dm print preview at the same orientation. Report the affected filenames, missing details, and any extra cut loops or dark traces. Recover any crop mismatch first. A correct frame and one pink loop can still enclose incomplete artwork.
2. Proof the failing motif alone in a fresh Express project at desktop width. Start with the same upload, then try rotated and padded variants. This isolates the artwork from neighboring frames. In a live run, dm issued a `removeBackground` service request and discarded artwork even from isolated uploads with transparency. The public editor bundle inspected in that run did not reveal the service's rules or a switch to disable it.
3. When a rotated variant preserves the interior but leaves a dark trace, try the [solid-white rim proof](artwork.md#solid-white-rim-proof) at the successful angle. A proof from the live run kept the buildings behind a chain-link fence at 180° and preserved a jacket caption at 255° counterclockwise. The solids kept a white rim. A subtle warm tint, stronger tinted rim and opaque white JPEG failed on the affected designs. Treat the observed angles as examples. Test each motif in its own preview.
4. Save the passing angle and exact proof file. Repack with that orientation baked into the working copy and constrain rotation when needed. Rerender. Verify the actual final PNG, then the combined dm **Vorschau** against the original. Padding, scaling and the full-bleed canvas can change dm's result. Check all letters and interior details, the absence of dark traces, and one separate contour per motif inside trim. Save one screenshot per sheet and keep the verified project distinct from rejected drafts.

Use a visible desktop-width editor in the shared browser. Select **Fotos** from a fresh snapshot and confirm the upload input exists before attempting a file upload. Check project IDs and frame counts before retrying. Reuse an existing clean proof while testing a new version. If the browser displays an older draft, identify the corrected project by URL, open it in a visible tab, and confirm the actual **Vorschau** before telling the user it is on screen.
