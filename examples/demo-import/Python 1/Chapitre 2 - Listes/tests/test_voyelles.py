import unittest
from voyelles import compter_voyelles

class TestVoyelles(unittest.TestCase):
    def test_mot(self):
        self.assertEqual(compter_voyelles("bonjour"), 3)

    def test_vide(self):
        self.assertEqual(compter_voyelles(""), 0)

    def test_type(self):
        with self.assertRaises(TypeError):
            compter_voyelles(42)
