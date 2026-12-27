# dm-sticker-layout

Claude Code skill: a folder of sticker PNGs → a finished dm Foto "Freiform Sticker" page (foto.dm.de).

`nest.py` packs the stickers onto one 126 × 170 mm sheet, `compose.py` renders them into one transparent page image with bleed, and the dm editor turns it into one cut line per sticker. `SKILL.md` is the agent-facing recipe.

## Goal

Stop clicking the dm UI. Today the editor step is scripted browser automation (`editor.js`). Target: create the dm project, upload the page image and get the cart-ready project straight from dm's web API (`wci.photoprintit.com/wci/api`, product 5247, `portrait`), with the browser only for the final *In den Warenkorb*.

## Status

- [x] nest → compose → editor via scripted browser (verified: 7 stickers, 7 cut lines, no crop)
- [ ] `editor.js` helpers run end to end
- [ ] API route: session, photo upload, project save without the editor UI

## Install as a skill

`ln -s "$PWD" ~/.claude/skills/dm-sticker-layout`, then `python3 -m venv .venv && .venv/bin/pip install numpy scipy pillow`.
