"""The sources a person added beside the default one (`model/source_list`): `sources.json` in the app's data folder,
`{"version": 1, "sources": [{"id", "cli", "label", "home"}…]}`, in the order they were added. There is no file until one
is added, and `settings.json` says nothing of them: a version of the app that knows one source refuses a setting it does
not know, and never looks at this file. A name and a path, never a login. One of the modules that write files (guard:
`tests/guard/rules_outside.py`, `WRITERS`).

The file is private to the person (mode 0600 in a folder of mode 0700), written whole to a temporary name in the same
folder, flushed to disk and moved into place, as `record_store` writes a record: a crash leaves the old file or the new
one. A file that cannot be read, is not JSON, or holds another shape is set aside, never overwritten: renamed
`sources.json.unreadable-<stamp>`, the stamp given by the caller, and read as no source added. What is kept of each
source's sessions is in files of their own (`record_store`) and stays. Both the read and the write run in a worker
thread: the loop never waits for the disk.

The folder of an account a person adds is made here too when it is not there (`make`), empty and for that person alone.
It is the only thing the app ever puts there: what is in such a folder is its CLI's, never read and never written here.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import errno                                                                 # the refusal of a file
import json                                                                  # the file is JSON
import os                                                                    # a folder; a whole path; fsync, unlink
import tempfile                                                              # the temporary name beside the file
from pathlib import Path                                                     # the file
from typing import NamedTuple, Sequence                                      # a read's answer; what is stored

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import Env                                             # where the data folder is
from ade.model.source_list import AddedSource, first_name_of, parsed, stored  # the list, and its shape

SOURCES_FILE = "sources.json"                                                # under the data folder, beside the records


class SourcesRead(NamedTuple):
    """What a read gives: the list, and, when the file could not be read, why and where it was set aside."""
    sources: tuple[AddedSource, ...]                                         # empty with no file, or one set aside
    set_aside: str | None                                                    # `sources.json.unreadable-<stamp>: why`
    first_name: str = ""                                                     # what the default account is called


def _absolute(sources: Sequence[AddedSource]) -> tuple[AddedSource, ...]:
    """The list as given; `ValueError` when a source's folder is not an absolute path of this system: a CLI would look
    for its account under whatever folder it was started in."""
    for source in sources:                                                   # each
        if source.home is not None and not os.path.isabs(source.home):       # `~/x`, `x`
            raise ValueError(f"the folder of {source.id} is not an absolute path: {source.home}")  # named
    return tuple(sources)                                                    # all of them


def _read(path: Path, stamp: str) -> SourcesRead:
    """The read itself, in a worker thread: no source when there is no file; one that cannot be read is renamed with
    `stamp`. A rename the system refuses raises `OSError` (the caller then writes nothing over the file)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))                  # the whole file
        return SourcesRead(_absolute(parsed(data)), None, first_name_of(data))  # as stored
    except FileNotFoundError:                                                # none was ever added
        return SourcesRead((), None)                                         # the default source alone
    except (OSError, ValueError, RecursionError) as error:                   # unreadable, not JSON, another shape
        aside = path.with_name(f"{path.name}.unreadable-{stamp}")            # beside it
        moved(path, aside)                                                   # renamed; may raise
        return SourcesRead((), f"{aside.name}: {error}")                     # none, and why


def _made(folder: str) -> bool:
    """`folder` made when nothing is there, in a worker thread: True when it was. A folder that is there is taken as it
    is. `NotADirectoryError` when a file has its name; any other refusal of the disk as raised, the folder it would
    stand in not being there among them: no folder but its own is ever made."""
    try:
        os.mkdir(folder, 0o700)                                              # empty, and its person's alone
    except FileExistsError:                                                  # something has that name
        if not os.path.isdir(folder):                                        # a file
            raise NotADirectoryError(errno.ENOTDIR, "a file has that name", folder) from None  # said
        return False                                                         # as it was
    return True                                                              # made here


def _write(path: Path, sources: Sequence[AddedSource], first_name: str) -> None:
    """The write itself, in a worker thread: whole, to a temporary name in the same folder (mode 0600), flushed to
    disk, then moved over `path`; no temporary file is left behind whatever fails."""
    text = json.dumps(stored(_absolute(sources), first_name), indent=1, ensure_ascii=False) + "\n"  # may raise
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


class SourcesStore:
    """`sources.json`: read once at start, written whole when a source is added, renamed or forgotten."""

    def __init__(self, env: Env, name: str = SOURCES_FILE):
        """The data folder is resolved at each call, through `env.app_dirs()`. `name`: another list of the same shape."""
        self._name = name                                                    # `places.json` (`usecases/places`)
        self._env = env                                                      # where the file is

    async def read(self, stamp: str) -> SourcesRead:
        """The list as stored, none when there is no file. A file that cannot be read as one is renamed
        `sources.json.unreadable-<stamp>` and read as none, with why; a rename the system refuses raises `OSError`."""
        return await asyncio.to_thread(_read, self._path(), stamp)           # off the loop

    async def write(self, sources: Sequence[AddedSource], first_name: str = "") -> None:
        """Write the list whole and atomically, in a worker thread, with what the default account is called. One that
        could not be read again raises `ValueError` with nothing written; an error of the disk is raised as it is."""
        await asyncio.to_thread(_write, self._path(), tuple(sources), first_name)  # a copy, off the loop

    async def make(self, folder: str) -> bool:
        """The folder of an account a person adds: made when it is not there (True), else taken as it is. Raises
        `OSError` when there is a file, when the folder it would stand in is not there, or when the disk refuses."""
        return await asyncio.to_thread(_made, folder)                        # off the loop

    async def there(self, path: str) -> bool:
        """Whether anything has that name, a link that leads nowhere included. It is not looked into."""
        return await asyncio.to_thread(os.path.lexists, path)                # off the loop

    async def real(self, folders: Sequence[str]) -> tuple[str, ...]:
        """Each of `folders` where it leads, its links followed as far as it is there: what two of them are compared
        by. Nothing in them is read."""
        return await asyncio.to_thread(lambda: tuple(os.path.realpath(folder) for folder in folders))  # off the loop

    def _path(self) -> Path:
        """`<data folder>/sources.json`."""
        return self._env.app_dirs().data / self._name                      # beside `record.json`
