import unittest
from generate import prompts, SETTINGS, retry_worker_image
from worker_image import RetryableImageError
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
    def test_retry_only_failed_image(self):
        calls=[]
        def image():
            calls.append(1)
            if len(calls)<3:raise RetryableImageError("temporary")
            return b"ok"
        self.assertEqual(retry_worker_image(image,RetryableImageError,sleep=lambda _:None),b"ok")
        self.assertEqual(len(calls),3)
    def test_retry_cap_and_permanent_failure(self):
        calls=[]
        def image():
            calls.append(1)
            raise RetryableImageError("temporary")
        with self.assertRaises(RetryableImageError):retry_worker_image(image,RetryableImageError,sleep=lambda _:None)
        self.assertEqual(len(calls),3)
        calls.clear()
        def permanent():
            calls.append(1)
            raise ValueError("permanent")
        with self.assertRaises(ValueError):retry_worker_image(permanent,RetryableImageError,sleep=lambda _:None)
        self.assertEqual(len(calls),1)
if __name__=="__main__":
    unittest.main()
