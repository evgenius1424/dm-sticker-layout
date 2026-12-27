---
name: dm-sticker-layout
description: Turn a folder of sticker PNGs into dm Foto Freiform Sticker sheets. Use for requests to create sticker sheets, see what fits at a given size, spread designs across a set number of sheets, export transparent print PNGs, or upload and align them in dm Foto.
license: MIT
compatibility: Requires local file and command access and Python 3.9 or later. First-time dependency setup needs internet access. Upload and alignment require Playwright Chromium and access to foto.dm.de.
---

# dm Foto sticker sheets

1. **Set the layout.** Use the supplied PNG files or folder. Unless requested otherwise, use a **40 mm short side per design** and 126 × 170 mm portrait sheets. The short side is the smaller dimension of the visible artwork before rotation. Preserve proportions. With a sheet count, pack as many designs as possible at that size and report any left over. Without a count, add sheets as needed. Use `--maximize-size` when the user asks to resize the batch to fit a fixed number of sheets.
2. **Pack and export.** Follow [setup and commands](references/setup.md) to prepare the Python environment and run the bundled packer and renderer. Use an output folder outside the installed skill. Check each preview for complete artwork and distinct estimated cut lines inside the trim. Hand over the transparent print PNGs. Flag unwanted contours from solid backgrounds or detached pixels, and get the user’s direction before editing their artwork.
3. **Upload and align when requested.** Follow [browser setup](references/setup.md#upload-and-align-in-dm-foto) and run the bundled adapter. It creates a separate project per sheet and handles upload, frame placement and crop reset. Open the projects for review when requested. Check the screenshots for complete artwork and separate magenta contours inside the trim. If dm merges contours, increase spacing and repack at the requested size. For editor errors or placement problems, see [editor checks](references/editor.md). Leave the cart and checkout to the user.
4. **Report the outcome.** Give the sticker size, sheet count, filenames left over, and links to the outputs. For dm projects, include the project or review report links and flag any placement that still needs attention.
