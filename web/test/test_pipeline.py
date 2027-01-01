import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'web/src'),str(ROOT/'skills/dm-sticker-layout/scripts')]
from pipeline import run

class BrowserPipeline(unittest.TestCase):
    def make(self,root,name,fmt='PNG'):
        image=Image.new('RGBA',(100,120))
        ImageDraw.Draw(image).ellipse((10,10,90,110),fill='#cc5533')
        image.save(root/name,format=fmt)

    def test_exact_layers_and_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); incoming=root/'input';incoming.mkdir()
            self.make(incoming,'one.png');self.make(incoming,'two.webp','WEBP')
            result=run(root,dict(mode='print-safe',short=30,pages=1,rotate=False,border=4,gap=4,budget=2,tries=2))
            self.assertEqual(len(result['sheets']),1)
            self.assertEqual(result['unplaced'],[])
            sheet=result['sheets'][0]
            self.assertEqual(len(sheet['layers']),2)
            for layer in sheet['layers']:
                with Image.open(root/layer) as png:
                    self.assertEqual(png.size,(1844,1240))
                    self.assertAlmostEqual(png.info['dpi'][0],300,places=1)
                    self.assertTrue(png.info['icc_profile'])
                    self.assertEqual(png.mode,'RGBA')
            with zipfile.ZipFile(root/'dm-stickers.zip') as archive:
                self.assertIn('cleaned/one.png',archive.namelist())
                self.assertIn('cleaned/two.png',archive.namelist())
                self.assertIn('cleaned/one-diagnostics/report.json',archive.namelist())
                data=json.loads(archive.read('layout/layout.json'))
                self.assertEqual({s['file'] for s in data['stickers']},{'cleaned/one.png','cleaned/two.png'})

    def test_invalid_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);incoming=root/'input';incoming.mkdir()
            (incoming/'broken.png').write_text('not a PNG')
            with self.assertRaises((ValueError,OSError)):
                run(root,dict(mode='none',short=30,pages=1,rotate=False,border=4,gap=4,budget=1,tries=1))

if __name__=='__main__': unittest.main()
