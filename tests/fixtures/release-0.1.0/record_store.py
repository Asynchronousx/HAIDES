"""The app's own record of sessions (`model/record`): `record.json` in the app's data folder, beside
`seen.json`, `{"version": 2, "folder": <config folder or null>, "entries": {<sessionId>: {id, pid, kind, name, label,
cwd, first_started_at, last_listed, state, hidden_at}}, "pending": [<row key>…], "bring_over": <bool>}`, and `"held":
true` in an entry the person hid while Claude Code lists it, and `"pinned_at": <seconds>` in an entry the person
pinned (each written only then, so that every other entry keeps its ten fields and a file with no pin stays as it
was; a pin read on a hidden entry is dropped: a hidden entry holds none). Nothing of a conversation's content. One of
the modules that write files (guard: `tests/guard/rules_outside.py`, `WRITERS`).

Version 2 holds only the app's own sessions, the keys of own rows with no conversation yet
and whether a bring-over waits for its first whole read. A file of version 1 (every conversation the app saw listed,
`{version, folder, entries}`) is read as it always was, copied once beside it as `record.json.v1-<stamp>` (never
renamed: the caller brings it over and writes version 2 at once), and said to be one (`RecordRead.v1_copy`).

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `seen_store` writes it: a crash leaves the old file or the new one. A
file that cannot be read, is not JSON or holds another shape is set aside, never overwritten: renamed
`record.json.unreadable-<stamp>`, the stamp given by the caller (only `adapters/clock` reads a clock), and read as an
empty record. Both the read and the write run in a worker thread: the loop never waits for the disk.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import math                                                                  # a finite instant
import os                                                                    # fsync, replace, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file
from typing import NamedTuple                                                # a read's answer

from ade.adapters.env import Env                                             # where the data folder is
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # what is kept
from ade.model.session import KINDS                                          # an entry's kinds

RECORD_FILE, VERSION = "record.json", 2                                      # its name; its shape's number
OLD_VERSION = 1                                                              # every listed conversation (the shape before 2)
_KEYS = {OLD_VERSION: {"version", "folder", "entries"},                     # a file's keys, by its version
         VERSION: {"version", "folder", "entries", "pending", "bring_over"}}  # the own rule's two added
_FIELDS = ("id", "pid", "kind", "name", "label", "cwd", "first_started_at", "last_listed", "state",  # an entry's
           "hidden_at")                                                      # stored fields, in `Entry`'s order
_STATES = (OPEN, LOST, HIDDEN)                                               # an entry's states
_OPTIONAL = {"held", "pinned_at"}                                            # an entry's keys written only when set


class RecordStoreError(ValueError):
    """`record.json` exists and cannot be read as a record; the message names the file and says why."""


class RecordRead(NamedTuple):
    """What a read gives: the record, and, when the file could not be read, why and where it was set aside; when it
    was of version 1, the name of its copy (the caller brings it over: `model.own.brought_over`)."""
    record: Record                                                           # empty when there was none or it was set aside
    set_aside: str | None                                                    # `record.json.unreadable-<stamp>: why`
    v1_copy: str | None = None                                               # `record.json.v1-<stamp>`; None: version 2


def _is_int(value: object) -> bool:
    """A whole number that is not a boolean."""
    return isinstance(value, int) and not isinstance(value, bool)            # `True` is an int in Python


def _is_instant(value: object) -> bool:
    """A finite number of seconds that is not a boolean."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)  # an instant


def _optional(value: object, kind: type) -> bool:
    """None, or a value of `kind`."""
    return value is None or isinstance(value, kind)                          # absent, or of the type


def _entry(session_id: str, value: object, path: Path) -> Entry:
    """One stored entry, checked field by field; anything else raises `RecordStoreError` naming the file."""
    if not session_id or not isinstance(value, dict) or set(value) - _OPTIONAL != set(_FIELDS):  # two optional
        raise RecordStoreError(f"{path}: {session_id!r} is not an entry of its fields")  # named
    v = value                                                                # short
    if not isinstance(v.get("held", False), bool) or not _is_instant(v.get("pinned_at", 0.0)):  # or absent
        raise RecordStoreError(f"{path}: {session_id!r} holds a value of another type")  # named
    good = (_optional(v["id"], str) and (v["pid"] is None or _is_int(v["pid"])) and v["kind"] in KINDS
            and _optional(v["name"], str) and _optional(v["label"], str) and isinstance(v["cwd"], str) and v["cwd"]
            and _is_int(v["first_started_at"]) and _is_instant(v["last_listed"]) and v["state"] in _STATES
            and (v["hidden_at"] is None or _is_instant(v["hidden_at"])))     # every field of its type
    if not good:                                                             # one is not
        raise RecordStoreError(f"{path}: {session_id!r} holds a value of another type")  # named
    pin = None if v["state"] == HIDDEN else v.get("pinned_at")               # a hidden entry holds no pin
    return Entry(session_id=session_id, held=v.get("held", False), pinned_at=pin,  # the two optional keys
                 **{name: v[name] for name in _FIELDS})                      # stored


def _pending(data: dict, path: Path) -> frozenset[str]:
    """A version 2 file's pending keys: a list of keys that are not empty; anything else raises `RecordStoreError`."""
    keys = data["pending"]                                                   # as stored
    if not isinstance(keys, list) or not all(isinstance(k, str) and k for k in keys):  # keys, none empty
        raise RecordStoreError(f"{path}: pending holds a value of another type")  # named
    if not isinstance(data["bring_over"], bool):                             # true or false only
        raise RecordStoreError(f"{path}: bring_over holds a value of another type")  # named
    return frozenset(keys)                                                   # checked


