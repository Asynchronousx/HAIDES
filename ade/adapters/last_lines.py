"""The end of a file that a CLI keeps of its own sessions and goes on writing (`model/cli_description.IdFile`). It is
read, and never written, locked or kept open.
"""
from __future__ import annotations

import asyncio                                                               # the disk, in a worker thread
import os                                                                    # the size of what was opened
import stat                                                                  # a regular file?
from pathlib import Path                                                     # the file

LONGEST = 256 * 1024                                                         # bytes: the last two thousand sessions


async def last_lines(folder: str, path: str) -> str | None:
    """The last whole lines of the file `path` in `folder`, `LONGEST` bytes at most. Empty where there is no such file:
    a CLI makes it with its first session. None where nobody can say: it cannot be read, or is no file."""
    return await asyncio.to_thread(_read, Path(folder, path)) if os.path.isabs(folder) else None  # off the loop


def _read(path: Path) -> str | None:
    """`last_lines`, in a worker thread."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):                          # a pipe would never end
            return None
        with open(path, "rb") as handle:                                     # read only
            start = max(0, os.fstat(handle.fileno()).st_size - LONGEST)      # as long as it is now
            handle.seek(max(0, start - 1))                                   # one byte before: does a line begin there?
            data = handle.read(LONGEST + 1)                                  # what comes later is for the next look
    except FileNotFoundError:                                                # none yet
        return ""
    except OSError:                                                          # no rights, a disk that is gone
        return None
    return (data.partition(b"\n")[2] if start else data).decode("utf-8", "replace")  # without half a line
