"""The app's own record of sessions (`model/record`): `record.json` in the app's data folder, beside
`seen.json`, `{"version": 2, "folder": <config folder or null>, "entries": {<sessionId>: {id, pid, kind, name, label,
cwd, first_started_at, last_listed, state, hidden_at}}, "pending": [<row key>…], "bring_over": <bool>}`, and `"held":
true` in an entry the person hid while Claude Code lists it, and `"pinned_at": <seconds>` in an entry the person
pinned (each written only then, so that every other entry keeps its ten fields and a file with no pin stays as it
was; a pin read on a hidden entry is dropped: a hidden entry holds none). Nothing of a conversation's content. One of
the modules that write files (guard: `tests/guard/rules_outside.py`, `WRITERS`).

The number of a row put in order by hand (`Entry.place`) is never in this file, which the public build before it could
then not read: it is in `order.json` beside it (`adapters.order_file`), read with it and written after it when a number
changed; another source's is in `order-<source id>.json`, as its record is in a file of its own. The sessions that were
started to work in a worktree of their own (`Record.own_trees`), and those that were begun outside HAIDES
(`Record.outside`), are there too, for the same reason.

A conversation that went on with another account (`Entry.went`) is not in this file either, but in `away.json`
(`adapters.away_file`): such a build would offer it in its History.

Version 2 holds only the app's own sessions, the keys of own rows with no conversation yet
and whether a bring-over waits for its first whole read. A file of version 1 (every conversation the app saw listed,
`{version, folder, entries}`) is read as it always was, copied once beside it as `record.json.v1-<stamp>` (never
renamed: the caller brings it over and writes version 2 at once), and said to be one (`RecordRead.v1_copy`).

`record.json` is the default source's (`model.source`). Another source has a file of its own beside it, of the same
shape, `record-<source id>.json` (`RecordStore.of`): a build that knows one source reads its own and never looks at the
others, and one that is damaged costs its own source alone. The row keys in it (`pending`) are that source's own.

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `seen_store` writes it: a crash leaves the old file or the new one. A
file that cannot be read, is not JSON or holds another shape is set aside, never overwritten: renamed
`record.json.unreadable-<stamp>`, the stamp given by the caller (only `adapters/clock` reads a clock), and what was last
written whole takes its place: `record.json.whole`, a copy written after each write that changed the file. With no copy
that can be read the record is empty. Both the read and the write run in a worker thread: the loop never waits for the disk.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import math                                                                  # a finite instant
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from dataclasses import replace                                              # an entry with its number
from pathlib import Path                                                     # the file
from typing import NamedTuple                                                # a read's answer

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.away_file import (AWAY_FILE, NONE, Away, away_of, away_text, read_away,
                                    together)                                 # who went on with another account
from ade.adapters.env import Env                                             # where the data folder is
from ade.adapters.order_file import NOTHING, ORDER_FILE, Beside, order_text, read_order  # what is beside it
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record, places       # what is kept; the numbers by hand
from ade.model.row import KINDS                                              # an entry's kinds
from ade.model.source import DEFAULT, file_of                                # whose record; its file's name

RECORD_FILE, VERSION = "record.json", 2                                      # its name; its shape's number
WHOLE = ".whole"                                                             # after the file's name: its last whole copy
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
    was of version 1, the name of its copy (the caller brings it over: `model.own.brought_over`); when the order put by
    hand could not be read, why."""
    record: Record                                                           # empty when there was none or it was set aside
    set_aside: str | None                                                    # `record.json.unreadable-<stamp>: why`
    v1_copy: str | None = None                                               # `record.json.v1-<stamp>`; None: version 2
    order_problem: str | None = None                                         # why `order.json` gave no number
    whole: bool = False                                                      # set aside, and the copy took its place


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
    """In a worker thread: the record; a file that cannot be read is renamed with `stamp` and its last whole copy put in
    its place, on the disk as well (`_restored`), or an empty record given;
    a file of version 1 is copied beside it under `stamp` and said to be one. A rename or a copy the system refuses
    raises `OSError` (the caller then writes nothing over the file)."""
    try:
        record, version, text = _load(path)                                  # as stored
    except RecordStoreError as error:                                        # damaged: set aside, never overwritten
        aside = path.with_name(f"{path.name}.unreadable-{stamp}")            # beside it
        moved(path, aside)                                                   # renamed; may raise
        last = _restored(path)                                               # what was last written whole
        return RecordRead(last or Record(None, {}), f"{aside.name}: {error}", whole=last is not None)  # and why
    if version != OLD_VERSION:                                               # the own rule's shape
        return RecordRead(record, None)                                      # as stored
    copy = path.with_name(f"{path.name}.v1-{stamp}")                         # beside it, never in its place
    _copy(text, copy)                                                        # may raise
    return RecordRead(record, None, copy.name)                               # brought over by the caller


