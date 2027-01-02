# dm Foto editor checklist

## Place a sheet with one command

Use this whenever you can run commands on the user's computer. Clean and pack first, then run it once per sheet:

```sh
node SKILL_DIR/scripts/browser.mjs place SHEETS/sheet-01-layers vorschau-01.png
```

It opens a separate dm window, declines optional cookies, starts a new Express draft, uploads the layers, places them, puts back the artwork dm's background removal damaged, opens **Vorschau** and saves a picture of it. It adds nothing to the basket and needs no sign-in.

1. Tell the user that a separate dm window will open. It has its own empty profile, so it does not see their tabs or logins. It needs Node.js 22 or newer and Chrome, Edge, Brave or Chromium.
2. Run the command. **Do not write your own browser code and do not click through dm's pages instead.** The command already contains every step.
3. The first time, dm asks for a store and the command stops with that message. Ask the user to choose their store in the dm window and click **Übernehmen**, then run the same command again. dm remembers the store for the next sheets. Never skip this step by opening the editor address yourself: in a test the basket then broke.
4. Read `problems`, then compare the saved picture with the sheet preview from the composer: every sticker complete, every letter readable, one separate magenta line around each, all inside the white sheet. `restored` in `artworkChecks` means that dm damaged a sticker and it is already repaired. See the [status table](#check-the-artwork-dm-shows).
5. Tell the user that the sheet is ready in the open window, or name what is wrong. End your answer with the steps in `tellUser`, even after a test. [Finish in the separate dm window](ordering.md#finish-in-the-separate-dm-window) has the details.

If the command fails:

- **The browser did not start, or the window is not reachable**: a sandbox can block it. In a test, Codex's `workspace-write` sandbox did. Ask for approval to run this `node` command outside the sandbox. If you cannot ask, tell the user to start Codex with `codex --sandbox workspace-write --ask-for-approval on-request`. Do not turn the sandbox off for everything.
- **The sheet is not packed**: clean and pack the stickers first.
- **Anything else**: take one look with `node SKILL_DIR/scripts/browser.mjs tabs` and `screenshot TAB state.png`. Let the user handle a bot check or sign-in, then run `place` again. If it fails twice, tell the user what the picture shows and offer the choices in [browser access](#browser-access).

`run` and `upload` are for the recovery steps below. Run `close` only when no draft or checkout is left in the window.

## Batch placement

Use this with your own browser tool when you cannot run commands on the user's computer. [Browser access](#browser-access) explains what the tool must be able to do.

1. Open a fresh Express project per distinct sheet from the [Express configurator](https://foto.dm.de/onsite/freiform-sticker-konfigurator.html) → **Weiter**. Use a desktop-width viewport. Verify any store prompt against the requested branch. For multiple sheets, keep one tab per project and overlap uploads and placement when the tabs show distinct project IDs. Verify previews individually and add to the shared basket serially.
2. Pass the [browser access check](#browser-access) in that project before uploading.
3. Open **Fotos**, then upload the sheet’s entire `*-layers` folder in one file-input action. Pass the individual PNG paths to `.panel-toolbar-button.ed-cw-file-select input[type=file]` when several inputs are present. Dismiss an upload tip if it blocks the editor.
4. Run `dmSticker.placeSheet(["exact-first.png", "exact-second.png"], { method: "state" })` using the uploaded basenames. It waits for the uploads, sets every frame to the full bleed through dm's editor state, puts every upload back after dm's background removal, restores the crop, and waits for the new cut contours. No dragging, zooming or rotating is needed because each layer already holds its motif at the packed position and angle.
   - If placement times out or throws, inspect the existing thumbnails and frames before retrying. Reuse an empty draft when safe. If a partial placement needs a fresh draft, run the preflight again.
   - Check `artworkVerified` and `artworkChecks`. Every motif should be `original` or `restored`. See [check the artwork dm shows](#check-the-artwork-dm-shows).
5. Check the returned frame and contour counts. Extra contours usually mean a stray pixel or detached lettering. In a draft test, dm did not cut inside a transparent hole. If `cutsUpdated` is `false`, dm did not redraw the cut lines in time, or they did not change. Reload the draft and check that they follow the uploaded artwork. Then inspect dm’s **Vorschau**. Each motif needs a complete, separate magenta contour inside trim and every letter must be readable. [Compare it with the uploaded layers at the same scale](#compare-vorschau-at-the-same-scale) and follow [cutout recovery](#recover-artwork-changed-by-dm) when they differ. Check cut spacing and trim clearance with `dmSticker.measureCuts()`. Continue to the [basket flow](ordering.md) only if the user asked for an order.

## Browser access

dm removes the background of every placed photo and often deletes words, thin lines or white borders. Only a script that can change dm's page puts the original back, so check this before uploading.

1. In each dm project, evaluate [editor.js](../scripts/editor.js) in the page's own JavaScript context and await `dmSticker.preflight()`. It may open panels but adds nothing to the draft. Continue with the upload when `method` is `state` and `canRestoreArtwork` is `true`.
2. Otherwise stop before uploading and tell the user in plain words: "dm removes the background of every sticker by itself, and it often deletes words, thin lines or white borders. I can only put your original back if I'm allowed to run scripts on the dm page."
3. Let the user choose:
   - **Allow scripts**, or switch to an assistant that can, then run the preflight again. Offer this only when the script could not run or could not change the page. If it ran and reported missing pieces, dm changed its editor and the helper needs an update.
   - **Keep the local sheets** and finish later.
   - **Continue anyway**, accepting that dm will likely damage the stickers. Follow [continue without repair](#continue-without-repair).

### Allow scripts on dm's page

Use this when [the one command](#place-a-sheet-with-one-command) is not possible.

- **ChatGPT desktop app**: **Settings → Browser → Developer mode → Enable full CDP access**, then approve `foto.dm.de` when asked. This gives deep access to the browser, so remind the user to turn it off afterwards. An administrator may have disabled it. ChatGPT cannot upload files in its built-in browser, so name the exact layer files for the user to add. See the [browser documentation](https://learn.chatgpt.com/docs/browser.md?surface=app).
- **Claude**: connect [Claude in Chrome](https://code.claude.com/docs/en/chrome) (`claude --chrome` in Claude Code, `/chrome` to check the connection) and approve `foto.dm.de` when asked.
- **Claude Code, Codex and other assistants that accept MCP servers**: [Playwright MCP](https://github.com/microsoft/playwright-mcp) (`claude mcp add playwright npx @playwright/mcp@latest` or `codex mcp add playwright npx "@playwright/mcp@latest"`) and [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp) can both run scripts on a page and upload files, without a browser extension. Ask before installing one, because it lets the assistant control a browser. The user may have to restart the assistant. Playwright MCP only uploads files from the folder the assistant was started in.
- **None of these**: [T3 Code](https://t3.codes/download) is a free app that runs Claude or Codex and has a browser preview that allows scripts.
- Any other browser tool works if it passes the preflight.

### Continue without repair

Use this only after the user accepted the risk.

1. If the preflight returned `state` or `pointer` as `method`, call `dmSticker.placeSheet(filenames, { artwork: "cutout" })`. It uses the direct route and falls back to dragging the frames. If the preflight returned `accessibility`, the script cannot run, or dragging fails, use [accessibility placement](#accessibility-placement) in a blank project.
2. Compare every motif with its upload in **Vorschau**, letter by letter, and list everything dm removed or added.
3. Add the sheet to the basket only when the user asked for an order and accepts the listed damage.

## Run and measure a batch

- Start with a desktop-width viewport and one or two active editor tabs. Keep the sheet number, draft URL, upload filenames and proof status together. Close rejected scratch proofs before opening a new batch. A tab-capacity error means reuse or close an idle tab before another open.
- After **Weiter**, wait for the intended project URL and editor controls before opening **Fotos**. Verify that the toolbar uploader resolves to one input and upload the whole sheet in one action. If upload or placement times out, reconcile visible thumbnails and frames before retrying.
- The direct route reports upload wait, placement and cut wait for the whole sheet. The pointer route reports per-frame photo-ready, alignment and crop times and the final cut wait. It retries the selected crop once when the frame already matches the bleed. An error identifies the affected filename and frame and includes its observed edge deltas. Keep an earlier passing draft until its replacement passes inspection.
- Keep mutations serial within each sheet. Overlap independent uploads and renders only across distinct project IDs. Capture independent proof screenshots together. Record total wall time separately from the helper's timings to see whether tab opening, upload, placement or render dominates.
- After placement, call `dmSticker.measureCuts()` from the editor to capture the displayed magenta SVG outlines in millimeters relative to trim. Override trim width, height or bleed only when the live product geometry is known. Compare path count, minimum cut-to-cut gap and minimum cut-to-trim clearance. A geometric match cannot certify missing lettering, pale scenery or unwanted rim pixels. Compare every motif and rim with its exact upload in **Vorschau**.
- For a regression trial, keep the input set, size and angles, actual upload PNGs, planner layout, editor timings, measured cuts and final screenshot. Include one motif, two enlarged motifs, three at a fixed size, densely packed four or five, an infeasible layout, and hard silhouettes with lettering or light rims. Judge completeness, edge cleanliness and one in-trim cut per motif separately from geometric measurements. A reviewer should record the reason for each failed motif.

## Accessibility placement

Use this route when page scripts cannot run and the user chose to [continue without repair](#continue-without-repair). It needs only the browser tool's accessibility tree, screenshots, and real clicks, keys and drags. It is slow, so place and check one motif before continuing with the rest. If dragging cannot fit the empty frame to the bleed, stop, call the draft incomplete and hand over the local proofs.

1. Read the interactive accessibility tree and find controls by role and meaning. Names may have changed. On 1 January 2027 they were **Fotofläche hinzufügen und Fotos finden**, an option per photo that starts with its filename, **Vergrößern, Ausschnitt wählen**, **Zoomstufe einstellen** and **Übernehmen und Modus verlassen**. Use a screenshot for the **Fotofläche** toolbar button and the corner handles, which the tree did not list.
2. Upload the layers through the page's file input.
3. Click **Fotofläche** and keep the new frame empty. Drag its bottom-right corner, then its top-left corner, to the bleed edge just outside the white sheet. Take a screenshot after each drag and correct from the new position. Size the frame before adding the photo, because a drag on a filled frame overshot.
4. Click the photo's option while the frame is selected. dm removes the background and zooms to the motif.
5. Open **Vergrößern, Ausschnitt wählen**, focus **Zoomstufe einstellen**, press **Home**, then choose **Übernehmen und Modus verlassen**. The motif returns to its packed position.
6. Repeat for each layer, then compare **Vorschau** with the composite from the composer. If the controls for a step no longer exist, stop and tell the user instead of guessing.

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

Report each sticker's `status` and name what changed (lost words, fine lines, white borders, filled holes). Zoom into `changedBounds` (left, top, right, bottom in pixels) in both images, on a light and a dark background, to find small defects. `newVisiblePixels` counts added marks, `filledInteriorPixels` the part of them inside a transparent hole, and `lostTranslucentPixels` faded translucent details. `damaged` blocks printing even when the percentages round to zero. `intact` still needs a visual check.

`transparentPaddingOnly` means that dm only cropped empty space. Other images of different size, such as screenshots, cannot be compared this way: check every letter, line and border by eye.

When artwork is `damaged`, dm's background removal is the cause and the user's files are fine, so do not edit or re-export them. Place the same files again with `placeSheet` in a fresh project. With exported images alone, explain the damage and the fix, but do not call the sheet ready to print.

dm replaces every placed photo with its own cutout, which can delete lettering, fine details or the white border. `dmSticker.placeSheet(filenames)` compares each cutout with its upload to report the damage, restores every uploaded photo, and waits for the new cut contours. Report each `artworkChecks` status to the user.

| Status | Meaning | Next step |
| --- | --- | --- |
| `intact` | dm's cutout was kept because it matches the upload. Only with `{ artwork: "auto" }` or `{ artwork: "cutout" }`. | Inspect **Vorschau**. |
| `restored` | dm damaged the motif and the upload was put back. `lostArtworkPercent`, `lostBorderPercent`, `addedPixels` and `changedPixels` describe the damage. | Say what was repaired, then inspect **Vorschau**. |
| `original` | The upload was put back and no damage was found in dm's cutout. A `reason` means that the two could not be compared, so the solid-background check did not run. | Inspect **Vorschau**. With a `reason`, also confirm that the cleaner reported no solid background. |
| `solid-background` | The upload fills its whole rectangle, so dm's cutout was kept in case the rectangle is a leftover background. | Do not order. Tell the user the background has to be removed in a working copy, then clean it and place it again. Only if the user confirms that the sticker is meant to be that rectangle, place it again with `{ allowRectangles: ["that-file.png"] }`. |
| `damaged` | dm changed the motif and nothing was restored, because you passed `{ artwork: "cutout" }`. | Place it again in a fresh project with the default. |
| `not-checked` | The images could not be compared. The pointer and accessibility routes never compare them. | Compare every letter and detail with the upload in **Vorschau**. |

- Do not add the sheet to the basket while `artworkVerified` is `false`, unless you compared every affected motif in **Vorschau** yourself and the user accepted any damage you found.
- If the helper throws because it cannot keep the original, nothing was placed. Give the user the same [choice](#browser-access) as after a failed preflight, including to continue without repair.
- If it throws because dm kept its cutout, do not use that draft. Continue with the recovery steps below.
- Keep the default for files that passed the artwork check. `{ artwork: "auto" }` keeps dm's cutout where it matches the upload, which helps to test whether dm improved. `{ artwork: "cutout" }` always keeps it. Never use either to get rid of a leftover background.
- A restored motif keeps every leftover pixel, so use only layers that passed the artwork check. Its contour runs about 2 mm outside the white border. Detached lettering can get its own contour even when the local preview shows one. In a draft test this happened with letters about 9 mm from the motif.

## Compare Vorschau at the same scale

1. Once the contours settle, open **Vorschau** and save its image or a native-resolution screenshot. Crop it to the white sheet, without shadow or controls.
2. Composite the exact upload layers over white, crop the 2 mm bleed from each side and resample to the size of the captured sheet. Do not move, rotate or stretch single motifs to make them match.
3. Compare the two side by side. Check lettering, white rim, interior details, size and position of every motif. Name any part that cannot be judged, such as a white rim on the white sheet.
4. Check for one closed magenta contour per motif, separate from its neighbours and inside trim.

This confirms the artwork visually. Do not claim exact pixels or a verified print from it.

## Recover artwork changed by dm

1. Compare the original, exact uploaded PNG, and dm print preview at the same orientation. Report the affected filenames, missing details, and any extra cut loops or dark traces. Recover any crop mismatch first. A correct frame and one pink loop can still enclose incomplete artwork.
2. Proof the failing motif alone in a fresh Express project at desktop width. Start with the same upload, then try rotated and padded variants. This isolates the artwork from neighboring frames. In a live run, dm issued a `removeBackground` service request and discarded artwork even from isolated uploads with transparency. The public editor bundle inspected in that run did not reveal the service's rules or a switch to disable it.
3. When a rotated variant preserves the interior but leaves a dark trace, try the [solid-white rim proof](artwork.md#solid-white-rim-proof) at the successful angle. A proof from the live run kept the buildings behind a chain-link fence at 180° and preserved a jacket caption at 255° counterclockwise. The solids kept a white rim. A subtle warm tint, stronger tinted rim and opaque white JPEG failed on the affected designs. Treat the observed angles as examples. Test each motif in its own preview.
4. Save the passing angle and exact proof file. Repack with that orientation baked into the working copy and constrain rotation when needed. Rerender. Verify the actual final PNG, then the combined dm **Vorschau** against the original. Padding, scaling and the full-bleed canvas can change dm's result. Check all letters and interior details, the absence of dark traces, and one separate contour per motif inside trim. Save one screenshot per sheet and keep the verified project distinct from rejected drafts.

Use a visible desktop-width editor in the shared browser. Select **Fotos** from a fresh snapshot and confirm the upload input exists before attempting a file upload. Check project IDs and frame counts before retrying. Reuse an existing clean proof while testing a new version. If the browser displays an older draft, identify the corrected project by URL, open it in a visible tab, and confirm the actual **Vorschau** before telling the user it is on screen.
