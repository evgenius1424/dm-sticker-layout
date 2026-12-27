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
            contours=5, expected_contours=5,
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
