"""The sessions the app has started of a described CLI, which lists none itself (`model/held/entry`): one file for each
source, `held-<source id>.json` in the app's data folder, `{"version": 1, "sessions": [...], "first": {...}}`. It is
what brings a session back after a restart, so a file that cannot be read is set aside under another name and never
written over. One of the modules that write files (guard: `tests/guard/rules_outside.py`, `WRITERS`).

`first` holds, by the app's own id, what a session that has not begun is started anew with (`model/held/first`), its
first prompt among it; there only while there is one. It stands beside `sessions` and not in it: an older build refuses
a session with a field it does not know, and passes over a word beside them.

Private to the person (mode 0600 in a folder of mode 0700) and written whole, as `ready_store` writes: a crash leaves
the old file or the new one. The disk is only touched in a worker thread.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from dataclasses import asdict, dataclass, replace                           # an entry as an object; what a read gives
from pathlib import Path                                                     # the file
from typing import Iterable                                                  # what is written

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is
from ade.model.held.entry import STOPPED, Entry                              # one session
from ade.model.held.first import First                                       # what one is started anew with
from ade.model.row import REPORTED_STATES, STATES                            # what one can say

VERSION = 1                                                                  # of the file's shape
_BOUND = 4 * 1024 * 1024                                                     # bytes: a thousand sessions are far less
_SIGNS = frozenset("0123456789abcdef")                                       # what the app's own id is made of
_TYPES = {"session": str, "folder": str, "started": int, "id": (str, type(None)), "name": str, "state": str,
          "kind": (str, type(None)), "at": (int, float), "begun": bool,      # an entry's fields, each with its type
          "open": bool}
_CHOSEN = {"model": str, "effort": str}                                      # those of a CLI that forgets them: there
                                                                             # only where something was chosen
_GIVEN = {"prompt": (str,), "model": (str, type(None)), "effort": (str, type(None)), "worktree": (bool,)}  # of a start


@dataclass(frozen=True)
class HeldRead:
    """What a read gives."""
    entries: tuple[Entry, ...] = ()                                          # in the file's order
    set_aside: str | None = None                                             # why the file could not be used, and where
                                                                             # it is now; None: nothing was wrong


class HeldStore:
    """The files, one for each source."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the files are

    async def read(self, source: str) -> HeldRead:
        """The sessions of `source` as stored; none when there is no file. One that cannot be read, or holds another
        shape, is set aside; `OSError` when even that is refused: then nothing may be written over it."""
        return await asyncio.to_thread(_read, self._path(source))            # off the loop

    async def write(self, source: str, entries: Iterable[Entry]) -> None:
        """Write them whole and atomically; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(source), tuple(entries))  # a copy, off the loop

    def _path(self, source: str) -> Path:
        """`<data folder>/held-codex.json`; a source's id is safe in a file's name (`model/source`)."""
        return self._env.app_dirs().data / f"held-{source}.json"


def _read(path: Path) -> HeldRead:
    """The read itself."""
    try:
        with path.open("rb") as handle:                                      # bytes: bounded before they are text
            raw = handle.read(_BOUND + 1)                                    # one byte more tells «too long»
    except FileNotFoundError:                                                # nothing was started yet
        return HeldRead()
    except OSError as error:                                                 # there, but unreadable
        return _aside(path, str(error.strerror or error))
    try:
        return HeldRead(_entries(raw))
    except (ValueError, RecursionError) as error:                            # no JSON, no text, another shape
        return _aside(path, str(error))


def _entries(raw: bytes) -> tuple[Entry, ...]:
    """The sessions in the file's bytes. `ValueError` for anything else, in a few words that quote none of it."""
    if len(raw) > _BOUND:                                                    # far above any real file: damage
        raise ValueError(f"larger than {_BOUND} bytes")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):                       # their words quote what is there
        raise ValueError("not JSON") from None
    if not isinstance(data, dict) or data.get("version") != VERSION or not isinstance(data.get("sessions"), list):
        raise ValueError("another version or shape")
    first = data.get("first", {})                                            # none in a file of an older build
    if not isinstance(first, dict):
        raise ValueError("another version or shape")
    found = tuple(_entry(one) for one in data["sessions"])                   # each whole, or the file is refused
    found = tuple(replace(one, first=_first(first[one.session])) if one.session in first else one for one in found)
    if len({one.key for one in found}) != len(found):                        # two rows under one key
        raise ValueError("a session twice")
    return found


def _entry(one: object) -> Entry:
    """One session, checked field by field."""
    if not isinstance(one, dict) or set(one) - set(_CHOSEN) != set(_TYPES):  # a field too many or too few
        raise ValueError("a session of another shape")
    for name, kind in (*_TYPES.items(), *((key, kind) for key, kind in _CHOSEN.items() if key in one)):
        if not isinstance(one[name], kind) or (kind is not bool and isinstance(one[name], bool)):  # True is an int
            raise ValueError(f"a session's {name} is of another type")
    if len(one["session"]) != 32 or not set(one["session"]) <= _SIGNS:       # its row's key is made of it
        raise ValueError("a session's own id is of another form")
    if one["state"] not in (*STATES, *REPORTED_STATES, STOPPED):             # no row could be drawn of it
        raise ValueError("a session's state is not a known one")
    return Entry(**one)


def _first(one: object) -> First:
    """What a session is started anew with, checked; what a newer build has added is passed over."""
    if not isinstance(one, dict) or any(not isinstance(one.get(name), kinds) for name, kinds in _GIVEN.items()):
        raise ValueError("what a session is started with is of another shape")
    return First(**{name: one[name] for name in _GIVEN})


def _aside(path: Path, why: str) -> HeldRead:
    """The file under another name, so that the next write takes nothing away. `OSError` when it cannot be renamed."""
    for n in range(1, 1000):                                                 # the first name that is free
        beside = path.with_name(f"{path.name}.unreadable-{n}")
        if not beside.exists():
            moved(path, beside)                                              # in the same folder
            return HeldRead((), f"{beside}: {why}")
    raise OSError(f"{path}: cannot be read: {why}")                          # it has happened a thousand times


def _write(path: Path, entries: tuple[Entry, ...]) -> None:
    """The write itself: whole, to a temporary name in the same folder (mode 0600), flushed to disk, then moved over
    `path`; no temporary file is left behind whatever fails."""
    data = {"version": VERSION, "sessions": [
        {name: value for name, value in asdict(one).items()
         if name != "first" and (name not in _CHOSEN or value is not None)} for one in entries]}
    if first := {one.session: asdict(one.first) for one in entries if one.first is not None}:
        data["first"] = first                                                # beside them: see above
    text = json.dumps(data, indent=1, ensure_ascii=True) + "\n"              # one half of a pair is no text otherwise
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
            pass
        raise                                                                # the cause, as raised
