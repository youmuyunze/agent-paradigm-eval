from merge_utils import deep_merge


def test_deep_merge():
    a = {"x": {"a": 1, "b": 2}, "y": 3}
    b = {"x": {"b": 20, "c": 30}, "z": 4}
    out = deep_merge(a, b)
    assert out == {"x": {"a": 1, "b": 20, "c": 30}, "y": 3, "z": 4}
