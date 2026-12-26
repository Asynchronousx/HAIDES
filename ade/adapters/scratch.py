"""An empty folder for a program that is tried (`haides --check-cli`): among the system's temporary files, and never in
a folder of the app or of the person. One of the modules that write files (guard: `tests/guard/rules_outside.py`).
"""
from __future__ import annotations

import os                                                                    # its end
import tempfile                                                              # where such folders go, and a free name

PREFIX = "haides-check-"                                                     # how a person knows it again


def made() -> str:
    """A new empty folder, open to nobody else (mode 0700). Raises `OSError` where none can be made."""
    return tempfile.mkdtemp(prefix=PREFIX)


def removed(folder: str) -> bool:
    """`folder` taken away when it is still empty. One that holds something stays, whatever it is: a program that was
    tried has put it there, and may go on with it."""
    try:
        os.rmdir(folder)                                                     # refuses one that holds anything
    except OSError:                                                          # it does, or it is gone already
        return False
    return True
