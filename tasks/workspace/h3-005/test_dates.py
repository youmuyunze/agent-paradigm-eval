from dates import is_leap_year, days_in_month


def test_leap_year():
    assert is_leap_year(2000) is True
    assert is_leap_year(1900) is False
    assert is_leap_year(2024) is True
    assert is_leap_year(2023) is False


def test_days_in_month():
    assert days_in_month(1900, 2) == 28
    assert days_in_month(2024, 2) == 29
