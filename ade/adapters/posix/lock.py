"""The exclusive lock of an open file, held until its descriptor closes: what a backend claims the runtime folder with
(`adapters/control_file.claim`). The module `fcntl` is not on every host: this one is imported inside the claim, so that
a client reads the control file everywhere."""
from __future__ import annotations

import fcntl                                                                 # the lock


def exclusive(fd: int) -> None:
    """Take the lock on the file open at `fd`, never waiting: `BlockingIOError` when another process holds it."""
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)                           # the whole file; freed with the descriptor
