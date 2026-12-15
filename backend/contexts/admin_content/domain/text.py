"""Outils de texte communs au générateur et à l'importeur."""

import unicodedata


def plain(s: str) -> str:
    """Minuscules sans accents (pour comparer des noms de fichiers ou des mots-clés)."""
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
