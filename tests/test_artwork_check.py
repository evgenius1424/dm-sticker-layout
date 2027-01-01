import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SKILL = Path(__file__).resolve().parents[1] / "skills" / "dm-sticker-layout"
EDITOR = SKILL / "scripts" / "editor.js"
CLEANER = SKILL / "scripts" / "clean_stickers.py"
COMPARER = SKILL / "scripts" / "compare_artwork.py"
SAMPLES = SKILL / "evals" / "files"
CLEAR = [255, 255, 255, 0]
WHITE = [255, 255, 255, 255]
BROWN = [150, 60, 20, 255]
WORD = [170, 60, 150, 255]
GREY = [137, 138, 133, 255]


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class ArtworkCheckTest(unittest.TestCase):
    def test_identical_artwork_is_intact(self):
        result = compare(sticker(), sticker())
        self.assertFalse(result["damaged"])
        self.assertFalse(result["solidBackground"])
        self.assertEqual(result["lostArtworkPercent"], 0)

    def test_deleted_word_is_damage(self):
        result = compare(sticker(), sticker(word=WHITE))
        self.assertTrue(result["damaged"])
        self.assertEqual(result["lostArtworkPercent"], 20)
        self.assertEqual(result["lostBorderPercent"], 0)

    def test_removed_white_border_is_damage(self):
        result = compare(sticker(), sticker(border=CLEAR))
        self.assertTrue(result["damaged"])
        self.assertEqual(result["lostArtworkPercent"], 0)
        self.assertEqual(result["lostBorderPercent"], 100)

    def test_added_specks_are_damage(self):
        result = compare(sticker(), sticker(outside=GREY))
        self.assertTrue(result["damaged"])
        self.assertGreater(result["addedPixels"], 0)

    def test_solid_background_is_reported(self):
        self.assertTrue(compare(sticker(outside=GREY), sticker())["solidBackground"])

    def test_solid_rectangle_on_a_larger_canvas_is_not_restored(self):
        blue = framed(sample("badge-blue-export"))
        self.assertTrue(compare(blue, framed(sample("badge-dm")))["solidBackground"])
        self.assertFalse(compare(blue, blue)["solidBackground"])

    def test_different_sizes_cannot_be_compared(self):
        smaller = {"width": 1, "height": 1, "data": BROWN}
        self.assertIn("different sizes", compare(sticker(), smaller)["error"])

    def test_eval_samples_reproduce_dm_damage(self):
        planet = compare(sample("planet-upload"), sample("planet-dm"))
        fern = compare(sample("fern-upload"), sample("fern-dm"))
        for result in (planet, fern):
            self.assertFalse(result["solidBackground"])
            self.assertTrue(result["damaged"])
            self.assertGreater(result["lostArtworkPercent"], 10)
            self.assertGreater(result["lostBorderPercent"], 90)
        self.assertFalse(compare(sample("badge-upload"), sample("badge-dm"))["damaged"])
        self.assertTrue(compare(sample("badge-blue-export"), sample("badge-dm"))["solidBackground"])


class CompareScriptTest(unittest.TestCase):
    def test_script_agrees_with_the_editor_check(self):
        for upload, placed, status in (
            ("planet-upload", "planet-dm", "damaged"),
            ("fern-upload", "fern-dm", "damaged"),
            ("badge-upload", "badge-dm", "intact"),
            ("badge-blue-export", "badge-dm", "solid-background"),
            *((f"{name}-upload", f"{name}-dm", "damaged")
              for name in ("compass", "porthole", "bubble", "headlight", "anchor")),
        ):
            with self.subTest(upload):
                result = json.loads(run_comparison(upload, placed).stdout)
                self.assertEqual(result["status"], status)
                if shutil.which("node"):
                    expected = compare(sample(upload), sample(placed))
                    for field in ("lostArtworkPercent", "lostBorderPercent", "addedPixels", "changedPixels"):
                        self.assertAlmostEqual(result[field], expected[field], delta=0.1)

    def test_script_localizes_small_stroke_damage(self):
        result = json.loads(run_comparison("compass-upload", "compass-dm").stdout)
        self.assertEqual(result["status"], "damaged")
        self.assertEqual(result["changedPixels"], 32)
        left, top, right, bottom = result["changedBounds"]
        self.assertEqual((left, right), (120, 128))
        self.assertLess(bottom - top, 20)

    def test_script_distinguishes_added_pixels_from_translucent_loss(self):
        for name, present, absent in (
            ("anchor", "newVisiblePixels", "filledInteriorPixels"),
            ("porthole", "filledInteriorPixels", "lostTranslucentPixels"),
            ("bubble", "lostTranslucentPixels", "newVisiblePixels"),
        ):
            with self.subTest(name):
                result = json.loads(run_comparison(f"{name}-upload", f"{name}-dm").stdout)
                self.assertGreater(result[present], 0)
                self.assertEqual(result[absent], 0)

    def test_script_recognizes_exact_crop_of_transparent_padding(self):
        result = json.loads(run_comparison("seal-upload", "seal-dm").stdout)
        self.assertEqual(result["status"], "intact")
        self.assertTrue(result["transparentPaddingOnly"])
        self.assertEqual(result["changedPixels"], 0)

    def test_script_rejects_different_sizes(self):
        result = run_comparison("planet-upload", "leaf")
        self.assertEqual(result.returncode, 2)
        self.assertIn("different sizes", result.stderr)


