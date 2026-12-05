import unittest

from notes import shout


class TestShout(unittest.TestCase):
    def test_shout(self):
        self.assertEqual(shout("hey"), "HEY!")


if __name__ == "__main__":
    unittest.main()
