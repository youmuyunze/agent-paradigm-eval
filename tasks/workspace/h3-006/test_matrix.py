from matrix import transpose, multiply


def test_transpose():
    assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]


def test_multiply_rect():
    a = [[1, 2, 3], [4, 5, 6]]
    b = [[1, 0, 1, 2], [0, 1, 0, 1], [1, 0, 0, 1]]
    assert multiply(a, b) == [[4, 2, 1, 7], [10, 5, 4, 19]]
