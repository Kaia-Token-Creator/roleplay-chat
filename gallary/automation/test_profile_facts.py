import unittest
from profile_facts import extract,usable
class ProfileFactsTests(unittest.TestCase):
    def test_distinctive_facts_and_sources(self):
        source="https://en.wikipedia.org/wiki/Fixture"
        text="Fixture is a South Korean singer. Fixture secretly auditioned for her agency in 2010. She became the first member of her group to debut solo. Fixture won Best Female Artist at the 2022 MAMA Awards."
        facts=extract(text,"Fixture",source)
        self.assertEqual(len(facts),3)
        self.assertTrue(all(f["source"]==source and f["evidence"] for f in facts))
    def test_generic_and_rumor_exclusion(self):
        self.assertFalse(usable("Group listed in Wikidata: Twice"))
        self.assertFalse(usable("K-pop performer"))
        self.assertEqual(extract("Fixture is a South Korean singer. She was allegedly dating a singer.","Fixture","fixture"),[])
