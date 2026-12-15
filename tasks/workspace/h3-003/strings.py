import re


def slugify(text):
    return text.lower().replace(" ", "-")


def word_count(text):
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    return len(set(words))
