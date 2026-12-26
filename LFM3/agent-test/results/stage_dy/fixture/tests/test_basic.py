import os
import unittest

from shelf import store
from shelf.report import summary
from shelf.textutil import slugify

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Basic(unittest.TestCase):
    def setUp(self):
        self.books = store.load(os.path.join(HERE, "books.json"))

    def test_load(self):
        self.assertEqual(len(self.books), 4)
        self.assertEqual(self.books[2].author, "Octavia E. Butler")

    def test_slugify(self):
        self.assertEqual(slugify("Kindred"), "kindred")

    def test_summary(self):
        out = summary(self.books)
        self.assertTrue(out.startswith("4 books"))

    def test_find_by_author(self):
        self.assertEqual(len(store.find_by_author(self.books, "Ursula K. Le Guin")), 2)


if __name__ == "__main__":
    unittest.main()
