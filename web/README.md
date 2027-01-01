# Sticker Layout web studio

A static, Vercel-ready companion to the dm-sticker-layout agent skill, by Evgenii Glinskii.

## Run locally

Requires Node.js 22.20+ (24 recommended).
```sh
npm ci
npm run dev
npm run build
npm run preview
```
The production build prerenders the complete initial page into HTML for crawlers and fast first paint, then hydrates the interactive studio. No backend or account is required.

## Deploy to Vercel

Import the GitHub repository in Vercel and select the repository root. Framework preset: Vite, install: npm ci, build: npm run build, output: dist. The checked-in vercel.json supplies these settings. Choose Node.js 24 for the project. The build derives canonical/OG URL and sitemap from VERCEL_PROJECT_PRODUCTION_URL (or an explicitly configured SITE_URL); do not point SITE_URL at a temporary preview.

## Architecture

- React, Vite, Lucide, and shadcn-compatible component composition with Radix Slot and CSS tokens.
- The browser worker imports the **original** clean_stickers.py, nest.py and compose.py at build time as raw files. They are the only implementation of cleanup, packing, and composition. The pipeline.py adapter calls those modules; it also runs natively for tests.
- The build fetches pinned Pyodide 0.27.7, NumPy, SciPy and Pillow assets from jsDelivr and checks wheel hashes using the release lockfile. The browser loads these assets from the same origin on first use; subsequent operations reuse the worker and versioned cache. Artwork is never sent to the CDN or a backend. The sRGB ICC metadata is a static portable profile generated with native Pillow because the WebAssembly Pillow build lacks LittleCMS. Existing embedded profiles are preserved as before. The first generation can take notably longer than subsequent runs; layout search and rendering cost vary with inputs.
- The archive provides cleaned artwork, cleanup diagnostics, preview and composite per sheet, manifest/layout, and individually positioned 300 DPI full-bleed PNG layers. Layout paths are relative to the extracted archive root (run command-line composition from that root). Unplaced items are reported.
- The official dm Foto editor is cross-origin. The web app cannot operate its checkout directly. It provides the exact existing editor.js and filename-specific placement command, for a compatible assistant or developer to evaluate in the actual editor after uploading. Users verify the real contours and complete checkout at dm.
- The default demo is original generated artwork; its precomputed sheet was produced by the real engine.

## Test

```sh
python -m pip install -r skills/dm-sticker-layout/scripts/requirements.txt
npm test
npm run build
```
Native integration tests verify actual Express dimensions, DPI, RGBA, ICC, individual layers, archive paths and input rejection. The production build was exercised in headless Chromium at desktop and mobile widths, including loading Pyodide and downloading the resulting ZIP. Verify actual dm preview before purchasing.
