from math_utils import is_even


def test_even():
    assert is_even(4) is True
    assert is_even(3) is False
    assert is_even(0) is True
