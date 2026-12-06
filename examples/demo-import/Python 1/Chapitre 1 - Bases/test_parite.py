import pytest
from parite import est_pair

@pytest.mark.parametrize("n, attendu", [(4, True), (7, False), (0, True), (-2, True)])
def test_est_pair(n, attendu):
    assert est_pair(n) == attendu
