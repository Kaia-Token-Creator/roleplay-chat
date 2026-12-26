import unittest
from unittest.mock import patch
from PIL import Image
from international_trends import stage_name,weight
from render import cover, W,H
class TrendCoverTests(unittest.TestCase):
    def test_nayeon_public_name(self):
        self.assertEqual(stage_name({}, "https://en.wikipedia.org/wiki/Nayeon","Im Nayeon")[0],"Nayeon")
        e={"claims":{"P742":[{"mainsnak":{"datavalue":{"value":{"language":"en","text":"Nayeon"}}}}]}}
        self.assertEqual(stage_name(e,"https://en.wikipedia.org/wiki/Nayeon","Im Nayeon")[0],"Nayeon")
    def test_rising_group_priority(self):
        old={"group_rank":1,"group_growth_7d":0,"group_start_year":2015,"trend_date":"2026-12-16"}
        new={"group_rank":12,"group_growth_7d":1.5,"group_start_year":2025,"trend_date":"2026-12-16","overseas_chart_scores":{"us":.8,"jp":.9}}
        self.assertGreater(weight(new),weight(old))
    def test_cover_preserves_background(self):
        pic=Image.new("RGB",(W,H),(13,55,101));pic.putpixel((25,650),(255,0,0))
        m={"id":"fixture","idol":"Nayeon","group_name":"TWICE","gender":"female","concept":"gender swap"}
        with patch("render.face_box",return_value=(400,500,240,240)):
            out=cover(m,pic)
        self.assertEqual(out.getpixel((25,650)),(255,0,0))
        self.assertEqual(out.getpixel((900,700)),pic.getpixel((900,700)))
        self.assertNotEqual(out.crop((400,500,640,740)).tobytes(),pic.crop((400,500,640,740)).tobytes())
