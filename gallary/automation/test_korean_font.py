import unittest
from unittest.mock import patch
from PIL import Image
import render

class KoreanFontTests(unittest.TestCase):
    def test_regular_and_bold_have_distinct_hangul(self):
        for bold in (False,True):
            f=render.font(44,bold,"Minju (민주)")
            masks={bytes(f.getmask(c)) for c in "민주윤아원희\U0010ffff"}
            self.assertEqual(len(masks),7)
            self.assertEqual(f.getname(),("Noto Sans CJK KR","Bold" if bold else "Regular"))
            self.assertLess(f.getlength("Korean name: 민주"),890)
            self.assertNotEqual(f.getname(),render.font(44,bold,"Minju").getname())

    def test_profile_and_cover_use_english_stage_name_only(self):
        pic=Image.new("RGB",(render.W,render.H),"#293845")
        def pixels(name):
            m=dict(idol="Wonhee (원희)",group_name="ILLIT (아일릿)",korean_name=name,
                   birth_date="2007-06-26",features=["Won a rookie award","Korean fact 원희"],concept="office worker")
            page=render.profile_pages(m)[0]
            self.assertIn("Name: Wonhee",page)
            self.assertNotIn("Korean name",page)
            self.assertFalse(render.CJK.search(page))
            self.assertEqual(render.display_name(m),"Wonhee")
            self.assertFalse(render.CJK.search(render.episode_title(m)))
            with patch.object(render,"question_overlay"):
                cover=render.cover(m,pic).tobytes()
            return page,render.profile_frame(pic,page,len(page),1,1).tobytes(),cover
        self.assertEqual(pixels("민주"),pixels("원희"))

    def test_chime_has_three_ascending_notes(self):
        import tempfile,wave,math
        from pathlib import Path
        from array import array
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"sound.wav"
            render.audio(path,1,[(.1,"chime")])
            with wave.open(str(path),"rb") as w:
                rate=w.getframerate()
                samples=array("h",w.readframes(w.getnframes()))
            self.assertFalse(any(samples[:int(.1*rate)]))
            for offset,pitch in ((0,523.251),(.095,659.255),(.190,783.991)):
                start=int((.1+offset+.015)*rate)
                chunk=samples[start:start+int(.05*rate)]
                def power(f):
                    return sum(sum(x*fn(2*math.pi*f*j/rate) for j,x in enumerate(chunk))**2 for fn in (math.sin,math.cos))
                self.assertGreater(power(pitch),power(pitch+35)*3)
            self.assertFalse(any(samples[int(.6*rate):]))

    def test_chimes_at_opening_profile_and_each_reveal(self):
        import json,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            episode=Path(td)
            m=dict(idol="Wonhee",group_name="ILLIT",gender="female",birth_date="2007-06-26",
                   features=["Won a rookie award"],concept="office worker")
            (episode/"metadata.json").write_text(json.dumps(m))
            for i in range(4):
                Image.new("RGB",(render.W,render.H)).save(episode/f"image{i}.webp")
            frame=Image.new("RGB",(32,32))
            def fake_ffmpeg(args,**kwargs):
                Path(args[-1]).touch()
            with patch.object(render,"cover",return_value=frame),patch.object(render,"profile_pages",return_value=["AB","CD"]),patch.object(render,"profile_frame",return_value=frame),patch.object(render,"interstitial",return_value=frame),patch.object(render,"revealed",return_value=frame),patch.object(render,"end_card",return_value=frame),patch.object(render.shutil,"which",return_value="ffmpeg"),patch.object(render.subprocess,"run",side_effect=fake_ffmpeg),patch.object(render,"audio") as audio:
                render.render(episode)
            events=audio.call_args.args[2]
            v=render.SETTINGS["video"]
            reveal=v["firstFrameSeconds"]+2*(2/v["profileCharsPerSecond"]+v["profileHoldSeconds"])+v["transitionSeconds"]+v["countdownSeconds"]
            expected=[0,v["firstFrameSeconds"]]+[reveal+i*v["revealSecondsEach"] for i in range(3)]
            actual=[t for t,k in events if k=="chime"]
            self.assertEqual(len(actual),len(expected))
            for a,b in zip(actual,expected):self.assertAlmostEqual(a,b)
            self.assertEqual(sum(k=="key" for _,k in events),2)
            self.assertEqual(sum(k=="count" for _,k in events),3)
