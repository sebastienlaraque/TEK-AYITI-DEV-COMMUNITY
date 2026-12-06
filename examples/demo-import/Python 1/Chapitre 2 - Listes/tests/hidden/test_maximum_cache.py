from listes import plus_grand

def test_positifs():
    assert plus_grand([3, 9, 4]) == 9

def test_negatifs():
    assert plus_grand([-8, -2, -5]) == -2
