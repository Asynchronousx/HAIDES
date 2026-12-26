"""Whether a session runs an older program than the one installed: the words the key menu's `restart to update`
entry stands on. Pure: two program paths in (as the disk wrote them, or None), the words out; no disk, no process.

A program's version is the last component of its path (Claude Code installs each version as a file named by it,
`…/claude/versions/2.1.347`), a trailing ` (deleted)` dropped (the link of a process whose file was removed since),
when that component is two to four whole numbers joined by dots; any other path has none. What cannot be judged is
said nothing of: a path with no version, an absent one, an equal or a newer version all give the empty text.
"""
from __future__ import annotations

import re                                                                    # the version's shape
from pathlib import PurePosixPath                                            # a path's last component, lexically

DELETED = " (deleted)"                                                       # how a process's link names a removed file
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){1,3}")                             # two to four whole numbers, dots between
PARTS = 4                                                                    # a version's most numbers: the padding


def _named(program: str | None) -> str | None:
    """The version a program's path writes (`2.1.346`): its last component, ` (deleted)` dropped, when it has the
    version's shape; else None."""
    if not program:                                                          # unread, or empty
        return None                                                          # nothing to judge
    path = program[:-len(DELETED)] if program.endswith(DELETED) else program  # a removed file: its old name
    name = PurePosixPath(path).name                                          # the last component
    return name if VERSION.fullmatch(name) else None                         # `node`, `cli.js`, `claude`: none


def version_of(program: str | None) -> tuple[int, ...] | None:
    """The version a program's path names, as numbers padded to four (so that 2.1 and 2.1.0 are equal), or None."""
    name = _named(program)                                                   # as written, or None
    if name is None:                                                         # no version
        return None                                                          # nothing to compare
    numbers = tuple(int(part) for part in name.split("."))                   # by numbers, never as text
    return numbers + (0,) * (PARTS - len(numbers))                           # padded: the same length both sides


def behind(running: str | None, installed: str | None, label: str) -> str:
    """`runs <label> <a>; <b> is installed` (`label`: the CLI's name) when both paths name a version and the running one
    is lower by numbers (2.1.99 is lower than 2.1.100); else the empty text. Each version is written as its path writes
    it."""
    old, new = version_of(running), version_of(installed)                    # each side's numbers, or None
    if old is None or new is None or not old < new:                         # unreadable, absent, equal or newer
        return ""                                                            # said nothing of
    return f"runs {label} {_named(running)}; {_named(installed)} is installed"  # the words, as both are written
