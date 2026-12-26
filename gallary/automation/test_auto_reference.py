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
