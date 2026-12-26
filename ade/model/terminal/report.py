"""What a report is made of, the same in OSC 7501 and OSC 7577 («Syntax» of both, «Keys» of the second): pairs of a key
and a value, and free texts written in base64. What a reader does with a pair or a text that is not one is its own rule:
the first protocol skips the pair, the second refuses the report.
"""
from __future__ import annotations

import base64                                                                # a free text
import re                                                                    # the grammar

KEY = re.compile(r"[a-z]+")                                                  # a key's letters
_VALUE = re.compile(r"[A-Za-z0-9_.,+/=-]*")                                  # a value's: no `:` and no `;`
_BASE64 = re.compile(r"(?:[A-Za-z0-9+/]{4})*+(?:[A-Za-z0-9+/]{2}(?:==)?|[A-Za-z0-9+/]{3}=?)?")  # padded or not, never
#                                                                              in part
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")                               # what no text may hold


def well_formed(key: str, equals: str, value: str) -> bool:
    """Whether a pair, cut at its first `=`, is one."""
    return bool(equals and KEY.fullmatch(key) and _VALUE.fullmatch(value))   # all three


def words(value: str) -> str | None:
    """The free text that a value holds; None when it is not base64 of UTF-8, or holds a control character. It is the
    program's own text: `safe_text` stands between it and a page."""
    if not _BASE64.fullmatch(value):                                         # the standard alphabet, whole groups
        return None
    try:
        text = base64.b64decode(value + "=" * (-len(value) % 4)).decode("utf-8")  # the padding is optional
    except UnicodeDecodeError:                                               # bytes that are no text
        return None
    return None if _CONTROL.search(text) else text                           # not even a tab or a line break
