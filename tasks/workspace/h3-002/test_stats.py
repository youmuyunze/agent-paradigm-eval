import pytest
from stats import mean, median, variance_population, mode


def test_median_even():
    assert median([1, 2, 3, 4]) == 2.5


def test_variance():
    assert variance_population([1, 2, 3]) == pytest.approx(2 / 3)


def test_others():
    assert mean([2, 4, 6]) == 4
    assert mode([1, 2, 2, 3]) == 2
