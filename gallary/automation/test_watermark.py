import unittest
from pathlib import Path
from PIL import Image
from watermark import apply_watermark
from generate import ROOT, SETTINGS, write_image
import io
import tempfile

class WatermarkTests(unittest.TestCase):
    def test_logo_and_position(self):
        cfg=SETTINGS["image"]["watermark"]
        with Image.open(ROOT/cfg["asset"]) as logo:
            self.assertEqual(logo.convert("RGBA").getpixel((0,0))[3],0)
        im=Image.new("RGB",(1080,1920),(180,180,180))
        result=apply_watermark(im,cfg,ROOT)
        self.assertEqual(result.size,im.size)
        self.assertEqual(result.getpixel((500,500)),im.getpixel((500,500)))
        self.assertEqual(cfg["position"],"top_right")
        self.assertGreater(cfg["widthFraction"],.25)
        from PIL import ImageChops
        diff=ImageChops.difference(result,im).getbbox()
        self.assertIsNotNone(diff)
        self.assertGreaterEqual(diff[0],320)
        self.assertGreaterEqual(diff[1],10)
        self.assertLess(diff[1],24)
        self.assertLess(diff[3],145)
        self.assertGreater(diff[2]-diff[0],500)
        self.assertEqual(result.getpixel((160,1860)),im.getpixel((160,1860)))

    def test_high_face_stays_clear(self):
        from unittest.mock import patch
        from PIL import ImageChops
        im=Image.new("RGB",(1080,1920),"gray")
        with patch("render.face_box",return_value=(430,65,250,240)):
            out=apply_watermark(im,SETTINGS["image"]["watermark"],ROOT)
        delta=ImageChops.difference(out,im)
        self.assertIsNotNone(delta.getbbox())
        self.assertIsNone(delta.crop((430,65,680,305)).getbbox())

    def test_profile_is_clean_and_has_no_thumbnail(self):
        im=Image.new("RGB",(1080,1920),(180,180,180))
        raw=io.BytesIO()
        im.save(raw,format="PNG")
        with tempfile.TemporaryDirectory() as d:
            full=Path(d)/"image0.webp"
            thumb=Path(d)/"thumb0.webp"
            write_image(raw.getvalue(),full,thumb,position=0)
            self.assertFalse(thumb.exists())
            with Image.open(full) as out:
                self.assertEqual(out.size, im.size)
                self.assertLess(max(abs(a-b) for a,b in zip(out.getpixel((840,160)),im.getpixel((840,160)))),5)
            for i in (1,2,3):
                write_image(raw.getvalue(),full,thumb,position=i)
                self.assertTrue(thumb.is_file())
                with Image.open(full) as out:
                    from PIL import ImageChops
                    diff=ImageChops.difference(out.convert("RGB"),im).crop((400,12,1060,140))
                    if i==1:
                        from render import cover_source
                        self.assertIsNone(ImageChops.difference(cover_source(full.parent,out).crop((0,0,1080,200)),im.crop((0,0,1080,200))).getbbox())
                    self.assertGreater(max(v[1] for v in diff.getextrema()),10)

if __name__=="__main__":
    unittest.main()
