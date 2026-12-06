from calculator import calculate_total

def test_simple():
    assert calculate_total(100, 2) == 200

def test_quantite_nulle():
    assert calculate_total(15, 0) == 0
