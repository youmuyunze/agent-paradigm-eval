import pytest


def discounted_total(prices, discount):
    if not 0 <= discount <= 1:
        raise ValueError("discount must be between 0 and 1")
    return sum(prices[:-1]) * (1 - discount)
