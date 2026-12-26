"""The groups of the session list as they are kept (`model/groups`): `groups.json` in the app's data folder, beside
`order.json`, one file for every account: `{"version": 1, "groups": [{"id", "name", "folded", "place", "pin",
"members"}…]}`. Names of conversations, the groups' own names, numbers: nothing of a conversation's content. One of the
modules that write files (guard: `tests/guard/rules_outside.py`, `WRITERS`).

It is there from the first group on. An older version of the app never looks at it and starts on the same folder: it
shows the same list with no group, and coming forward again finds them.

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `starts_store` writes its own: a crash leaves the old file or the new
one. A file that cannot be read, is larger than the bound, is not JSON, or holds another shape or a later version is set
aside, never overwritten: renamed `groups.json.unreadable-<stamp>`, the stamp given by the caller, and read as no
groups. The groups are lost then, never the list. A file that reads, with a group in it that does not, is set aside the
same way and every other group is kept: one wrong line costs its own group alone. Both the read and the write run in a worker thread.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import json                                                                  # the file is JSON
import math                                                                  # a finite number
import os                                                                    # fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file
from typing import NamedTuple, Sequence                                      # a read's answer; what is written

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is
from ade.model.groups import Group, checked_name, is_id                      # what is kept, and its shape

GROUPS_FILE, GROUPS_VERSION = "groups.json", 1                               # under the data folder; its shape
_BOUND = 1024 * 1024                                                         # bytes


class GroupsRead(NamedTuple):
    """What a read gives: the groups, and, when the file could not be read, why and where it was set aside."""
    groups: tuple[Group, ...]                                                # none with no file, or one set aside
    set_aside: str | None                                                    # `groups.json.unreadable-<stamp>: why`
    lost: int = 0                                                            # groups of it that could not be read; 0 with
    #                                                                          `set_aside`: the file as a whole


def _number(value: object) -> bool:
    """Whether `value` is a finite number (`True` is 1 in Python)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)  # may overflow


def _group(data: object) -> Group:
    """One group of the file; `ValueError` for another shape. A key beside those is let be: a later build's."""
    if not isinstance(data, dict) or not is_id(data.get("id")):              # an object that names itself
        raise ValueError("a group has no id")                                # said
    name, members, pin = data.get("name"), data.get("members"), data.get("pin")  # as written
    told = checked_name(name) if isinstance(name, str) else None             # one line, not empty
    if told is None or not isinstance(data.get("folded"), bool) or not _number(data.get("place")) \
            or not (pin is None or _number(pin)):                            # each of its kind
        raise ValueError(f"{data['id']}: another shape")                     # said
    if not isinstance(members, list) or not members or not all(isinstance(m, str) and m for m in members):  # names
        raise ValueError(f"{data['id']}: members holds a value that is not a name")  # said
    return Group(data["id"], told, tuple(members), float(data["place"]), None if pin is None else float(pin),
                 data["folded"])                                             # as it was


def parsed(data: object) -> tuple[tuple[Group, ...], list[str]]:
    """The groups the file holds, and why each other one of it is none: another shape, or an id or a session that a
    group before it has. `ValueError` for a file of another shape or a later version."""
    version = data.get("version") if isinstance(data, dict) else None        # a number
    if version != GROUPS_VERSION or isinstance(version, bool) or not isinstance(data.get("groups"), list):  # another
        raise ValueError(f"an object of version {GROUPS_VERSION} and groups is expected")  # said
    good, wrong, taken = [], [], set()                                       # the ids and the sessions met so far
    for one in data["groups"]:                                               # each judged by itself
        try:
            group = _group(one)
            own = {group.id, *group.members}                                 # an id is never a conversation's name
            if len(own) != 1 + len(group.members) or own & taken:            # twice in it, or in one before it
                raise ValueError(f"{group.id}: it, or a session of it, stands in the file twice")
        except (ValueError, OverflowError) as error:                         # this one alone is lost
            wrong.append(str(error))
            continue
        good.append(group); taken |= own
    return tuple(good), wrong                                                # as kept, but for those


def _read(path: Path, stamp: str) -> GroupsRead:
    """The read itself, in a worker thread: none when there is no file; one that cannot be read is renamed with
    `stamp`. A rename the system refuses raises `OSError` (the caller then writes nothing over the file)."""
    try:
        with path.open("rb") as handle:                                      # one open, one bounded read
            raw = handle.read(_BOUND + 1)                                    # a byte more than is read
        if len(raw) > _BOUND:                                                # never read whole
            raise ValueError(f"larger than {_BOUND} bytes")                  # said
        groups, wrong = parsed(json.loads(raw.decode("utf-8")))              # as stored
        return GroupsRead(groups, _aside(path, stamp, "; ".join(wrong[:3])) if wrong else None, len(wrong))
    except FileNotFoundError:                                                # never written
        return GroupsRead((), None)                                          # none yet
    except (OSError, ValueError, OverflowError, RecursionError) as error:    # unreadable, not JSON, another shape
        return GroupsRead((), _aside(path, stamp, str(error)))               # none, and why


def _aside(path: Path, stamp: str, why: str) -> str:
    """The damaged file renamed beside itself: its new name, and `why`. `OSError` when the system refuses."""
    aside = path.with_name(f"{path.name}.unreadable-{stamp}")                # beside it
    moved(path, aside)
    return f"{aside.name}: {why}"


def _text(groups: Sequence[Group]) -> str:
    """The file's text."""
    held = [{"id": g.id, "name": g.name, "folded": g.folded, "place": g.place, "pin": g.pin, "members": list(g.members)}
            for g in groups]                                                 # as `_group` reads them
    return json.dumps({"version": GROUPS_VERSION, "groups": held}, indent=1) + "\n"  # ASCII; may raise


def _write(path: Path, groups: Sequence[Group]) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = _text(groups)                                                     # before anything is opened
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


class GroupsFile:
    """`groups.json`: read once at the start, written whole when a group changed."""

    def __init__(self, env: Env):
        """The data folder is resolved at each call, through `env.app_dirs()`."""
        self._env = env                                                      # where the file is

    async def read(self, stamp: str) -> GroupsRead:
        """The groups as stored, none when there is no file. A file that cannot be read as one is renamed
        `groups.json.unreadable-<stamp>` and read as none, or as those of it that do read, with why; a rename the system refuses raises `OSError`."""
        return await asyncio.to_thread(_read, self._path(), stamp)           # off the loop

    async def write(self, groups: Sequence[Group]) -> None:
        """Write them whole and atomically, in a worker thread; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), tuple(groups))         # off the loop

    def _path(self) -> Path:
        """`<data folder>/groups.json`."""
        return self._env.app_dirs().data / GROUPS_FILE                       # beside `order.json`