def _parsed(data: object, path: Path) -> tuple[Record, int]:
    """A parsed file as a record, with its version (1 or 2); another shape raises `RecordStoreError` naming the
    file."""
    if not isinstance(data, dict) or "version" not in data:                  # not an object of a version
        raise RecordStoreError(f"{path}: an object of version, folder and entries is expected")  # named
    version = data["version"]                                                # the shape's number
    if not isinstance(version, int) or isinstance(version, bool) or version not in _KEYS:  # `True` is 1 in Python
        raise RecordStoreError(f"{path}: another version or shape")          # named
    if set(data) != _KEYS[version]:                                          # its keys, no more
        raise RecordStoreError(f"{path}: an object of {', '.join(sorted(_KEYS[version]))} is expected")  # named
    if not _optional(data["folder"], str) or not isinstance(data["entries"], dict):  # the two shared fields
        raise RecordStoreError(f"{path}: another version or shape")          # named
    entries = {sid: _entry(sid, v, path) for sid, v in data["entries"].items()}  # checked
    if version == OLD_VERSION:                                               # before the own rule
        return Record(data["folder"], entries), version                      # as it always was read
    return Record(data["folder"], entries, _pending(data, path), data["bring_over"]), version  # the own rule's


def _load(path: Path) -> tuple[Record, int, str]:
    """The read itself: the record, its version and the file's text; an empty record of this version when there is
    no file; `RecordStoreError` when it cannot be read."""
    try:
        text = path.read_text(encoding="utf-8")                              # a small file
    except FileNotFoundError:                                                # never written
        return Record(None, {}), VERSION, ""                                 # a first start
    except (OSError, UnicodeDecodeError) as error:                           # there, but unreadable
        raise RecordStoreError(f"{path}: cannot be read: {error}") from error  # named
    try:
        data = json.loads(text)                                              # the stored value
    except json.JSONDecodeError as error:                                    # damaged
        raise RecordStoreError(f"{path}: not JSON: {error}") from error      # named
    return (*_parsed(data, path), text)                                      # checked


def _copy(text: str, path: Path) -> None:
    """A version 1 file's text written once to `path` beside it (mode 0600), flushed to disk; one already there under
    that stamp (a start a second ago that ended before its write) is kept as it is."""
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)      # new, the person's only
    except FileExistsError:                                                  # the same file, copied already
        return                                                               # kept
    with os.fdopen(fd, "w", encoding="utf-8") as handle:                     # closed whatever happens
        handle.write(text)                                                   # the whole file, as read
        handle.flush()                                                       # out of Python's buffer
        os.fsync(handle.fileno())                                            # onto the disk


def _read(path: Path, stamp: str) -> RecordRead:
    """In a worker thread: the record; a file that cannot be read is renamed with `stamp` and an empty record given;
    a file of version 1 is copied beside it under `stamp` and said to be one. A rename or a copy the system refuses
    raises `OSError` (the caller then writes nothing over the file)."""
    try:
        record, version, text = _load(path)                                  # as stored
    except RecordStoreError as error:                                        # damaged: set aside, never overwritten
        aside = path.with_name(f"{path.name}.unreadable-{stamp}")            # beside it
        os.replace(path, aside)                                              # renamed; may raise
        return RecordRead(Record(None, {}), f"{aside.name}: {error}")        # an empty record, and why
    if version != OLD_VERSION:                                               # the own rule's shape
        return RecordRead(record, None)                                      # as stored
    copy = path.with_name(f"{path.name}.v1-{stamp}")                         # beside it, never in its place
    _copy(text, copy)                                                        # may raise
    return RecordRead(record, None, copy.name)                               # brought over by the caller


def _text(record: Record) -> str:
    """The file's text: the version, the folder, each entry's fields, sorted, one field a line."""
    entries = {sid: {**{name: getattr(e, name) for name in _FIELDS}, **({"held": True} if e.held else {}),  # named
                     **({"pinned_at": e.pinned_at} if e.pinned_at is not None else {})}  # the pin only when set
               for sid, e in record.entries.items()}                         # fields; `held` only when true
    whole = {"version": VERSION, "folder": record.folder, "entries": entries,  # the file's object
             "pending": sorted(record.pending), "bring_over": record.bring_over}  # the own rule's
    return json.dumps(whole, indent=1, sort_keys=True) + "\n"                 # may raise


def _write(path: Path, record: Record) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = _text(record)                                                     # may raise: no file yet
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)               # the app's own folder
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:                 # closed whatever happens
            handle.write(text)                                               # the whole content
            handle.flush()                                                   # out of Python's buffer
            os.fsync(handle.fileno())                                        # onto the disk
        os.replace(temporary, path)                                          # atomic on one file system
    except BaseException:                                                    # anything went wrong
        try:
            os.unlink(temporary)                                             # no temporary file is left behind
        except FileNotFoundError:                                            # already moved or gone
            pass                                                             # nothing to remove
        raise                                                                # the cause, as raised


class RecordStore:
    """`record.json`: read once at start, written whole when the record is due (`model.record.due`)."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self, stamp: str) -> RecordRead:
        """The record as stored (an empty one, folder None, when there is no file). A file that cannot be read, is
        not JSON or holds another shape is renamed `record.json.unreadable-<stamp>` and read as an empty record, with
        why; a file of version 1 is read as it was and copied beside it as `record.json.v1-<stamp>` (`v1_copy`); a
        rename or a copy the system refuses raises `OSError`."""
        return await asyncio.to_thread(_read, self._path(), stamp)           # off the loop

    async def write(self, record: Record) -> None:
        """Write the record whole and atomically, in a worker thread; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), record)                # off the loop

    def _path(self) -> Path:
        """`<data folder>/record.json`."""
        return self._env.app_dirs().data / RECORD_FILE                       # beside `seen.json`
