import pytest
from pagination import total_pages, page_slice


def test_total_pages():
    assert total_pages(10, 3) == 4
    assert total_pages(9, 3) == 3
    assert total_pages(0, 3) == 0


def test_page_slice():
    assert page_slice(list(range(10)), 2, 3) == [3, 4, 5]
    assert page_slice(list(range(10)), 4, 3) == [9]
