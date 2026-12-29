"""Synthetic fixtures only. No cloud calls, paid generation, or uploads."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shutil
import render
import narration as voice

class VoiceTests(unittest.TestCase):
    def test_timeline(self):
        v=render.SETTINGS["video"]
        m={"idol":"Wonhee (원희)","concept":"doctor"}
        lines=voice.cues(render.display_name(m),render.concept_phrase(m),v)
        self.assertEqual(lines[0][2],"Let's reimagine Won Hee as a doctor!")
        self.assertEqual([round(a,2) for a,b,c,d in lines],[.22,4.37,7.37,10.37,13.08])
        self.assertLess(lines[0][1],4)
        self.assertLess(lines[-1][1],18)
        self.assertTrue(all(b<=a2 for (_,b,_,_),(a2,_,_,_) in zip(lines,lines[1:])))

    def test_failure_keeps_original(self):
        with tempfile.TemporaryDirectory() as d:
            fx=Path(d)/"sound.wav"
            render.audio(fx,18,[(0,"chime")])
            before=fx.read_bytes()
            with patch.object(voice,"mix",side_effect=RuntimeError("fixture")):
                self.assertFalse(voice.add_voice(fx,"Artist","a doctor",render.SETTINGS["video"]))
            self.assertEqual(before,fx.read_bytes())

    @unittest.skipUnless(shutil.which("ffmpeg"),"ffmpeg required")
    def test_mix_and_duration(self):
        with tempfile.TemporaryDirectory() as d:
            fx=Path(d)/"sound.wav"
            render.audio(fx,18,[(0,"chime"),(1,"chime"),(1,"count"),(2,"count"),(3,"count"),
                                (4,"chime"),(7,"chime"),(10,"chime")])
            def fixture(phrase,path):
                render.audio(path,.75,[(0,"chime"),(.27,"chime")])
            before=voice.read_pcm(fx)
            with patch.object(voice,"synth",side_effect=fixture):
                self.assertTrue(voice.add_voice(fx,"Test","a doctor",render.SETTINGS["video"]))
            after=voice.read_pcm(fx)
            self.assertEqual(len(after),len(before))
            self.assertEqual(after[:4800],before[:4800])
            self.assertLess(max(map(abs,after)),32000)
            for a,b,_,_ in voice.cues("Test","a doctor",render.SETTINGS["video"]):
                sl=slice(round(a*voice.RATE),round(b*voice.RATE))
                self.assertNotEqual(before[sl],after[sl])
