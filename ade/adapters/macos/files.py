"""The second host's files: the first host's reader, and how the disk spells a folder.

A disk there mostly takes a name whatever the case of its letters, and an accented letter written as one character or
as two, and keeps the name as it was made: `/Users/me/Work` and `/users/me/work` are one folder and two texts. Git
stands in a folder and asks the system where it is, so it says the disk's own spelling; so does this one, of an open
folder (`F_GETPATH`, that system's `fcntl(2)`; https://docs.python.org/3.14/library/fcntl.html).

To open a folder is more than to look at its name: the system may ask the person first whether the app may read their
documents. So it is asked only of a folder in which something is read anyway (`adapters.git_place`), and `resolve` goes
on giving a path as it was asked for.
"""
from __future__ import annotations

import asyncio                                                               # the look, off the loop
import fcntl                                                                 # the one question
import os                                                                    # the folder, opened

from ade.adapters.fs_reader import FsReader                                  # the first host's reader

LONGEST = 1024                                                               # bytes of a path there, its end included


class MacFsReader(FsReader):
    """The disk, read-only."""

    async def spelled(self, path: str) -> str:
        """`path`, a folder whose links were followed, as the disk has it; as given when the system does not say: it is
        gone, or may not be opened."""
        return await asyncio.to_thread(_spelled, path)                       # off the loop


def _spelled(path: str) -> str:
    """The question itself, in a worker thread."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)                     # a folder, and nothing else
        try:
            said = fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(LONGEST))          # its path, and zeros
        finally:
            os.close(fd)                                                     # whatever came
    except OSError:                                                          # gone, no folder, refused
        return path                                                          # as given
    return os.fsdecode(said.partition(b"\0")[0])                             # up to its end
