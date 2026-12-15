from forecast.grade_sensitivity import numeric_equal


def test_numeric_equal_treats_trailing_zero_as_equal():
    assert numeric_equal("42.5", "42.50") is True
    assert numeric_equal("178.8", "178.80") is True
    assert numeric_equal(" 42.50 ", "42.5") is True


def test_numeric_equal_rejects_different_or_nonnumeric_values():
    assert numeric_equal("42.5", "42.51") is False
    assert numeric_equal("Q2", "Q2") is False
    assert numeric_equal("nan", "nan") is False
