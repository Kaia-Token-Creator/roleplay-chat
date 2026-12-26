import unittest
from episode_seo import description,youtube_tags,hashtags,URL
class SeoTests(unittest.TestCase):
    def test_description(self):
        m={"idol":"Nayeon","group_name":"TWICE","concept":"gender swap","title":"TWICE Nayeon What If","features":["First solo member"],"source_credit":"Fixture Author","source_url":"https://commons.wikimedia.org/wiki/File:Fixture.jpg","source_license":"CC BY 4.0"}
        for instagram in (False,True):
            d=description(m,instagram)
            self.assertIn(URL,d)
            self.assertIn("영상속사진 다운로드는 프로필 링크를 눌러주세요",d)
            self.assertIn("Nayeon AI fan art",d)
            self.assertIn("First solo member",d)
            self.assertIn("Fixture Author",d)
            self.assertIn("#TWICE",d)
            self.assertLessEqual(len(d.encode()),2100 if instagram else 4800)
        self.assertLessEqual(len(hashtags(m,True).split()),5)
        self.assertLessEqual(sum(len(x)+3 for x in youtube_tags(m)),450)
