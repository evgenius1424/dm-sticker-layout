---
name: dm-sticker-layout
description: Pack PNGs into dm Foto Freiform sticker sheets, place and order them for standard pickup or Express self-printing, and retrieve the pickup code.
license: MIT
---

# dm Foto Freiform Sticker sheets

1. **Inspect the artwork.** Run the transparency analysis in [artwork cleanup](references/artwork.md) for each PNG or WebP before packing. Report potential faint disconnected pixels, transparent-pixel RGB and edge contamination, and recommend cleanup when warranted. Clean working copies when the user requests it. For unwanted gray fringe on an intentional white sticker rim, use the white-rim cleanup on that artwork. Compare the result against the source, preserving the illustration and the white rim.
2. **Select the product and pack.** Use a 50 mm short side for the cleaned visible artwork unless the user specifies otherwise. Choose standard Freiform for ordinary store pickup, or Express Freiform for kiosk self-printing and pickup codes. Follow [packing and rendering](references/setup.md#pack-and-render) for the chosen sheet geometry. Preserve proportions and inspect every preview and the unplaced list. If the requested size and sheet count cannot accommodate every design, ask which constraint to change.
3. **Place and verify.** When upload is requested, follow the [editor checklist](references/editor.md) in the shared browser for orders; use the placement adapter for supported standard-product alignment. For each sheet verify complete artwork, clean edges and separate magenta contours inside trim. Flag an unwanted double outline before ordering. Repack at the requested size if spacing resolves merged contours. Do not order a partial batch unless authorized.
4. **Order and retrieve the code.** Continue to the requested stage using [ordering and pickup](references/ordering.md). For Express, include the store selection, confirmation and pickup code when requested. A binding purchase requires explicit authorization for the verified basket and total. If the user already authorized that purchase, proceed without asking again.
5. **Report.** Give size, sheet count, unplaced filenames, output links and the last verified dm screen. For an Express order, provide the actual QR code or pickup code and the store and availability shown by dm. Identify any blocked step or placement issue.
