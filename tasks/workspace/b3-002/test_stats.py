from stats import average


def test_average_basic():
    assert average([2, 4, 6]) == 4.0
    assert average([0, 0]) == 0.0


def test_average_empty():
    assert average([]) == 0.0
