from matrix_utils import diag_sum


def test_diag_sum():
    assert diag_sum([[1, 2], [3, 4]]) == 5
    assert diag_sum([[1, 2, 3], [4, 5, 6], [7, 8, 9]]) == 15
