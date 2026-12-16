import unittest
from generate import prompts, SETTINGS
class PromptTests(unittest.TestCase):
    def test_four_independent_edits(self):
        for gender in ("male","female"):
            for concept in SETTINGS["concepts"]:
                p=prompts({"gender":gender,"concept":concept})
                self.assertEqual(len(p),4)
                self.assertEqual(len(set(p)),4)
                self.assertTrue(all("supplied original reference" in x for x in p))
    def test_student_adult(self):
        self.assertTrue(all("adult university student" in x for x in prompts({"gender":"male","concept":"student"})[1:]))
if __name__=="__main__":
    unittest.main()
