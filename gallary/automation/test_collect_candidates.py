import datetime as dt
import unittest
from collect_candidates import normalize,view_url

def row(birth="2000-01-01T00:00:00Z"):
    return {k:{"value":v} for k,v in {"person":"http://www.wikidata.org/entity/Q123","group":"http://www.wikidata.org/entity/Q456","personLabel":"Fixture","groupLabel":"Fixture group","birth":birth,"sex":"http://www.wikidata.org/entity/Q6581097","article":"https://en.wikipedia.org/wiki/Fixture","groupArticle":"https://en.wikipedia.org/wiki/Fixture_group","image":"http://commons.wikimedia.org/wiki/Special:FilePath/Fixture%20Photo.jpg"}.items()}

class CandidateTests(unittest.TestCase):
    def test_candidate_never_approved(self):
        c=normalize(row(),dt.date(2026,12,16))
        self.assertEqual(c["id"],"Q123")
        self.assertFalse(c["active"]);self.assertFalse(c["reference_approved"]);self.assertFalse(c["distribution_approved"])
        self.assertIn("Fixture_Photo.jpg",c["commons_file"])
    def test_no_age_cutoff(self):
        self.assertIsNotNone(normalize(row("2011-12-17T00:00:00Z"),dt.date(2026,12,16)))
        self.assertIsNone(normalize(row("2027-01-01T00:00:00Z"),dt.date(2026,12,16)))
    def test_view_dates(self):
        self.assertTrue(view_url("https://en.wikipedia.org/wiki/Fixture_group",dt.date(2026,12,16)).endswith("/20261115/20261214"))
