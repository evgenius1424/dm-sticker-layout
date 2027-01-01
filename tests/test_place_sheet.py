import json
import shutil
import subprocess
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
EDITOR = TESTS.parent / "skills" / "dm-sticker-layout" / "scripts" / "editor.js"


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class PlaceSheetTest(unittest.TestCase):
    def test_default_restores_an_intact_cutout(self):
        self.assert_upload_kept(place(), "original")

    def test_default_reports_repaired_damage(self):
        result = place(damaged=True)
        self.assert_upload_kept(result, "restored")
        self.assertGreater(result["artworkChecks"][0]["changedPixels"], 0)

    def test_default_keeps_the_upload_when_comparison_fails(self):
        result = place(damaged=True, cannotCompare=True)
        self.assert_upload_kept(result, "original")
        self.assertIn("503", result["artworkChecks"][0]["reason"])

    def test_solid_rectangle_is_not_restored(self):
        result = place(rectangle=True, damaged=True)
        self.assertEqual(result["artworkChecks"][0]["status"], "solid-background")
        self.assertFalse(result["artworkVerified"])
        self.assertEqual(result["shown"], "cutout")

    def test_confirmed_rectangle_is_restored(self):
        result = place(rectangle=True, damaged=True, options={"allowRectangles": ["a.png"]})
        self.assert_upload_kept(result, "restored")

    def test_waits_for_delayed_cut_lines(self):
        self.assert_upload_kept(place(damaged=True, cutDelay=1500), "restored")

    def test_unchanged_cut_lines_are_reported(self):
        result = place(cutDelay=None)
        self.assertTrue(result["artworkVerified"])
        self.assertFalse(result["cutsUpdated"])

    def test_auto_and_cutout_keep_dm_images(self):
        for artwork, damaged, status in (("auto", False, "intact"), ("cutout", True, "damaged")):
            with self.subTest(artwork):
                result = place(damaged=damaged, options={"artwork": artwork})
                self.assertEqual(result["artworkChecks"][0]["status"], status)
                self.assertEqual(result["shown"], "cutout")

    def test_nothing_is_placed_when_the_upload_cannot_be_kept(self):
        for scenario in ({"cannotRestore": True}, {"editorChanged": True}, {"options": {"method": "pointer"}},
                         {"options": {"allowRectangles": ["other.png"]}}):
            with self.subTest(scenario):
                result = place(**scenario)
                self.assertIn("error", result)
                self.assertEqual(result["placed"], 0)

    def test_accepted_risk_still_places_the_sheet(self):
        for scenario, method, status in (({"cannotRestore": True}, "state", "damaged"),
                                         ({"editorChanged": True}, "pointer", "not-checked")):
            with self.subTest(method):
                result = place(damaged=True, options={"artwork": "cutout"}, **scenario)
                self.assertEqual(result["method"], method)
                self.assertEqual(result["artworkChecks"][0]["status"], status)
                self.assertFalse(result["artworkVerified"])
                self.assertEqual(result["shown"], "cutout")

    def assert_upload_kept(self, result, status):
        self.assertEqual(result["artworkChecks"][0]["status"], status)
        self.assertTrue(result["artworkVerified"])
        self.assertTrue(result["cutsUpdated"])
        self.assertEqual((result["shown"], result["cuts"]), ("upload", "Mupload"))


def place(**scenario):
    scenario = {"cutDelay": 100, "options": {}, **scenario}
    result = subprocess.run(["node", str(TESTS / "fake_editor.js")], input=json.dumps([str(EDITOR), scenario]),
                            capture_output=True, text=True, timeout=30, check=True)
    return json.loads(result.stdout)


if __name__ == "__main__":
    unittest.main()
