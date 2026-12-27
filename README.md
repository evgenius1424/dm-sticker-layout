# dm Sticker Layout

**From a folder of sticker designs to sheets ready for dm Foto.** Choose how large you want your stickers and how many sheets to use. The tool packs the artwork, shows what fits, and can place the finished sheets in the **Freiform Sticker** editor for you.

- **Keep your stickers at the size you picked.** The default is 4 cm on each design’s shorter side. Every design keeps its proportions.
- **See what fits before uploading.** Preview the estimated cut lines and see which designs are left over when you set a sheet limit.
- **Skip the manual alignment.** The optional browser command uploads each sheet, fits it to the page, and resets the crop zoom. You review dm’s cut lines before ordering.

## 1. Install

You’ll need [Python 3.9 or later](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). Open a terminal and download the project.

```sh
git clone https://github.com/evgenius1424/dm-sticker-layout.git
cd dm-sticker-layout
```

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On Windows, start each remaining command with `.\.venv\Scripts\python.exe` in place of `python`. On macOS or Linux, reactivate the environment if you open a new terminal.

## 2. Make your first sheet

Create a folder named `stickers` inside the project and put your transparent PNGs directly in it. These commands fit as many designs as they can onto one portrait sheet at 4 cm.

```sh
python nest.py stickers --pages 1 --out out-one
python compose.py out-one/layout.json
```

Open **`out-one/preview.png`** to check the layout. **`out-one/page.png`** is the transparent image to upload to dm. The first command lists any designs that didn’t fit.

<a name="align-in-dm-foto-from-the-terminal"></a>

## 3. Align in dm Foto from the terminal

Install the browser adapter once, then run it on your composed sheet.

```sh
python -m pip install "playwright>=1.48"
python -m playwright install chromium
python align_dm.py out-one/layout.json --show
```

The browser opens with the aligned dm project. Check that the artwork is complete and the magenta cut lines are separate and inside the sheet. Add the sheet to your cart when you’re happy with it. The tool saves `out-one/page-dm.png` and records the project link in `out-one/dm-review.json`. To place the image yourself, follow the [dm editor checklist](docs/editor-notes.md).

## Make more sheets or change the size

Use a fresh output folder for each run. To request two sheets at the same 4 cm size, run the following.

```sh
python nest.py stickers --pages 2 --out out-two
python compose.py out-two/manifest.json
python align_dm.py out-two/manifest.json --show
```

The print images are `out-two/sheet-01/sheet-01.png` and `out-two/sheet-02/sheet-02.png`. The manifest tells both commands which sheets to process. If the run produces only one nonempty sheet, use `out-two/layout.json` for both commands instead.

| If you want to… | Use with `nest.py` |
| --- | --- |
| Make each sticker 5 cm on its shorter side | `--short 50` |
| Add as many sheets as needed at the chosen size | Omit `--pages` |
| Resize the whole batch to fit within two sheets | `--maximize-size --pages 2` |
| Keep every design upright | `--angles 0` |
| Make landscape sheets | `--sheet 170x126` |

## Use with an assistant

Point an assistant with local file and terminal access to [SKILL.md](SKILL.md), or install the entire folder as a skill. Ask for what you want in plain language, such as **“Fit the PNGs in Downloads/Stickers across two dm sheets at 4 cm and align them for me.”**

## Reference

- Portrait export is 126 × 170 mm at trim, with 3 mm bleed on every edge and 300 dpi.
- You can pass individual PNGs to `nest.py` and repeat a filename to include copies. Run `python nest.py --help` for spacing and search options.
- Omit `--show` for background alignment. The browser uses its own profile in `.dm-browser/`.
- See the [editor checklist](docs/editor-notes.md) for placement troubleshooting and the [research notes](docs/automation-research.md) for related tools and vendor documentation.
- Run the automated tests with `python -m unittest discover -s tests -v`.

MIT licensed. Independent of dm-drogerie markt and CEWE.
