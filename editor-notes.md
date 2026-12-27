# dm editor: why the recipe looks like this

- dm builds each cut path from the image alpha, so one composite page image yields the same cut lines as placing stickers one by one (verified: 7 stickers, 7 lines) at ~12 tool calls instead of ~4 per sticker.
- The frame snaps to the bleed edge; the composite carries the bleed, so image and frame map 1:1.
- A move re-snaps and resizes the frame, which crops the image; corner drags keep frame, image and crop in step (anchored at the opposite corner). Edge drags under ~12 px are ignored.
- Replacing a frame's photo, or resizing it, can leave Zoomstufe above 1, which crops the edges.
- *Rahmen* and *Masken* in *Fotooptionen* apply decoration on a stray click.
- Clicking a thumbnail while a frame is selected replaces that frame's photo; click grey area first to deselect.
- Handles are `rect.hit-area` SVG nodes that react to synthetic pointer events only (`editor.js`); `preview_act drag` cannot reach them.
- `preview_snapshot` returns ~20 KB of console/network/tree text; `preview_evaluate` returns only what you ask for.
- Uploads persist in the dm session; clear test uploads with *Fotos → Entfernen* when asked.
