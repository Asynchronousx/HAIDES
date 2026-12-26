"""One backend per person on the third host: one byte of `<runtime>/ade.lock`, locked for the backend's life
(https://docs.python.org/3.14/library/msvcrt.html#msvcrt.locking).

The byte is the claim, not the file: an open file cannot be removed there, so the file stays when a backend ends and
says nothing by itself. The system lets the lock go when its process ends, however it ends; a clean end lets it go
first, since the system may take a moment
(https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-lockfile). No child inherits the descriptor
(https://docs.python.org/3.14/library/os.html#inheritance-of-file-descriptors), so a session's shell never holds the
claim on.

The claim is also where the app's own folder is looked at: nothing with the control file's token is written before it.
"""
from __future__ import annotations

import errno                                                                 # a byte that is locked already
import os                                                                    # the lock file's descriptor

from ade.adapters.control_file import FILE_MODE, LOCK_NAME, Claim            # the first host's names; what is given
from ade.adapters.env import Env                                             # where the runtime folder is
from ade.adapters.windows import access_list                                 # who may read that folder

FOLDER_MODE = 0o700                                                          # Python gives such a folder a private list
BYTES = 1                                                                    # as much as is locked: the first byte


class WinClaim(Claim):
    """The runtime folder claimed by one backend: its lock file, open and one byte of it locked, until `release`."""

    def release(self) -> None:
        """Let the claim go; the file stays. Twice is harmless."""
        if self._fd < 0:                                                     # released already
            return                                                           # nothing more
        try:
            _lock(self._fd, "LK_UNLCK")                                      # at once, for a start that waits for it
        finally:
            os.close(self._fd)                                               # whatever happened: the lock goes with it
            self._fd = -1                                                    # released


def claim(env: Env) -> Claim | None:
    """Claim the folder of `env.app_dirs().runtime` (made when missing): a `Claim` while no other backend holds it, None
    when one does. Refused by name when another account can read the folder (`access_list.keep_private`); raises the
    system's `OSError` when the folder cannot be made or the file opened."""
    folder = env.app_dirs().runtime                                          # resolved at each call
    folder.mkdir(parents=True, exist_ok=True, mode=FOLDER_MODE)              # the app's own folder
    access_list.keep_private(str(folder))                                    # before anything is written in it
    path = folder / LOCK_NAME                                                # beside the control file
    fd = os.open(path, os.O_RDWR | os.O_CREAT, FILE_MODE)                    # another start opens it too, and is told
    try:
        _lock(fd, "LK_NBLCK")                                                # never waits
    except OSError as error:                                                 # not locked
        os.close(fd)                                                         # nothing kept
        if error.errno == errno.EACCES:                                      # the byte is another backend's
            return None                                                      # said by the launcher
        raise                                                                # another failure, as raised
    return WinClaim(fd, path)                                                # held for the backend's life


def _lock(fd: int, how: str) -> None:
    """The first byte of the file open at `fd`, locked or let go (`how`: the name of a mode of `msvcrt.locking`)."""
    import msvcrt                                                            # here: only that system has it
    os.lseek(fd, 0, os.SEEK_SET)                                             # the same byte for everybody
    msvcrt.locking(fd, getattr(msvcrt, how), BYTES)                          # raises when it cannot
