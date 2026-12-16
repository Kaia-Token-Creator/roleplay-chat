import unittest
from pathlib import Path
from PIL import Image
from watermark import apply_watermark
from generate import ROOT, SETTINGS

class WatermarkTests(unittest.TestCase):
    def test_logo_and_position(self):
        cfg=SETTINGS["image"]["watermark"]
        with Image.open(ROOT/cfg["asset"]) as logo:
            self.assertEqual(logo.convert("RGBA").getpixel((0,0))[3],0)
        im=Image.new("RGB",(1080,1920),(180,180,180))
        result=apply_watermark(im,cfg,ROOT)
        self.assertEqual(result.size,im.size)
        self.assertEqual(result.getpixel((500,500)),im.getpixel((500,500)))
        self.assertNotEqual(result.getpixel((160,1860)),im.getpixel((160,1860)))

if __name__=="__main__":
    unittest.main()
