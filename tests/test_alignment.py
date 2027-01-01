import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "dm-sticker-layout" / "scripts"))

from PIL import Image

from align_dm import load_job, review_needed
from compose import compose


class PrintJobTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.source = self.directory / "art.png"
        Image.new("RGBA", (20, 20), "#ff0000").save(self.source)
        self.layout = {
            "sheet_mm": [126, 170],
            "stickers": [{
                "file": str(self.source), "cx_mm": 63, "cy_mm": 85,
                "short_mm": 40, "angle": 0,
            }],
        }
        self.layout_path = self.directory / "layout.json"
        self.layout_path.write_text(json.dumps(self.layout))
        self.output = self.directory / "page.png"

    def test_composed_sheet_passes_preflight(self):
        compose(self.layout, self.output, 300, 3)
        self.assertEqual(load_job(self.layout_path), [(self.output, self.layout)])

    def test_wrong_bleed_fails_preflight(self):
        compose(self.layout, self.output, 300, 0)
        with self.assertRaisesRegex(ValueError, "3 mm bleed"):
            load_job(self.layout_path)

    def test_opaque_page_fails_preflight(self):
        Image.new("RGBA", (1559, 2079), "white").save(self.output, dpi=(300, 300))
        with self.assertRaisesRegex(ValueError, "transparent padding"):
            load_job(self.layout_path)

    def test_missing_manifest_sheet_prevents_batch(self):
        manifest = self.directory / "manifest.json"
        second = self.directory / "second"
        second.mkdir()
        (second / self.layout_path.name).write_text(json.dumps(self.layout))
        manifest.write_text(json.dumps({"sheets": ["layout.json", "second/layout.json"]}))
        compose(self.layout, self.directory / "sheet-01.png", 300, 3)
        with self.assertRaisesRegex(ValueError, "sheet-02.png missing"):
            load_job(manifest)


class EditorReviewTests(unittest.TestCase):
    def test_reports_alignment_only_with_one_image_and_matching_geometry(self):
        box = {"left": 100, "top": 100, "right": 300, "bottom": 400}
        result = {
            "bleed": box, "frame": box, "artwork": box,
            "artworkCount": 1, "contours": 5, "expected_contours": 5,
        }
        self.assertFalse(review_needed(result))
        self.assertTrue(review_needed(dict(result, artworkCount=2)))
        self.assertTrue(review_needed(dict(result, contours=4)))
        self.assertTrue(review_needed(dict(result, artwork=dict(box, right=290))))



import unittest

from pathlib import Path
from runpy import run_path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "dm-sticker-layout" / "scripts"
review_needed = run_path(str(SCRIPTS / "align_dm.py"))["review_needed"]


class AlignmentCheckTest(unittest.TestCase):
    def setUp(self):
        bleed = dict(left=100, right=560, top=80, bottom=694)
        self.result = dict(
            bleed=bleed, frame=bleed.copy(), artwork=bleed.copy(),
            contours=5, expected_contours=5, artworkCount=1,
        )

    def test_rounding_at_bleed_is_accepted(self):
        self.result["artwork"]["right"] += 2
        self.assertFalse(review_needed(self.result))

    def test_offset_frame_requires_review_with_correct_contour_count(self):
        self.result["frame"] = {edge: coord + 45 for edge, coord in self.result["frame"].items()}
        self.assertTrue(review_needed(self.result))

    def test_merged_contours_require_review_with_correct_geometry(self):
        self.result["contours"] = 4
        self.assertTrue(review_needed(self.result))
