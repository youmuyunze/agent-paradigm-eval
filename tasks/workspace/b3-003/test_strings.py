from strings import count_vowels


def test_count_vowels_lower():
    assert count_vowels("hello") == 2
    assert count_vowels("xyz") == 0


def test_count_vowels_upper():
    assert count_vowels("AEIOU") == 5
