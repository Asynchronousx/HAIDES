"""The control file: the backend's address and the control token, written by the backend (mode 0600) and
read by the client. One of the three modules that write files (guard).

The file holds what a client needs and nothing else: `{address, token, pid}`. It is written whole (a temporary name
in the same folder, flushed, then moved over it), so a client never reads half of one. A file that does not parse,
or names anything but the loopback, reads as none: the client never sends its token where such a file points.

One backend per person: before it binds, a backend claims the runtime folder (`claim`), an
exclusive `flock` on `<runtime>/ade.lock` held for its life by a descriptor no child inherits. A second start finds it
held and starts nothing, so the backend started at login and a typed `ade` never both write the same state files.
"""
from __future__ import annotations

import errno                                                                 # a lock file that kept changing
import json                                                                  # the file's content
import os                                                                    # the pid, fsync, unlink
import re                                                                    # the loopback address
import tempfile                                                              # the temporary name beside the file
from dataclasses import dataclass                                            # what the file holds
from pathlib import Path                                                     # the file

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the runtime folder is

FILE_NAME = "control.json"                                                   # under `app_dirs().runtime`
LOCK_NAME = "ade.lock"                                                       # beside it: the claim
FILE_MODE = 0o600                                                            # the person alone
_FOLDER_MODE = 0o700                                                         # the folder, when this module makes it
_MAX_BYTES = 4096                                                            # a file larger than this is not ours
_ADDRESS = re.compile(r"http://127\.0\.0\.1:([0-9]{1,5})")                   # the one address a backend writes
_KEYS = frozenset({"address", "token", "pid"})                               # the whole content, nothing else
_CLAIM_TRIES = 3                                                             # a lock file removed under a start: again


@dataclass(frozen=True)
class ControlInfo:
    """What a client needs to reach the running backend."""
    address: str                                                             # `http://127.0.0.1:<port>`
    token: str                                                               # opens the command table only
    pid: int                                                                 # the backend's process: a dead one makes the file stale


class ControlFile:
    """One file, one backend per user."""

    def __init__(self, env: Env):
        """The folder is `env.app_dirs().runtime`, read at each call."""
        self._env = env                                                      # the runtime folder

    def write(self, address: str, token: str) -> None:
        """Write the file with the backend's own pid, mode `FILE_MODE`, its folder created when missing."""
        info = ControlInfo(address=address, token=token, pid=os.getpid())    # this process
        if _checked(_as_json(info)) != info:                                 # it would not read back
            raise ValueError("the control file holds a loopback address and a token")  # never the values
        path = self._path()                                                  # resolved at each call
        path.parent.mkdir(parents=True, exist_ok=True, mode=_FOLDER_MODE)    # the app's own folder
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # mode 0600
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:             # closed whatever happens
                json.dump(_as_json(info), handle)                            # the three values
                handle.flush()                                               # out of Python's buffer
                os.fsync(handle.fileno())                                    # onto the disk
            os.chmod(temporary, FILE_MODE)                                   # stated, whatever mkstemp gave
            moved(temporary, path)                                           # whole, on one file system
        except BaseException:                                                # anything went wrong
            _unlink(Path(temporary))                                         # no temporary file is left behind
            raise                                                            # the cause, as raised

    def remove(self) -> None:
        """Remove the file when the backend ends; a missing file is fine."""
        path = self._path()                                                  # resolved at each call
        info = _parsed(path)                                                 # what it holds now
        if info is not None and info.pid != os.getpid():                     # another backend wrote it since
            return                                                           # its file stays: it is still reachable
        _unlink(path)                                                        # ours, or no readable file

    def read(self) -> ControlInfo | None:
        """The file's content, or None when there is none or it does not parse. Whether its backend still runs
        is `cli.ade.find_backend`'s question."""
        return _parsed(self._path())                                         # checked, or None

    def _path(self) -> Path:
        """`<runtime>/control.json`."""
        return self._env.app_dirs().runtime / FILE_NAME                      # in the runtime folder


def _as_json(info: ControlInfo) -> dict[str, object]:
    """The file's content as JSON."""
    return {"address": info.address, "token": info.token, "pid": info.pid}   # nothing else


