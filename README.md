# dm-sticker-layout

Turn a folder of sticker PNGs into one finished [dm Foto](https://foto.dm.de) "Freiform Sticker" page (product 5247).

dm cuts a line around every opaque island of the image you upload. So the job is: pack the stickers onto one sheet so the cut lines never touch, render that as a single transparent page image, and hand it to dm's editor as one photo.

| Step | Tool | Result |
|---|---|---|
| Pack | `nest.py` | `layout.json` + `preview.png`: the largest size at which every sticker fits one 126 × 170 mm sheet (rotations 0/90/180/270) |
| Render | `compose.py` | `page.png`: one transparent 132 × 176 mm image (sheet + 3 mm bleed), 300 dpi |
| Place | `editor.js` | scripted dm editor: one frame stretched over the bleed page, uncropped |

## Use

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python nest.py ~/Stickers --out out
.venv/bin/python compose.py out/layout.json out/page.png
```

Then upload `page.png` in the dm editor (Hochformat) and stretch it over the page. Steps and the browser helpers: [SKILL.md](SKILL.md) (written for an AI agent driving a browser, readable as a manual checklist) and [docs/editor-notes.md](docs/editor-notes.md).

Rules the pipeline keeps: every sticker shows its complete original artwork (no crop, mask or filter), and no two cut lines touch (`--border`/`--gap`/`--smooth` default to 4 mm).

## Goal

Stop clicking the dm UI: create the project, upload the page image and get a cart-ready project straight from dm's web API, leaving only *In den Warenkorb* to the user.

- [x] pack → render → editor via scripted browser (verified: 7 stickers, 7 cut lines, no crop)
- [ ] `editor.js` helpers run end to end
- [ ] API route without the editor UI

## Agent use

`SKILL.md` follows the skill-folder convention: symlink or copy this folder into your agent's skills directory (for Claude Code, `~/.claude/skills/dm-sticker-layout`).

## License

MIT. Not affiliated with dm-drogerie markt or CEWE.
