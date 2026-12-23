import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
from render import cover, intro_card, countdown_frame, concept_phrase, render, W,H, theme_for, THEMES, end_card, episode_title, revealed

def metadata():
    return {"id":"synthetic-test","idol":"Sample Star","korean_name":"Sample Name","group_name":"SAMPLE GROUP","gender":"male","birth_date":"2000-01-01","concept":"knight","features":["A fictional performer used only for software testing."],"distribution_approved":False}

class RenderTests(unittest.TestCase):
    def test_text_and_cover(self):
        m=metadata();p=Image.new("RGB",(W,H),"#78699f")
        self.assertEqual(cover(m,p).size,(W,H))
        self.assertIsNotNone(ImageChops.difference(cover(m,p),p).getbbox())
        for t in THEMES:
            card=intro_card(m,p,t)
            a=countdown_frame(card,3,0,t)
            b=countdown_frame(card,1,.8,t)
            self.assertEqual(a.getpixel((540,960)),p.getpixel((540,960)))
            self.assertIsNone(ImageChops.difference(a,b).crop((256,456,823,1464)).getbbox())
            self.assertIsNotNone(ImageChops.difference(a,b).crop((444,1550,636,1742)).getbbox())
        self.assertEqual(concept_phrase({**m,"concept":"gender swap"}),"a woman")
    def test_title_and_reveal_counter(self):
        m={**metadata(),"idol":"Jung Wooyoung","group_name":"Ateez","concept":"gender swap"}
        self.assertEqual(episode_title(m),"What if Jung Wooyoung were a woman? : Ateez Jung Wooyoung")
        p=Image.new("RGB",(W,H),"#78699f")
        a,b=revealed(p,1),revealed(p,2)
        self.assertNotEqual(a.crop((50,135,298,247)).tobytes(),b.crop((50,135,298,247)).tobytes())
        self.assertEqual(a.getpixel((950,120)),p.getpixel((950,120)))
    def test_download_cta_on_all_three_reveals(self):
        from unittest.mock import patch
        from render import SETTINGS
        p=Image.new("RGB",(W,H),"#78699f")
        for theme in THEMES:
            for i in (1,2,3):
                with patch.dict(SETTINGS["video"],{"endAd":"Download CTA test"}):
                    a=revealed(p,i,theme)
                with patch.dict(SETTINGS["video"],{"endAd":"Different download CTA"}):
                    b=revealed(p,i,theme)
                self.assertNotEqual(a.crop((50,1390,900,1605)).tobytes(),b.crop((50,1390,900,1605)).tobytes())
                self.assertEqual(a.crop((0,300,W,1390)).tobytes(),p.crop((0,300,W,1390)).tobytes())
                self.assertEqual(a.crop((0,1606,W,H)).tobytes(),p.crop((0,1606,W,H)).tobytes())
    def test_color_rotation(self):
        import datetime as dt
        from PIL import ImageColor
        date=dt.date(2026,12,18)
        ids=[(date+dt.timedelta(days=i//4)).isoformat()+"-"+("h03","male","h15","female")[i%4] for i in range(10)]
        names=[theme_for({"id":key})["name"] for key in ids]
        self.assertEqual(len(set(names[:5])),5)
        self.assertEqual(names[:5],names[5:])
        def lum(c):
            a=[v/255 for v in ImageColor.getrgb(c)]
            a=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in a]
            return sum(x*y for x,y in zip(a,(.2126,.7152,.0722)))
        for t in THEMES:
            for bg in ("background","card"):
                for fg in ("text","accent","highlight","muted"):
                    self.assertGreaterEqual((lum(t[fg])+.05)/(lum(t[bg])+.05),4.5)
            self.assertEqual(end_card(t).getpixel((0,0)),ImageColor.getrgb(t["background"]))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg not installed")
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"metadata.json").write_text(json.dumps(metadata()))
            for i in range(4):Image.new("RGB",(W,H),("#28304e","#52446b","#53707e","#79705e")[i]).save(p/f"image{i}.webp")
            dur=render(p)
            self.assertAlmostEqual(dur,18)
            r=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(p/"short.mp4")]))
            video=next(s for s in r["streams"] if s["codec_type"]=="video")
            self.assertEqual((video["width"],video["height"]),(W,H))
            self.assertTrue(any(s["codec_type"]=="audio" for s in r["streams"]))
            self.assertAlmostEqual(float(r["format"]["duration"]),dur,delta=.2)
            self.assertLess((p/"thumbnail.jpg").stat().st_size,2_000_000)

if __name__=="__main__":unittest.main()
