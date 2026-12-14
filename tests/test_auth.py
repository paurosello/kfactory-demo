import unittest

from app.auth import write_allowed


class AuthTest(unittest.TestCase):
    def test_matching_key(self):
        self.assertTrue(write_allowed("s3cret", "s3cret"))

    def test_refusals(self):
        for presented, configured in [("x", "s3cret"), (None, "s3cret"), ("", ""), ("x", None), (None, None)]:
            with self.subTest(presented=presented, configured=configured):
                self.assertFalse(write_allowed(presented, configured))


if __name__ == "__main__":
    unittest.main()
