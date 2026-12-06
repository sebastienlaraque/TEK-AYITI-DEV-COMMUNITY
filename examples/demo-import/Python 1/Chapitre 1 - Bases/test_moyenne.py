from exercice import moyenne
import pytest

def test_moyenne_simple():
    assert moyenne([10, 20, 30]) == 20

def test_liste_vide():
    with pytest.raises(ValueError):
        moyenne([])
