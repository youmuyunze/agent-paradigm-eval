from math_utils import sum_even


def test_sum_even():
    assert sum_even([1, 2, 3, 4]) == 6
    assert sum_even([]) == 0
    assert sum_even([1, 3]) == 0