class CleanerSampleTest(unittest.TestCase):
    def test_solid_background_fails_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = SAMPLES / "badge-blue-export.png"
            self.assertEqual(clean(source, root, "preflight", "--fail-on-findings"), 2)
            report = json.loads((root / "badge-blue-export-diagnostics/report.json").read_text())
            self.assertTrue(report["review_findings"]["solid_background"])

    def test_cleaner_fixes_the_hazy_eval_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = SAMPLES / "badge-export.png"
            self.assertEqual(clean(source, root / "before", "preflight", "--fail-on-findings"), 2)
            findings = json.loads((root / "before/badge-export-diagnostics/report.json").read_text())["review_findings"]
            self.assertGreater(findings["haze_pixels"], 0)
            self.assertGreater(findings["stained_edge_pixels"], 0)
            self.assertEqual(clean(source, root / "ready", "dm-ready"), 0)
            self.assertEqual(clean(root / "ready/badge-export.png", root / "after", "preflight", "--fail-on-findings"), 0)
            with Image.open(root / "ready/badge-export.png") as image:
                colors = [color for _, color in image.convert("RGBA").getcolors(image.width * image.height)]
            self.assertFalse([color for color in colors if color[3] > 32 and color[:3] == (137, 138, 133)])


def run_comparison(upload, placed):
    command = [sys.executable, str(COMPARER), str(SAMPLES / f"{upload}.png"), str(SAMPLES / f"{placed}.png")]
    return subprocess.run(command, capture_output=True, text=True, timeout=30)


def clean(source, output, mode, *options):
    command = [sys.executable, str(CLEANER), str(source), "--output", str(output), "--mode", mode, *options]
    return subprocess.run(command, capture_output=True, text=True, timeout=30).returncode


def sample(name):
    with Image.open(SAMPLES / f"{name}.png") as image:
        return {"width": image.width, "height": image.height, "data": list(image.convert("RGBA").tobytes())}


def framed(image, margin=40):
    width, height = image["width"], image["height"]
    frame = Image.new("RGBA", (width + 2 * margin, height + 2 * margin), tuple(CLEAR))
    frame.paste(Image.frombytes("RGBA", (width, height), bytes(image["data"])), (margin, margin))
    return {"width": frame.width, "height": frame.height, "data": list(frame.tobytes())}


def sticker(outside=CLEAR, border=WHITE, word=WORD):
    columns = [outside] * 4 + [border] * 3 + [BROWN] * 4 + [word] + [border] * 3 + [outside] * 5
    return {"width": 20, "height": 20, "data": [value for _ in range(20) for pixel in columns for value in pixel]}


def compare(upload, placed):
    script = """
const { readFileSync } = require("fs");
const [editor, before, after] = JSON.parse(readFileSync(0, "utf8"));
global.window = {};
eval(readFileSync(editor, "utf8"));
const image = ({ width, height, data }) => ({ width, height, data: Uint8ClampedArray.from(data) });
try {
  console.log(JSON.stringify(window.dmSticker.compareArtwork(image(before), image(after))));
} catch (error) {
  console.log(JSON.stringify({ error: error.message }));
}
"""
    result = subprocess.run(["node", "-e", script], input=json.dumps([str(EDITOR), upload, placed]),
                            capture_output=True, text=True, timeout=20, check=True)
    return json.loads(result.stdout)


if __name__ == "__main__":
    unittest.main()
