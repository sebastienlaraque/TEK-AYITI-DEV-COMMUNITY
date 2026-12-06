"""Données de démonstration (idempotent) : un professeur, un étudiant, l'exercice de démo de l'ancien projet."""

from typing import Any

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from contexts.exercises.infrastructure import models as ex
from contexts.identity.domain.password_policy import password_problems
from contexts.identity.infrastructure.models import User

PUBLIC_TEST = '''from calculator import calculate_total


def test_prix_simple():
    assert calculate_total(100, 2) == 200, "calculate_total(100, 2) doit renvoyer 200"


def test_une_unite():
    assert calculate_total(50, 1) == 50, "calculate_total(50, 1) doit renvoyer 50"
'''

HIDDEN_TEST = '''import unittest
from calculator import calculate_total


class TestCachés(unittest.TestCase):
    def test_quantite_nulle(self):
        self.assertEqual(calculate_total(100, 0), 0)

    def test_prix_decimal(self):
        self.assertAlmostEqual(calculate_total(9.99, 3), 29.97, places=2)
'''

ACCOUNTS = [
    ("prof.demo@tekayiti.local", "Jean-Baptiste Pierre", "mentor"),
    ("etudiant.demo@tekayiti.local", "Fabienne Louis", "student"),
]


class Command(BaseCommand):
    help = "Crée les comptes et l'exercice de démonstration s'ils n'existent pas (mot de passe : DEMO_PASSWORD)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--reset-student", action="store_true",
                            help="Efface les soumissions et le brouillon de l'étudiant de démo (tests de bout en bout).")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        password = getattr(settings, "DEMO_PASSWORD", "")
        if not password or password_problems(password):
            raise CommandError("DEMO_PASSWORD absent ou trop faible dans backend/.env (12 caractères minimum).")
        users = {}
        for email, name, role in ACCOUNTS:
            user, created = User.objects.get_or_create(
                email=email, defaults={"full_name": name, "role": role, "password": make_password(password)})
            users[role] = user
            self.stdout.write(f"{'+' if created else '='} {role:8} {email}")
        exercise, created = ex.Exercise.objects.get_or_create(
            title="Calculer le prix total d'un achat", author=users["mentor"],
            defaults={
                "short_description": "Écrire calculate_total(price, quantity).",
                "instructions": ("Écrivez une fonction `calculate_total(price, quantity)` "
                                 "qui renvoie le prix total d'un achat.\n\n"
                                 "Exemple : `calculate_total(100, 2)` renvoie `200`."),
                "difficulty": "easy", "student_filename": "calculator.py", "max_attempts": 3, "status": "published",
                "starter_code": "def calculate_total(price, quantity):\n    # TODO : écrivez votre code ici\n    pass\n",
                "solution_code": "def calculate_total(price, quantity):\n    return price * quantity\n",
                "hints": ["Le total, c'est le prix multiplié par la quantité.", "Pensez à `return`."],
            },
        )
        if created:
            ex.TestFile.objects.create(exercise=exercise, name="Tests de base", content=PUBLIC_TEST, visibility="public",
                                       weight=1, teacher_message="Relisez la consigne : total = prix × quantité.")
            ex.TestFile.objects.create(exercise=exercise, name="Cas limites", content=HIDDEN_TEST, visibility="hidden",
                                       weight=2, teacher_message="Pensez aux quantités nulles et aux prix décimaux.")
        self.stdout.write(f"{'+' if created else '='} exercice  {exercise.title}")
        if options["reset_student"]:  # uniquement le compte étudiant de démo
            student = users["student"]
            deleted = ex.Submission.objects.filter(student=student).delete()[0]
            ex.Workspace.objects.filter(student=student).delete()
            self.stdout.write(f"~ étudiant de démo remis à zéro ({deleted} soumission(s) supprimée(s))")
        self.stdout.write(self.style.SUCCESS("Démo prête. Mot de passe des comptes : valeur de DEMO_PASSWORD (backend/.env)."))
