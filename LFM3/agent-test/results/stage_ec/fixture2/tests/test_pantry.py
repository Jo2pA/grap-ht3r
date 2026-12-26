import os
import unittest

from pantry import store
from pantry.util import normalize_unit, parse_qty

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Basic(unittest.TestCase):
    def setUp(self):
        self.items = store.load(os.path.join(HERE, "items.json"))

    def test_load(self):
        self.assertEqual(len(self.items), 4)
        self.assertEqual(self.items[3].unit, "g")

    def test_units(self):
        self.assertEqual(normalize_unit("Grams"), "g")

    def test_qty(self):
        self.assertEqual(parse_qty("1.5"), 1.5)
