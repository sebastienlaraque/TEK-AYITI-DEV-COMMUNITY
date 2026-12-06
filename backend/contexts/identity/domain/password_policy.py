"""Politique de mot de passe reprise de l'ancien projet (12 caractères, mots courants, proximité nom/e-mail)."""

import difflib
import re

MIN_LENGTH = 12
MAX_LENGTH = 200

COMMON_PASSWORDS = frozenset({
    "password", "motdepasse", "azerty", "azertyuiop", "qwerty", "qwertyuiop", "123456789", "1234567890",
    "iloveyou", "welcome", "admin", "administrator", "letmein", "monkey", "dragon", "football", "soccer",
    "abc123", "passw0rd", "p@ssw0rd", "bonjour", "bonjour123", "soleil", "ayiti", "haiti", "ayitiayiti",
    "tekayiti", "python", "python123", "pythonpython", "changeme", "changemoi", "secret", "master",
    "azerty123", "qwerty123", "student", "etudiant", "enseignant", "professeur", "teacher", "mentor",
    "universite", "university", "login", "default", "test", "testtest", "motdepasse123", "mypassword",
    "trustno1", "superman", "batman", "princess", "sunshine", "shadow", "freedom", "whatever", "computer",
    "internet", "samsung", "google", "facebook", "whatsapp", "motdepasse1", "000000000000", "111111111111",
    "123456789012", "abcdefghijkl", "aaaaaaaaaaaa", "azertyazerty", "qwertyqwerty",
})


def password_problems(password: str, *, full_name: str = "", email: str = "") -> list[str]:
    problems: list[str] = []
    if len(password) < MIN_LENGTH:
        problems.append(f"Le mot de passe doit contenir au moins {MIN_LENGTH} caractères.")
    if len(password) > MAX_LENGTH:
        problems.append(f"Le mot de passe est trop long ({MAX_LENGTH} caractères maximum).")
    low = password.lower()
    letters = re.sub(r"[^a-z]", "", low)
    contains_common = any(len(c) >= 6 and c in low and len(letters) - len(c) <= 4 for c in COMMON_PASSWORDS)
    if low in COMMON_PASSWORDS or letters in COMMON_PASSWORDS or contains_common:
        problems.append("Ce mot de passe est trop courant.")
    elif len(set(low)) <= 3:
        problems.append("Ce mot de passe est trop répétitif.")
    local = email.split("@")[0].lower() if email else ""
    tokens = {t for t in re.split(r"[^a-z0-9]+", f"{full_name} {local}".lower()) if len(t) >= 3}
    if any(t in low for t in tokens) or (
        len(local) >= 4 and difflib.SequenceMatcher(None, low, local).ratio() >= 0.8
    ):
        problems.append("Le mot de passe est trop proche de votre nom ou de votre e-mail.")
    return problems
