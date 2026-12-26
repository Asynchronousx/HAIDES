"""The one module of the backend that names the system it runs on (guard: `tests/guard/rules_outside.py`): the
interpreter's own word, given as one of three names. Only `adapters/hosted` asks it, and gives every other module the
half it needs; a check forces the name there instead of reading it.

Any system that is neither the second host nor the third is the first: today's behaviour, on every other system, stays
the first host's.
"""
from __future__ import annotations

import sys                                                                   # the interpreter's word for the system

LINUX = "linux"                                                              # the first host, and every one not named
MACOS = "macos"                                                              # the second host
WINDOWS = "windows"                                                          # the third host
_WORDS = {"darwin": MACOS, "win32": WINDOWS}                                 # the interpreter's word for each of the two


def named(platform: str) -> str:
    """The host's name for the interpreter's word `platform`: `MACOS` for `darwin`, `WINDOWS` for `win32`, `LINUX` for
    every other text."""
    return _WORDS.get(platform, LINUX)                                       # one word each; any other is the first host


def host() -> str:
    """The host this process runs on, read at each call."""
    return named(sys.platform)                                               # read here and nowhere else