def _restored(path: Path) -> Record | None:
    """The record of the copy beside `path`, which is written there again, so that a start that changes nothing leaves it
    for the next one. None with no copy, or with one that cannot be read either."""
    try:
        record, version, text = _load(path.with_name(path.name + WHOLE))     # checked as the file itself is
    except RecordStoreError:                                                 # both are damaged
        return None
    if not text or version != VERSION:                                       # there is none; or nobody here wrote it
        return None
    _write(path, text)                                                       # may raise: the caller then writes nothing
    return record


def _with_order(read: RecordRead, path: Path, away: Away) -> RecordRead:
    """In a worker thread: the read, with those that went on with another account (`away_file`), each entry with its
    number of `order.json` (`path`), and the sessions of a worktree it names. A number whose conversation has no entry
    is left where it is, unread."""
    beside, problem = read_order(path)
    entries = {sid: replace(e, place=beside.places.get(sid), origin=beside.origins.get(sid),
                            went=e.went if e.went is not None or e.state != HIDDEN else beside.went.get(sid),
                            came=sid in beside.came) for sid, e in together(read.record.entries, away).items()}
    record = replace(read.record, entries=entries, own_trees=beside.own_trees, outside=beside.outside)
    return read._replace(record=record, order_problem=problem)


def _away(path: Path, stamp: str) -> tuple[Away, str | None]:
    """In a worker thread: what went on elsewhere, and why nothing of it is known: the file is then set aside."""
    try:
        return read_away(path, _entry), None
    except ValueError as error:                                              # another shape, or a disk that refuses
        aside = path.with_name(f"{path.name}.unreadable-{stamp}")            # kept, as the record's is
        moved(path, aside)
        return NONE, f"{aside.name}: {error}"


def _fields(e: Entry) -> dict[str, object]:
    """One entry as either file writes it."""
    return {**{name: getattr(e, name) for name in _FIELDS}, **({"held": True} if e.held else {}),
            **({"pinned_at": e.pinned_at} if e.pinned_at is not None else {})}


def _text(record: Record) -> str:
    """The file's text: the version, the folder, each entry's fields, sorted, one field a line."""
    entries = {sid: _fields(e) for sid, e in record.entries.items() if e.went is None}  # the others: `away_file`
    whole = {"version": VERSION, "folder": record.folder, "entries": entries,  # the file's object
             "pending": sorted(record.pending), "bring_over": record.bring_over}  # the own rule's
    return json.dumps(whole, indent=1, sort_keys=True) + "\n"                 # may raise


def _beside(record: Record) -> Beside:
    """What of the record goes beside it."""
    each = record.entries.items()                                            # by conversation
    return Beside(places(record), record.own_trees, {s: e.origin for s, e in each if e.origin},
                  {}, frozenset(s for s, e in each if e.came), record.outside)  # who went on: in a file of its own


