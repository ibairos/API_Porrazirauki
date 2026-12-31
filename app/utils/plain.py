import unicodedata

# Letters that aren't a plain letter plus an accent.
SPECIAL_LETTERS = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ð": "d", "ı": "i",
                                 "ß": "ss", "æ": "ae", "œ": "oe", "þ": "th"})


def plain(text: str) -> str:
    """The text in lower case and without accents, to compare or sort it as people do."""
    letters = unicodedata.normalize("NFKD", text.lower().translate(SPECIAL_LETTERS))
    return "".join(letter for letter in letters if not unicodedata.combining(letter))
