import math
import pytest
from geometry import rect_area, rect_perimeter, circle_area


def test_rect():
    assert rect_area(3, 4) == 12
    assert rect_perimeter(3, 4) == 14


def test_circle():
    assert circle_area(2) == pytest.approx(math.pi * 4)
