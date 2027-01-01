import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "dm-sticker-layout" / "scripts"


class LayoutTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.art = self.root / "sticker PNGs"
        self.art.mkdir()
        self.out = self.root / "output"
        for index in range(3):
            shape = Image.new("RGBA", (90, 110))
            ImageDraw.Draw(shape).rectangle((10, 10, 79, 99), fill="red")
            shape.save(self.art / f"sticker-{index}.png")

    def command(self, script, *args, success=True, rectangles=True):
        if script == "nest.py" and rectangles:
            args = (*args, "--allow-rectangles")
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / script), *map(str, args)],
            capture_output=True, text=True, cwd=self.root, timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def pack(self, *args, success=True):
        return self.command(
            "nest.py", self.art, "--sheet", "110x110", "--out", self.out, *args, success=success,
        )

    def read(self, path):
        return json.loads((self.out / path).read_text(encoding="utf-8"))

    def test_one_sheet_keeps_40mm_and_reports_leftovers(self):
        self.pack("--pages", 1, "--short", 40)
        layout = self.read("layout.json")
        self.assertEqual(layout["short_mm"], 40)
        self.assertEqual(len(layout["stickers"]), 2)
        names = {p["name"] for p in layout["stickers"]}
        names.update(Path(path).name for path in layout["unplaced"])
        self.assertEqual(names, {p.name for p in self.art.iterdir()})
        self.command("compose.py", self.out / "layout.json")
        with Image.open(self.out / "page.png") as page:
            self.assertEqual(page.mode, "RGBA")
            self.assertEqual(page.size, (1370, 1370))
            self.assertEqual(page.getpixel((0, 0))[3], 0)

    def test_measured_cuts_change_packing_and_preview_at_the_sampled_size(self):
        calibration = self.root / "cuts.json"
        motifs = [
            {"file": str(source.relative_to(self.root)), "angle": 0,
             "points_mm": [[-21, -27], [20.5, -27], [20.5, 27], [-21, 27]]}
            for source in sorted(self.art.glob("*.png"))[:2]
        ]
        calibration.write_text(json.dumps({"version": 1, "short_mm": 40, "motifs": motifs}))
        args = (self.art, "--sheet", "90x70", "--pages", 1, "--short", 40,
                "--gap", 0, "--out", self.out)

        self.command("nest.py", *args, "--angles", 0)
        self.assertEqual(len(self.read("layout.json")["stickers"]), 1)

        self.command("nest.py", *args, "--angles", 0, "--calibration", calibration)
        layout = self.read("layout.json")
        self.assertEqual([p["cut_source"] for p in layout["stickers"]], ["measured", "measured"])
        self.assertEqual([Path(path).name for path in layout["unplaced"]], ["sticker-2.png"])
        for placement in layout["stickers"]:
            self.assertAlmostEqual(placement["cx_mm"] - placement["x_mm"], 21.25)
        with Image.open(self.out / "preview.png") as preview:
            self.assertIn((224, 0, 163), preview.getdata())
        self.command("compose.py", self.out / "layout.json")

        self.command("nest.py", *args, "--angles", 180, "--calibration", calibration)
        layout = self.read("layout.json")
        self.assertEqual(len(layout["stickers"]), 1)
        self.assertEqual(layout["stickers"][0]["cut_source"], "estimated")
        self.assertEqual(layout["stickers"][0]["angle"], 180)

        result = self.pack("--short", 41, "--calibration", calibration, success=False)
        self.assertIn("calibration short_mm must match the fixed artwork size", result.stderr)

    def test_mixed_sizes_compose_and_reject_missing_inputs(self):
        sizes = self.root / "sizes.json"
        expected = {p.name: size for p, size in zip(sorted(self.art.glob("*.png")), [42, 34, 20])}
        data = {str(self.art.name + "/" + name): size for name, size in expected.items()}
        sizes.write_text(json.dumps(data))
        self.pack("--sizes", sizes, "--pages", 1, "--angles", 0, "--gap", 2)
        layout = self.read("layout.json")
        self.assertEqual(layout["mode"], "mixed")
        self.assertIsNone(layout["short_mm"])
        self.assertEqual(layout["unplaced"], [])
        self.assertEqual({p["name"]: p["short_mm"] for p in layout["stickers"]}, expected)
        self.command("compose.py", self.out / "layout.json", "--layers")
        self.assertEqual(len(list((self.out / "page-layers").glob("*.png"))), 3)
        data.pop(next(iter(data)))
        sizes.write_text(json.dumps(data))
        result = self.pack("--sizes", sizes, success=False)
        self.assertIn("missing sizes for", result.stderr)

    def test_layers_have_no_resampling_haze_or_tinted_white_edges(self):
        for source in self.art.iterdir():
            shape = Image.new("RGBA", (900, 1100), (255, 255, 255, 0))
            draw = ImageDraw.Draw(shape)
            draw.ellipse((20, 20, 880, 1080), fill="white")
            draw.ellipse((120, 120, 780, 980), fill="brown")
            shape.save(source)
        self.pack("--pages", 1, "--short", 30, "--angles", 30)
        self.command("compose.py", self.out / "layout.json", "--layers")
        layers = list((self.out / "page-layers").glob("*.png"))
        self.assertTrue(layers)
        self.command("clean_stickers.py", self.out / "page-layers", "--output", self.root / "preflight",
                     "--mode", "preflight", "--fail-on-findings")

    def test_enlarged_layers_have_no_resampling_haze(self):
        samples = SCRIPTS.parent / "evals" / "files"
        cleaned, sheets = self.root / "cleaned", self.root / "sheets"
        self.command("clean_stickers.py", samples / "wave-gray-rim.png", "--output", cleaned, "--mode", "dm-ready")
        self.command("nest.py", cleaned, "--sheet", "152.125x100.987", "--out", sheets)
        self.command("compose.py", sheets / "layout.json", "--bleed", 2, "--layers")
        self.command("clean_stickers.py", sheets / "page-layers", "--output", self.root / "preflight",
                     "--mode", "preflight", "--fail-on-findings")

    def test_mixed_measured_mode_uses_recorded_sizes_and_angles(self):
        names = sorted(self.art.glob("*.png"))
        sizes = self.root / "sizes.json"
        sizes.write_text(json.dumps({str(p): size for p, size in zip(names, [42, 34, 20])}))
        cuts = self.root / "cuts.json"
        entries = [
            {"file": str(p), "short_mm": size, "angle": angle,
             "points_mm": [[-20, -23], [20, -23], [20, 23], [-20, 23]]}
            for p, size, angle in zip(names, [42, 34], [0, 90])
        ]
        cuts.write_text(json.dumps({"version": 2, "motifs": entries}))
        flags = ("--sizes", sizes, "--calibration", cuts, "--measured-only", "--pages", 1, "--gap", 2)
        self.pack(*flags)
        layout = self.read("layout.json")
        self.assertEqual({p["name"]: (p["short_mm"], p["angle"], p["cut_source"])
                          for p in layout["stickers"]},
                         {names[0].name: (42, 0, "measured"), names[1].name: (34, 90, "measured")})
        self.assertEqual(layout["unplaced"], [str(names[2].resolve())])
        entries[0]["short_mm"] = 41
        cuts.write_text(json.dumps({"version": 2, "motifs": entries}))
        self.assertIn("calibration short_mm must match", self.pack(*flags, success=False).stderr)

    def test_auto_pages_and_explicit_two_pages_cover_every_input(self):
        for args in [(), ("--pages", 2)]:
            with self.subTest(args=args):
                self.pack("--short", 40, *args)
                manifest = self.read("manifest.json")
                self.assertEqual(manifest["short_mm"], 40)
                self.assertEqual(len(manifest["sheets"]), 2)
                self.assertEqual(manifest["unplaced"], [])
                placements = [p for path in manifest["sheets"] for p in self.read(path)["stickers"]]
                self.assertCountEqual([p["name"] for p in placements], [p.name for p in self.art.iterdir()])
                self.command("compose.py", self.out / "manifest.json")
                self.assertEqual(len(list(self.out.glob("sheet-*/*.png"))), 4)

    def test_maximize_size_can_fit_every_input_on_one_sheet(self):
        self.pack("--maximize-size", "--angles", 0)
        layout = self.read("layout.json")
        self.assertLess(layout["short_mm"], 40)
        self.assertEqual(len(layout["stickers"]), 3)
        self.assertEqual(layout["unplaced"], [])
        self.assertTrue(all(p["angle"] == 0 for p in layout["stickers"]))

    def test_rotation_requires_capacity_improvement_by_default(self):
        shape = Image.new("RGBA", (40, 80), "red")
        source = self.root / "tall.png"
        shape.save(source)
        args = (source, "--sheet", "100x60", "--pages", 1, "--out", self.out)

        self.command("nest.py", *args, "--maximize-size")
        upright = self.read("layout.json")
        self.assertEqual(upright["stickers"][0]["angle"], 0)

        self.command("nest.py", *args, "--maximize-size", "--min-gain", "0.03")
        larger = self.read("layout.json")
        self.assertGreater(larger["short_mm"], upright["short_mm"])
        self.assertIn(larger["stickers"][0]["angle"], (90, 270))

        self.command("nest.py", *args, "--short", 39)
        fixed = self.read("layout.json")
        self.assertEqual(fixed["unplaced"], [])
        self.assertIn(fixed["stickers"][0]["angle"], (90, 270))

    def test_default_short_side_is_50mm(self):
        self.pack("--pages", 1)
        self.assertEqual(self.read("layout.json")["short_mm"], 50)

    def test_unconfirmed_rectangle_is_not_packed(self):
        result = self.command("nest.py", self.art, "--out", self.out, success=False, rectangles=False)
        self.assertIn("sticker-0.png", result.stderr)
        self.assertIn("--allow-rectangles", result.stderr)
        self.assertFalse(self.out.exists())

    def test_fully_transparent_input_fails_with_filename(self):
        Image.new("RGBA", (30, 30)).save(self.art / "empty.png")
        result = self.pack(success=False)
        self.assertIn("empty.png: no visible artwork", result.stderr)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
