from strings import slugify, word_count


def test_slugify():
    assert slugify(" Hello, World! ") == "hello-world"
    assert slugify("a  b") == "a-b"


def test_word_count():
    assert word_count("Hello, hello world!") == 3
    assert word_count("  ") == 0