def _parsed(path: Path) -> ControlInfo | None:
    """The file at `path`, read and checked; None when it is missing, unreadable, too large or of another shape."""
    try:
        with path.open("rb") as handle:                                      # read only
            data = handle.read(_MAX_BYTES + 1)                               # bounded
    except OSError:                                                          # missing, a folder, not ours to read
        return None                                                          # no file
    if len(data) > _MAX_BYTES:                                               # not what a backend writes
        return None                                                          # no file
    try:
        return _checked(json.loads(data.decode("utf-8")))                    # the shape, checked
    except ValueError:                                                       # not UTF-8, not JSON
        return None                                                          # no file


def _checked(value: object) -> ControlInfo | None:
    """`value` as a `ControlInfo` when it is exactly `{address, token, pid}`: the loopback address on a real port,
    a non-empty token, a positive whole pid; else None."""
    if not isinstance(value, dict) or set(value) != _KEYS:                   # another shape, or more than a client needs
        return None                                                          # no file
    address, token, pid = value["address"], value["token"], value["pid"]     # the three values
    match = _ADDRESS.fullmatch(address) if isinstance(address, str) else None  # the loopback, nothing after the port
    if match is None or not 0 < int(match.group(1)) < 65536:                 # another host, or no such port
        return None                                                          # never followed
    if not isinstance(token, str) or not token:                              # no token
        return None                                                          # no file
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:        # `True` is an int in Python
        return None                                                          # no process
    return ControlInfo(address=address, token=token, pid=pid)                # as written


class Claim:
    """The runtime folder claimed by one backend: its lock file, open and locked, until `release`."""

    def __init__(self, fd: int, path: Path):
        """`fd` holds the exclusive lock on `path`."""
        self._fd, self._path = fd, path                                      # the descriptor; the file

    def release(self) -> None:
        """Remove the lock file while still holding it (a start that opened it meanwhile then finds another file and
        tries again), then let go; never another backend's file. Twice is harmless."""
        if self._fd < 0:                                                     # released already
            return                                                           # nothing more
        try:
            if _same_file(self._fd, self._path):                             # still this claim's file
                _unlink(self._path)                                          # the folder is left as it was
        finally:
            os.close(self._fd)                                               # the lock goes with it
            self._fd = -1                                                    # released


def claim(env: Env) -> Claim | None:
    """Claim `<runtime>/ade.lock` (the folder of `env.app_dirs().runtime`, made when missing): a `Claim` while no
    other backend holds it, None when one does. Raises the system's `OSError` when the folder cannot be made or the
    file opened. The descriptor is not inherited by a child (a pty, a helper): the claim ends with the backend."""
    from ade.adapters.posix import lock                                      # here: a client reads the file on every host
    path = env.app_dirs().runtime / LOCK_NAME                                # resolved at each call
    path.parent.mkdir(parents=True, exist_ok=True, mode=_FOLDER_MODE)        # the app's own folder
    for _ in range(_CLAIM_TRIES):                                            # a file removed under us: once more
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, FILE_MODE)  # the person's alone
        try:
            lock.exclusive(fd)                                               # never waits
        except BlockingIOError:                                              # another backend holds it
            os.close(fd)                                                     # nothing kept
            return None                                                      # said by the launcher
        except BaseException:                                                # anything else
            os.close(fd)                                                     # nothing kept
            raise                                                            # as raised
        if _same_file(fd, path):                                             # the file still at its name
            return Claim(fd, path)                                           # held for the backend's life
        os.close(fd)                                                         # a backend that ended removed it
    raise OSError(errno.EAGAIN, "the runtime folder's lock file kept changing", str(path))


def _same_file(fd: int, path: Path) -> bool:
    """True when `path` still names the file open at `fd`."""
    try:
        here, there = os.fstat(fd), os.stat(path)                            # the open file; the name's
    except FileNotFoundError:                                                # removed meanwhile
        return False                                                         # another file, or none
    return (here.st_dev, here.st_ino) == (there.st_dev, there.st_ino)        # one file


def _unlink(path: Path) -> None:
    """Remove `path`; a missing file is fine."""
    try:
        os.unlink(path)                                                      # gone
    except FileNotFoundError:                                                # already gone
        pass                                                                 # nothing to remove
