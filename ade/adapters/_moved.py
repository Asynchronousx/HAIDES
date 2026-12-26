"""A written file moved over the old one, whole: `os.replace`, the last step of every file the app keeps.

On one host a file that another program holds open for a moment (a client reading it, an antivirus) refuses to be
replaced, with one of two numbers of its own
(https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-: 5 and 32): tried again for less than a
second there. An error of any other system carries no such number, and is raised at once, as it always was.
"""
from __future__ import annotations

import os                                                                    # the move
import threading                                                             # a pause between two tries

HELD = frozenset({5, 32})                                                    # not allowed for now; open elsewhere
PAUSES_S = (0.01, 0.02, 0.05, 0.1, 0.2, 0.4)                                 # between two tries: under 1 s in all


def moved(source: str | os.PathLike[str], target: str | os.PathLike[str]) -> None:
    """`source` moved over `target`, whole, on one file system. Raises the system's error as it came."""
    for pause in PAUSES_S:                                                   # one more try after each
        try:
            return os.replace(source, target)                                # done
        except PermissionError as error:                                     # held, or not ours to write
            if getattr(error, "winerror", None) not in HELD:                 # nothing a pause would change
                raise                                                        # as raised
        threading.Event().wait(pause)                                        # the other program goes on
    os.replace(source, target)                                               # the last one: its error is the answer
