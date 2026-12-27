# dm Sticker Layout

Turn a folder of PNGs into **dm Foto sticker sheets**. Choose a sticker size or sheet count, and ask the skill to upload and align the result when you’re ready.

## Install

Requires Node.js 22.20+ for the installer. Run this once and select your assistant when prompted.

```sh
npx skills add https://github.com/evgenius1424/dm-sticker-layout --skill dm-sticker-layout -g --audit
```

If the installer offers `find-skills`, choose **No**. It is an optional add-on from the installer.

Then ask your assistant:

> Make sticker sheets from the PNGs in ~/Downloads/Stickers and show me what fits.

Ask for Express self-printing to prepare an order for a dm photo terminal and retrieve its pickup code. The skill also supports standard Freiform pickup.

[Skill](skills/dm-sticker-layout/SKILL.md) · [MIT license](skills/dm-sticker-layout/LICENSE)
