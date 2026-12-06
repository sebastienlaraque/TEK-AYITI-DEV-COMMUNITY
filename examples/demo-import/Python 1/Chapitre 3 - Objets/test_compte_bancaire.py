import unittest
from banque import Compte

class TestCompte(unittest.TestCase):
    def setUp(self):
        self.compte = Compte(100)

    def test_depot(self):
        self.compte.deposer(50)
        self.assertEqual(self.compte.solde, 150)

    def test_retrait_trop_grand(self):
        with self.assertRaisesRegex(ValueError, "solde insuffisant"):
            self.compte.retirer(500)