def _write_all(paths: tuple[Path, Path, Path], record: Record, known: tuple[Beside | None, Away]) -> tuple[Beside, Away]:
    """In a worker thread: the record, then what goes beside it (`order.json`) when that is not what it holds (`known`);
    what they hold now. The record first: it matters more. But one that went on is in its own file before the record
    lets go of it, and one that comes back leaves that file only once the record has it."""
    path, beside, away = paths
    order, had = known
    goes = away_of(record.entries)                                           # in no other file
    both = Away({**had.entries, **goes.entries}, frozenset(had.entries) - frozenset(goes.entries))  # until it is written
    if both != had:                                                          # something changed there
        _write(away, away_text(both, _fields))
    _write_twice(path, _text(record))                                        # and to its copy, once it is there whole
    if both.back:                                                            # the record has them now
        _write(away, away_text(goes, _fields))
    holds = _beside(record)
    if holds != order:
        _write(beside, order_text(holds))
    return holds, goes


def _write_twice(path: Path, text: str) -> None:
    """In a worker thread: the record to `path`, and once it is there whole the same to its copy, for the day it is
    damaged (`_restored`). One after the other: whenever a write is cut short, one of the two is whole."""
    _write(path, text)                                                       # may raise: the copy as it was
    _write(path.with_name(path.name + WHOLE), text)                          # as new as the file itself


def _write(path: Path, text: str) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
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


class RecordStore:
    """One source's record: read once at start, written whole when the record is due (`model.record.due`); and the order
    put by hand beside it (`adapters.order_file`), written when a number changed."""

    def __init__(self, env: Env, source: str = DEFAULT):
        """The two files of `source`, by its id. The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env, self._file = env, file_of(source, RECORD_FILE)            # where the files are; the record's name
        self._beside = file_of(source, ORDER_FILE)                           # the order's
        self._away = file_of(source, AWAY_FILE)                              # and of those that went on elsewhere
        self._known: tuple[Beside | None, Away] = NOTHING, NONE              # what the two hold, as far as is known

    def of(self, source: str) -> "RecordStore":
        """The record of `source`, in files of its own in the same folder."""
        return RecordStore(self._env, source)                                # neither can damage the other's

    async def read(self, stamp: str) -> RecordRead:
        """The record as stored (an empty one, folder None, when there is no file). A file that cannot be read, is
        not JSON or holds another shape is renamed `record.json.unreadable-<stamp>` and read as an empty record, with
        why; a file of version 1 is read as it was and copied beside it as `record.json.v1-<stamp>` (`v1_copy`); a
        rename or a copy the system refuses raises `OSError`. Each entry holds its number of `order.json`; a file of it
        that cannot be read gives none, and why (`order_problem`)."""
        read, self._known = await asyncio.to_thread(self._whole, stamp)
        return read

    def _whole(self, stamp: str) -> tuple[RecordRead, tuple[Beside | None, Away]]:
        """In a worker thread: the three files as one record, and what the two beside it hold. One that went on in a build
        that wrote it in the record goes to its own file at once."""
        path, beside, away = self._paths()
        gone, why = _away(away, stamp)
        read = _with_order(_read(path, stamp), beside, gone)
        read = read._replace(order_problem="; ".join(filter(None, (read.order_problem, why))) or None)
        known = _beside(read.record), gone
        late = [one for sid, one in read.record.entries.items() if one.went is not None and sid not in gone.entries]
        if late or gone.back:                                                # in the record still, or both hold one
            try:
                known = _write_all(self._paths(), read.record, (None, gone))
            except OSError:                                                  # a full disk: the next write does it
                known = None, gone
        return read, known

    async def write(self, record: Record) -> None:
        """Write the record whole and atomically, in a worker thread, then the order put by hand when it changed; an
        error of the disk is raised as it is."""
        self._known = await asyncio.to_thread(_write_all, self._paths(), record, self._known)  # the loop never waits

    def _paths(self) -> tuple[Path, Path, Path]:
        """`<data folder>/record.json`, `order.json` and `away.json`, or another source's three."""
        folder = self._env.app_dirs().data                                   # read now
        return folder / self._file, folder / self._beside, folder / self._away
