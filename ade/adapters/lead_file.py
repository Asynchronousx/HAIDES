"""`lead.json`: that a session led the others when the app ended, so that the next start says so once. And `stopped.json`:
the sessions that the person stopped by hand, so that none is woken after the next start without asking them. One of
the modules that write files (guard). `{"version": 1, "session": <its key>, "since": <seconds>}` and `{"version": 1,
"sessions": [<their keys>]}`; no order and no word of one. And `lead-any.json`, `{"version": 1}`: the person pressed «any,
one at a time» in Settings; a line in `settings.json` alone never lets any session lead (`usecases/settings`).
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is

LEAD_FILE, LEAD_VERSION = "lead.json", 1                                     # under the data folder; its shape
STOPPED_FILE = "stopped.json"
ANY_FILE = "lead-any.json"
_BOUND, _BOUND_MANY = 4096, 262144                                           # bytes of the one, of the other


def _take(path: Path) -> tuple[str, float] | None:
    """Read it and remove it, in a worker thread."""
    try:
        with path.open("rb") as handle:
            data = json.loads(handle.read(_BOUND).decode("utf-8"))
        path.unlink()                                                        # said once
        session, since = data["session"], data["since"]
        return (session, float(since)) if isinstance(session, str) and type(since) in (int, float) else None
    except (OSError, ValueError, KeyError, TypeError):                       # none, damaged: nothing is said
        return None


def _stopped(path: Path) -> tuple[str, ...]:
    """Read the other, in a worker thread; it stays."""
    try:
        with path.open("rb") as handle:
            keys = json.loads(handle.read(_BOUND_MANY).decode("utf-8"))["sessions"]
        return tuple(key for key in keys if isinstance(key, str)) if isinstance(keys, list) else ()
    except (OSError, ValueError, KeyError, TypeError):                       # none, damaged: none is known
        return ()


def _write(path: Path, text: str) -> None:
    """The write itself, in a worker thread: whole, to a temporary name beside it (mode 0600), then moved over `path`."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)               # the app's own folder
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:                 # closed whatever happens
            handle.write(text)                                               # the whole content
            handle.flush()                                                   # out of Python's buffer
            os.fsync(handle.fileno())                                        # onto the disk
        moved(temporary, path)                                               # atomic on one file system
    except BaseException:                                                    # anything went wrong
        try:
            os.unlink(temporary)                                             # no temporary file is left behind
        except FileNotFoundError:                                            # already moved or gone
            pass                                                             # nothing to remove
        raise                                                                # the cause, as raised


class LeadFile:
    """Written when a leading begins, removed when a person or its session ends it."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call."""
        self._env = env
        self._writing = asyncio.Lock()                                       # the last word is the one that stays

    async def take(self) -> tuple[str, float] | None:
        """The session that led when the app ended, and since when; the file is gone after it."""
        return await asyncio.to_thread(_take, self._path())

    async def write(self, session: str, since: float) -> None:
        """Keep who leads. An error of the disk is no reason not to lead: nothing is said at the next start then."""
        text = json.dumps({"version": LEAD_VERSION, "session": session, "since": since}) + "\n"
        try:
            await asyncio.to_thread(_write, self._path(), text)
        except OSError:
            return

    async def stopped(self) -> tuple[str, ...]:
        """The sessions that the person had stopped when the app ended."""
        return await asyncio.to_thread(_stopped, self._stopped_path())

    async def keep_stopped(self, keys: tuple[str, ...]) -> None:
        """Keep them. An error of the disk stops nothing: they are known until the app ends."""
        text = json.dumps({"version": LEAD_VERSION, "sessions": list(keys)}) + "\n"
        async with self._writing:
            try:
                await asyncio.to_thread(_write, self._stopped_path(), text)
            except OSError:
                return

    async def forget(self) -> None:
        """Nobody leads."""
        try:
            await asyncio.to_thread(self._path().unlink, True)               # missing is fine
        except OSError:
            return

    def pressed(self) -> bool:
        """Whether the person's press for any session is kept. Small and synchronous, as the settings are."""
        return self._any_path().is_file()

    def keep_press(self, there: bool) -> None:
        """Keep it, or take it away."""
        if there:
            _write(self._any_path(), json.dumps({"version": LEAD_VERSION}) + "\n")
        else:
            self._any_path().unlink(missing_ok=True)

    def _any_path(self) -> Path:
        """`<data folder>/lead-any.json`."""
        return self._env.app_dirs().data / ANY_FILE

    def _stopped_path(self) -> Path:
        """`<data folder>/stopped.json`."""
        return self._env.app_dirs().data / STOPPED_FILE

    def _path(self) -> Path:
        """`<data folder>/lead.json`."""
        return self._env.app_dirs().data / LEAD_FILE
