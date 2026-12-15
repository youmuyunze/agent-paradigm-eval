from list_utils import second_largest


def test_second_largest():
    assert second_largest([4, 1, 7, 7]) == 4
    assert second_largest([2, 5]) == 2
