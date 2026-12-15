from binary_utils import count_ones


def test_count_ones():
    assert count_ones(0) == 0
    assert count_ones(1) == 1
    assert count_ones(7) == 3
    assert count_ones(8) == 1
