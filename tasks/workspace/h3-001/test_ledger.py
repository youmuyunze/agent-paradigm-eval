import pytest
from ledger import discounted_total


def test_discount_basic():
    assert discounted_total([100, 50], 0.1) == pytest.approx(135.0)


def test_discount_empty():
    assert discounted_total([], 0.2) == 0.0


def test_discount_invalid():
    with pytest.raises(ValueError):
        discounted_total([10], 1.5)
