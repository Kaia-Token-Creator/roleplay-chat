import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
from render import cover, profile_pages, concept_phrase, render, W,H

def metadata():
    return {"id":"synthetic-test","idol":"Sample Star","korean_name":"Sample Name","group_name":"SAMPLE GROUP","gender":"male","birth_date":"2000-01-01","concept":"knight","features":["A fictional performer used only for software testing."],"distribution_approved":False}

class RenderTests(unittest.TestCase):
    def test_text_and_cover(self):
        m=metadata();p=Image.new("RGB",(W,H),"#78699f")
        self.assertEqual(cover(m,p).size,(W,H))
        self.assertIsNotNone(ImageChops.difference(cover(m,p),p).getbbox())
        self.assertIn("Korean name: Sample Name",profile_pages(m)[0])
        self.assertEqual(concept_phrase({**m,"concept":"gender swap"}),"a woman")
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"metadata.json").write_text(json.dumps(metadata()))
            for i in range(4):Image.new("RGB",(W,H),("#28304e","#52446b","#53707e","#79705e")[i]).save(p/f"image{i}.webp")
            dur=render(p)
            r=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(p/"short.mp4")]))
            video=next(s for s in r["streams"] if s["codec_type"]=="video")
            self.assertEqual((video["width"],video["height"]),(W,H))
            self.assertTrue(any(s["codec_type"]=="audio" for s in r["streams"]))
            self.assertAlmostEqual(float(r["format"]["duration"]),dur,delta=.2)
            self.assertLess((p/"thumbnail.jpg").stat().st_size,2_000_000)

if __name__=="__main__":unittest.main()
