import unittest
from auto_reference import source_terms
class ReferenceTests(unittest.TestCase):
    def fixture(self,name,url,restrictions=""):
        return {"file_page":"https://commons.wikimedia.org/wiki/File:Test.jpg","reference_url":"https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Test.jpg/1200px-Test.jpg","license_metadata":{"LicenseShortName":name,"LicenseUrl":url,"Artist":"<a>Author</a>","Restrictions":restrictions}}
    def test_allowed(self):
        self.assertEqual(source_terms(self.fixture("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"))["credit"],"Author")
        self.assertIsNotNone(source_terms(self.fixture("CC0","https://creativecommons.org/publicdomain/zero/1.0/")))
    def test_skip_unclear_and_restricted(self):
        for name in ("CC BY-SA 4.0","CC BY-NC 4.0","CC BY-ND 4.0","Unknown"):
            self.assertIsNone(source_terms(self.fixture(name,"https://creativecommons.org/licenses/by/4.0/")))
        self.assertIsNone(source_terms(self.fixture("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/","Personality rights")))
        f=self.fixture("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/");f["reference_url"]="https://evil.example/photo.jpg"
        self.assertIsNone(source_terms(f))

    def test_missing_lead_is_pending(self):
        from collect_candidates import normalize
        from test_collect_candidates import row
        import datetime as dt
        r=row()
        r.pop("image")
        day=dt.date(2026,12,24)
        self.assertIsNone(normalize(r,day))
        candidate=normalize(r,day,allow_missing_photo=True)
        self.assertFalse(candidate["reference_approved"])
        self.assertEqual(candidate["commons_filename"],"")

    def test_secondary_portrait(self):
        from unittest.mock import patch
        from portrait_options import pics
        info=self.fixture("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/")
        page=dict(title="File:Sample 2026.jpg",imageinfo=[dict(width=800,height=1200,mime="image/jpeg",
            descriptionurl=info["file_page"],url=info["reference_url"],
            extmetadata={k:{"value":v} for k,v in info["license_metadata"].items()})])
        e={"claims":{"P373":[{"mainsnak":{"datavalue":{"value":"Sample (singer)"}}}]}}
        with patch("portrait_options.time.sleep"),patch("portrait_options.request_json",return_value={"query":{"pages":[page,dict(page,title="File:Other.jpg"),dict(page,title="File:Sample and Other.jpg")]}}):
            self.assertEqual([r["commons_filename"] for r in pics({"idol":"Sample"},e)],["Sample 2026.jpg"])
