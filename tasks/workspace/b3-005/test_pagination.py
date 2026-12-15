from pagination import page_count


def test_exact_division():
    assert page_count(10, 5) == 2


def test_partial_page():
    assert page_count(11, 5) == 3
    assert page_count(1, 5) == 1


def test_empty():
    assert page_count(0, 5) == 0
