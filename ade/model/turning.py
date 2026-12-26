"""The signs that nobody sees and that turn the text after them round: in a name they would turn the line that names
it."""
from __future__ import annotations

TURNS = frozenset("\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
_NONE = dict.fromkeys(map(ord, TURNS))                                       # each of them, left out


def straight(text: str) -> str:
    """`text` without them."""
    return text if text.isascii() else text.translate(_NONE)
