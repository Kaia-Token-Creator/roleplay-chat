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

    def test_profile_typewriter_and_cover(self):
        pic=Image.new("RGB",(render.W,render.H),"#293845")
        def pixels(name):
            m=dict(idol="Minju",group_name="ILLIT",korean_name=name,
                   birth_date="2004-05-11",features=[],concept="office worker")
            page=render.profile_pages(m)[0]
            self.assertIn("Korean name: "+name,page)
            def row(n):
                return render.profile_frame(pic,page,n,1,1).crop((88,1340,980,1405)).tobytes()
            with patch.object(render,"question_overlay"):
                top=render.cover(m,pic).crop((38,275,1042,540)).tobytes()
            return row(page.index(name)),row(len(page)),top
        a,b=pixels("민주"),pixels("원희")
        self.assertEqual(a[0],b[0])
        self.assertNotEqual(a[1],b[1])
        self.assertNotEqual(a[2],b[2])
