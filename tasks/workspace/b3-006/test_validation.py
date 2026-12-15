from validation import is_valid_password


def test_short_rejected():
    assert not is_valid_password("abc123")


def test_needs_digit():
    assert not is_valid_password("abcdefgh")


def test_valid():
    assert is_valid_password("abc12345")
