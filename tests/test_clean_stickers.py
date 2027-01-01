import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/dm-sticker-layout/scripts/clean_stickers.py'


class CleanerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.originals = self.root / 'originals'
        self.originals.mkdir()
        self.output = self.root / 'print-ready'
        self.path = self.originals / 'sticker.png'
        a = np.zeros((40, 40, 4), dtype=np.uint8)
        a[:, :, :3] = [9, 20, 30]
        a[10:30, 10:30] = [130, 40, 80, 255]
        a[15:17, 15:17] = [7, 8, 9, 0]  # intentional interior hole
        a[9, 15] = [240, 240, 240, 100]
        a[10, 15] = [255, 255, 255, 255]
        a[10, 16] = [10, 200, 30, 20]  # coloured edge must stay unchanged
        a[3, 3] = [10, 10, 10, 2]  # isolated, faint noise
        a[3, 35] = [200, 5, 5, 255]  # intentional detached detail
        self.original = a
        Image.fromarray(a).save(self.path, dpi=(300, 300))

    def run_cli(self, *args, success=True):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def test_conservative_preserves_artwork_and_internal_transparency(self):
        before_bytes = self.path.read_bytes()
        self.run_cli(self.path, '--output', self.output, '--mode', 'conservative')
        self.assertEqual(self.path.read_bytes(), before_bytes)
        with Image.open(self.output / 'sticker.png') as result:
            a = np.array(result)
            self.assertEqual(result.size, (40, 40))
            self.assertAlmostEqual(result.info['dpi'][0], 300, delta=0.1)
            self.assertTrue(result.info.get('icc_profile'))
        self.assertTrue(np.all(a[self.original[:, :, 3] == 255] == self.original[self.original[:, :, 3] == 255]))
        self.assertTrue(np.array_equal(a[10, 16], self.original[10, 16]))
        self.assertEqual(a[3, 3].tolist(), [255, 255, 255, 0])
        self.assertEqual(a[15, 15].tolist(), [255, 255, 255, 0])
        self.assertTrue(np.all(a[a[:, :, 3] == 0, :3] == 255))
        report = json.loads((self.output / 'sticker-diagnostics/report.json').read_text())
        self.assertEqual(report['changes']['removed_noise_pixels'], 1)
        self.assertEqual(report['changes']['opaque_pixels_changed'], 0)
        self.assertEqual(len(report['input']['alpha_histogram']), 256)
        self.assertEqual(report['input']['transparent_regions']['count'], 2)
        self.assertTrue((self.output / 'sticker-diagnostics/difference.png').is_file())

    def test_print_safe_only_repairs_proven_near_white_edge(self):
        self.run_cli(self.path, '--output', self.output, '--mode', 'print-safe')
        a = np.array(Image.open(self.output / 'sticker.png'))
        self.assertEqual(a[9, 15].tolist(), [255, 255, 255, 100])
        self.assertTrue(np.array_equal(a[10, 16], self.original[10, 16]))
        self.assertTrue(np.array_equal(a[self.original[:, :, 3] == 255], self.original[self.original[:, :, 3] == 255]))

    def test_white_rim_trims_gray_fringe_and_preserves_artwork(self):
        artwork = np.zeros((48, 48, 4), dtype=np.uint8)
        artwork[8:40, 8:40] = [190, 190, 190, 255]
        artwork[10:38, 10:38] = [255, 255, 255, 255]
        artwork[16:32, 16:32] = [190, 190, 190, 255]
        artwork[8, 24] = [220, 65, 50, 255]
        artwork[3, 35] = [200, 5, 5, 255]
        Image.fromarray(artwork).save(self.path)

        self.run_cli(self.path, '--output', self.output, '--mode', 'white-rim')
        with Image.open(self.output / 'sticker.png') as image:
            cleaned = np.array(image)
        self.assertEqual(cleaned[8, 20].tolist(), [255, 255, 255, 120])
        self.assertTrue(np.array_equal(cleaned[10:38, 10:38], artwork[10:38, 10:38]))
        self.assertTrue(np.array_equal(cleaned[8, 24], artwork[8, 24]))
        self.assertTrue(np.array_equal(cleaned[3, 35], artwork[3, 35]))

    def gray_rim_fixture(self):
        artwork = np.full((56, 64, 4), 255, dtype=np.uint8)
        artwork[:, :, 3] = 0
        artwork[10:46, 10:54] = [255, 255, 255, 255]
        artwork[8:10, 18:25] = [190, 191, 190, 255]
        artwork[9, 31:35] = [208, 208, 208, 64]
        artwork[9, 40] = [190, 170, 150, 255]
        artwork[17:22, 16:19] = [190, 190, 190, 255]  # interior lettering
        artwork[22:25, 16:19, 3] = 0  # enclosed opening beside lettering
        artwork[24:31, 10:17] = [190, 190, 190, 255]  # broad artwork at edge
        artwork[4, 25] = [190, 190, 190, 255]  # detached detail
        Image.fromarray(artwork).save(self.path)
        return artwork

    def test_preflight_fingerprints_exact_png_and_maps_connected_gray(self):
        artwork = self.gray_rim_fixture()
        artwork[0, 0, :3] = 0  # hidden RGB must be reported without rewriting
        Image.fromarray(artwork).save(self.path)
        payload = self.path.read_bytes()
        result = self.run_cli(self.path, '--output', self.output, '--mode', 'preflight',
                              '--fail-on-findings', success=False)
        self.assertEqual(result.returncode, 2)
        diagnostics = self.output / 'sticker-diagnostics'
        report = json.loads((diagnostics / 'report.json').read_text())
        self.assertEqual(self.path.read_bytes(), payload)
        self.assertIsNone(report['output'])
        self.assertFalse((self.output / 'sticker.png').exists())
        self.assertEqual(report['sha256'], hashlib.sha256(payload).hexdigest())
        self.assertEqual(report['input']['nonwhite_transparent_pixels'], 1)
        self.assertEqual(report['input'], report['output_analysis'])
        self.assertEqual(report['gray_rim_candidates']['pixels'], 18)
        with Image.open(diagnostics / 'gray-rim-candidates.png') as image:
            mask = np.array(image) == 255
        expected = np.zeros(artwork.shape[:2], dtype=bool)
        expected[8:10, 18:25] = True
        expected[9, 31:35] = True
        np.testing.assert_array_equal(mask, expected)

    def test_targeted_cleanup_changes_only_mapped_pixels(self):
        artwork = self.gray_rim_fixture()
        self.run_cli(self.path, '--output', self.output, '--mode', 'targeted-gray-rim')
        target = self.output / 'sticker.png'
        with Image.open(target) as image:
            cleaned = np.array(image)
        expected = artwork.copy()
        expected[8:10, 18:25] = [255, 255, 255, 120]
        expected[9, 31:35] = [255, 255, 255, 44]
        np.testing.assert_array_equal(cleaned, expected)
        diagnostics = self.output / 'sticker-diagnostics'
        report = json.loads((diagnostics / 'report.json').read_text())
        self.assertEqual(report['changes']['trimmed_fringe_pixels'], 18)
        check = self.root / 'recheck'
        self.run_cli(target, '--output', check, '--mode', 'preflight')
        report = json.loads((check / 'sticker-diagnostics/report.json').read_text())
        self.assertEqual(report['gray_rim_candidates']['pixels'], 0)

    def dm_ready(self, artwork):
        Image.fromarray(artwork).save(self.path)
        self.run_cli(self.path, '--output', self.output, '--mode', 'dm-ready')
        with Image.open(self.output / 'sticker.png') as image:
            return np.array(image)

    def white_sticker(self):
        artwork = np.full((60, 60, 4), [137, 138, 133, 0], dtype=np.uint8)
        artwork[15:45, 15:45] = [255, 255, 255, 255]
        artwork[22:38, 22:38] = [180, 60, 20, 255]
        return artwork

    def test_dm_ready_removes_connected_haze_and_background_stain(self):
        artwork = self.white_sticker()
        artwork[36:46, 36:46] = [255, 255, 255, 0]
        artwork[14, 15:45] = [140, 141, 138, 120]
        artwork[9:14, 20:30] = [137, 138, 133, 6]
        artwork[2:8, 50:58] = [137, 138, 133, 26]
        cleaned = self.dm_ready(artwork)
        expected = artwork.copy()
        expected[expected[:, :, 3] < 32] = [255, 255, 255, 0]
        expected[13, 20:30] = [255, 255, 255, 6]
        expected[14, 15:45] = [255, 255, 255, 120]
        np.testing.assert_array_equal(cleaned, expected)

        before, after = self.root / 'before', self.root / 'after'
        result = self.run_cli(self.path, '--output', before, '--mode', 'preflight',
                              '--fail-on-findings', success=False)
        self.assertEqual(result.returncode, 2)
        findings = json.loads((before / 'sticker-diagnostics/report.json').read_text())['review_findings']
        self.assertEqual(findings['haze_pixels'], 88)
        self.assertEqual(findings['stained_edge_pixels'], 40)
        self.run_cli(self.output / 'sticker.png', '--output', after, '--mode', 'preflight', '--fail-on-findings')

    def test_preflight_skips_cleaner_diagnostics(self):
        self.dm_ready(self.white_sticker())
        check = self.root / 'check'
        self.run_cli(self.output, '--output', check, '--mode', 'preflight')
        self.assertEqual([p.name for p in check.iterdir()], ['sticker-diagnostics'])

    def test_dm_ready_preserves_soft_shadow_coloured_edges_and_detached_art(self):
        artwork = self.white_sticker()
        artwork[:, :, :3][artwork[:, :, 3] == 0] = 255
        for step, alpha in enumerate((120, 100, 80, 60, 40, 24, 12, 4)):
            artwork[45 + step, 15:45] = [90, 90, 90, alpha]
        artwork[22:38, 15:22] = [180, 60, 20, 255]
        artwork[22:38, 14] = [180, 60, 20, 90]
        artwork[3:6, 3:6] = [20, 80, 200, 255]
        np.testing.assert_array_equal(self.dm_ready(artwork), artwork)

    def test_dm_ready_removes_faint_gray_specks(self):
        artwork = self.white_sticker()
        artwork[36:46, 36:46] = [255, 255, 255, 0]
        artwork[3:6, 3:6] = [137, 138, 133, 40]
        artwork[5, 50] = [90, 90, 90, 127]
        artwork[50:54, 50:54] = [200, 201, 198, 100]
        artwork[49, 50:54] = [200, 201, 198, 12]
        cleaned = self.dm_ready(artwork)
        outside = np.ones(artwork.shape[:2], dtype=bool)
        outside[15:45, 15:45] = False
        self.assertFalse(cleaned[outside, 3].any())
        np.testing.assert_array_equal(cleaned[15:45, 15:45], artwork[15:45, 15:45])
        report = json.loads((self.output / 'sticker-diagnostics/report.json').read_text())
        self.assertEqual(report['changes']['removed_gray_specks']['count'], 3)
        self.run_cli(self.output / 'sticker.png', '--output', self.root / 'after',
                     '--mode', 'preflight', '--fail-on-findings')

    def test_dm_ready_keeps_small_details_that_are_not_faint_gray_specks(self):
        artwork = self.white_sticker()
        artwork[:, :, :3][artwork[:, :, 3] == 0] = 255
        artwork[3:5, 3:5] = [137, 138, 133, 255]
        artwork[3:5, 12:14] = [137, 138, 133, 128]
        artwork[3:5, 22:24] = [20, 80, 200, 40]
        artwork[3:8, 32:37] = [137, 138, 133, 40]
        artwork[20, 46] = [137, 138, 133, 90]
        cleaned = self.dm_ready(artwork)
        np.testing.assert_array_equal(cleaned[:, :, 3], artwork[:, :, 3])
        np.testing.assert_array_equal(cleaned[:12], artwork[:12])

    def test_default_and_conservative_are_equivalent_with_connected_gray(self):
        artwork = self.gray_rim_fixture()
        explicit = self.root / 'explicit'
        self.run_cli(self.path, '--output', self.output)
        self.run_cli(self.path, '--output', explicit, '--mode', 'conservative')
        for directory in (self.output, explicit):
            with Image.open(directory / 'sticker.png') as image:
                np.testing.assert_array_equal(np.array(image), artwork)
        default_report = json.loads((self.output / 'sticker-diagnostics/report.json').read_text())
        explicit_report = json.loads((explicit / 'sticker-diagnostics/report.json').read_text())
        default_report.pop('output')
        explicit_report.pop('output')
        self.assertEqual(default_report, explicit_report)

    def test_preflight_rejects_non_png_and_animated_png(self):
        Image.fromarray(self.original).save(self.path, format='WEBP', lossless=True)
        self.run_cli(self.path, '--output', self.output, '--mode', 'preflight', success=False)
        frame = Image.fromarray(self.original)
        frame.save(self.path, save_all=True, append_images=[frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT)])
        self.run_cli(self.path, '--output', self.output, '--mode', 'preflight', success=False)
        self.assertFalse(self.output.exists())

    def test_analyse_and_webp_batch_leave_sources_unchanged(self):
        second = self.originals / 'second.webp'
        Image.fromarray(self.original).save(second, 'WEBP', lossless=True)
        saved = {p: p.read_bytes() for p in (self.path, second)}
        self.run_cli(self.originals, '--output', self.output, '--mode', 'analyse-only')
        self.assertFalse((self.output / 'sticker.png').exists())
        self.assertTrue((self.output / 'second-diagnostics/report.json').exists())
        self.assertTrue(all(p.read_bytes() == b for p, b in saved.items()))

    def test_output_collision_and_nested_directory_rejected(self):
        self.run_cli(self.originals, '--output', self.originals / 'out', success=False)
        self.run_cli(self.path, '--output', self.output)
        self.run_cli(self.path, '--output', self.output, success=False)

    def test_webp_is_exported_as_png(self):
        second = self.originals / 'single.webp'
        Image.fromarray(self.original).save(second, 'WEBP', lossless=True)
        self.run_cli(second, '--output', self.output, '--mode', 'print-safe')
        with Image.open(self.output / 'single.png') as im:
            self.assertEqual((im.format, im.mode, im.size), ('PNG', 'RGBA', (40, 40)))


if __name__ == '__main__':
    unittest.main()
