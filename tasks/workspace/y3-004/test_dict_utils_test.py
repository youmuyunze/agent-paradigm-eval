from dict_utils import invert_dict


def test_invert_dict():
    assert invert_dict({"a": 1, "b": 1, "c": 2}) == {1: ["a", "b"], 2: ["c"]}
