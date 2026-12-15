from sort_utils import top_k


def test_top_k():
    assert top_k([1, 3, 2, 5], 2) == [5, 3]
    assert top_k([4], 1) == [4]
