import unittest

from textstat import count_chars, count_lines, count_words


class TestCounts(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(count_lines("a\nb\nc"), 3)
        self.assertEqual(count_lines(""), 0)

    def test_words(self):
        self.assertEqual(count_words("one two  three"), 3)
        self.assertEqual(count_words(""), 0)

    def test_chars(self):
        self.assertEqual(count_chars("abcd"), 4)


if __name__ == "__main__":
    unittest.main()
