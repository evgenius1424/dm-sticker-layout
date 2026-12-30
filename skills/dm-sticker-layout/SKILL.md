---
name: dm-sticker-layout
description: Pack PNGs into dm Foto Express Freiform sticker sheets, prepare kiosk self-printing orders, and retrieve the QR code and Abholcode.
license: MIT
---

# dm Foto Express Freiform sticker sheets

Use **Freiform Sticker Express-Abholung** for every dm order made with this skill. “dm print,” “pickup,” and “order” all mean self-printing at the dm photo station using the QR code. If Express Freiform is unavailable at the requested branch, stop and report it. Regular lab pickup with a delivery date cannot provide an Express QR code.

1. **Pass the artwork check before uploading.** Follow [artwork cleanup](references/artwork.md) for every source and run exact-file preflight on every upload PNG. Inspect faint disconnected pixels, transparent RGB and visible edges. Flag affected filenames and defects to the user as soon as they are found, explain the proposed fixes, then clean working copies and recheck the rendered files. Confirm the artwork also passes in dm’s print preview before adding the batch to the basket. Stop the order if a visible artifact remains or any sheet is unverified.
2. **Select the product and pack.** Use a 50 mm short side for the cleaned visible artwork unless the user specifies otherwise. Follow [packing and rendering](references/setup.md#pack-and-render) for the chosen sheet geometry. Preserve proportions and inspect every preview and the unplaced list. For enlargement, compare candidate sizes against the last clean proof and check the closest cut-line and trim clearances. If the requested size and sheet count cannot accommodate every design, ask which constraint to change.
3. **Place and verify.** When the user asks for N dm sheets, prepare and verify those Express projects in the shared browser. Use the [batch placement workflow](references/editor.md) for all motifs on each sheet. For each sheet verify complete artwork, clean edges and separate magenta contours inside trim. If dm drops lettering, scenery or fine details, or adds fringe or extra contours, follow [cutout recovery](references/editor.md#recover-artwork-changed-by-dm) before ordering. Repack at the requested size if spacing resolves merged contours. Do not order a partial batch unless authorized.
4. **Order and retrieve the code.** Continue to the requested stage using [ordering and pickup](references/ordering.md). Verify the user’s store and that checkout identifies the product as Express self-printing before submitting. After submission, obtain the actual QR image and Abholcode from the confirmation screen. A binding purchase requires explicit authorization for the verified basket and total. If the user already authorized that purchase, proceed without asking again.
5. **Report.** Give size, sheet count, unplaced filenames, output links and the last verified dm screen. For a confirmed order, provide the actual QR code or pickup code and the store and availability shown by dm. Identify any blocked step or placement issue.
