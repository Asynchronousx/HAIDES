"""Two acts on a path of the tree Files shows, for the selected session: shown selected in its folder by the file
manager (`reveal-file`), or opened with the desktop's default program (`open-default`).

The path is the one a Files row carries, relative to the session's checkout (`checkout_path`), never a string of the
screen: a name with a space, a colon or a quote is a name. Before anything is read it is taken exactly as `open-file`
takes it: one spelling (`normpath`), never absolute, never climbing out (`ValueError`). Then the same confinement as
every read (`Changes.confine`, links followed, `OutsideRoot` when it leaves the checkout), with the refusals worded as
`usecases.links` words its own.

`reveal-file` confines the PARENT folder only and shows the item as written there, after one `lstat`
(`FileManager.exists`): a link is shown as itself, never followed to its target, whether it leads inside, outside or
nowhere. `open-default` confines the WHOLE path, so a link that leads out is refused, checks that it is there
(`Changes.on_disk`), and hands the adapter the resolved absolute path, never the typed one; the adapter then opens only
a plain file with no execute bit (`adapters/default_app`). Where opening a file may start it by its name alone
(`outside.PROGRAMS` on every system, `hostile_path.starts`), such a name is refused before any read, and again once its links are followed. Nothing here
writes, moves, renames or deletes.
"""
from __future__ import annotations

import asyncio                                                               # the adapters' calls run in a thread
import posixpath                                                             # a path of the checkout, lexically
from pathlib import Path                                                     # what the adapters are given
from typing import TypedDict                                                 # the answer's shape

from ade.adapters.default_app import DefaultApp, DefaultAppError             # the one way a file is opened
from ade.adapters.file_manager import FileManager                            # the one way an item is shown
from ade.model.hostile_path import barred, starts                            # what never reaches the disk, nor a program
from ade.model.outside import PROGRAMS, ending                               # what is a program wherever it lies
from ade.model.path_form import LINUX, inner, is_absolute, tidy              # a path's written forms
from ade.model.paths import OutsideRoot                                      # a path that leaves the checkout
from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.state import Problem                                          # what the page receives
from ade.usecases.changes import Changes                                     # confinement to the checkout
from ade.usecases.links import RevealAnswer, show_in_folder                  # `reveal-link`'s way, and its answer
from ade.usecases.sessions import Sessions                                   # the rows of the last poll
from ade.usecases.view import ViewHub                                        # the selection

NO_APP = "no default program can be started here"                            # a backend built without the adapter
STARTS = "is of a kind that can start a program, and none is started from here"  # `run.bat`, where opening it runs it


class OpenAnswer(TypedDict):
    """The answer of `open-default`: `default-program` when the opener was started, None when it was not; the
    checkout-relative path asked for; the problem when there was one (said on the message line)."""
    opened: str | None
    target: str
    problem: Problem | None


def checkout_path(path: str, command: str, host: str = LINUX) -> str:
    """`path` in one spelling, relative to the checkout and inside it lexically, as `open-file` reads its own; else
    a `ValueError` naming `command`. `host`: the system whose paths these are. Nothing is read."""
    clean = tidy(inner(path, host), host)                                    # one spelling
    out = is_absolute(clean, host) or clean == ".." or clean.startswith("../")  # outside the checkout
    if out or barred(clean, host):                                           # or a text that must not be looked up
        raise ValueError(f"{command} takes a path inside the selected session's checkout, not {path!r}")
    return clean                                                             # relative, inside


class FileActs:
    """Shows in its folder, or opens with the default program, a path of the selected session's checkout."""

    def __init__(self, hub: ViewHub, sessions: Sessions, changes: Changes, file_manager: FileManager,
                 default_app: DefaultApp | None):
        """Nothing is shown until `reveal`, nothing opened until `open_default`; `default_app` None: none here."""
        self._hub, self._sessions, self._changes = hub, sessions, changes    # the selection, the confinement
        self._files, self._app = file_manager, default_app                   # the file manager; the opener

    async def reveal(self, path: str, window: bool = False) -> RevealAnswer:
        """Show the item at `path` selected in its folder: its parent confined, the item as written there, on disk
        by one `lstat`. Refused with why (`ValueError`): a path out of the checkout lexically or through its parent,
        the checkout itself, an item not there; no session selected: `LookupError`. `window`: as in
        `show_in_folder`."""
        clean = checkout_path(path, "reveal-file", self._hub.host)           # before any read
        if clean == ".":                                                     # the checkout itself
            raise ValueError(f"not shown: {path} is the checkout itself, not a file")
        row = self._row(path, "shown")                                       # the selected session
        parent, name = posixpath.split(clean)                                # the folder, the item's name
        folder = await self._confined(row, parent, path, "shown") if parent else ""  # the top's parent: the root
        full = posixpath.join(await self._changes.root(row), folder, name)   # absolute, the item as written
        if not await asyncio.to_thread(self._files.exists, Path(full)):      # one `lstat`
            raise ValueError(f"not shown: {path}: No such file or directory")
        return await show_in_folder(self._files, full, clean, window, f"not shown: {path}: ")  # selected there

    async def open_default(self, path: str) -> OpenAnswer:
        """Open the file at `path` with the default program: the whole path confined (links followed), there, then
        handed resolved to the adapter, which opens only a plain file. Refused with why (`ValueError`): a path out of
        the checkout, the checkout itself, a path not there; no session selected: `LookupError`; no adapter here:
        `RuntimeError`. The adapter's own refusal or failure is the answer's problem."""
        clean = checkout_path(path, "open-default", self._hub.host)          # before any read
        self._shows_only(path, clean)                                        # by its name
        row = self._row(path, "opened")                                      # the selected session
        if self._app is None:                                                # a backend built without it
            raise RuntimeError(f"not opened: {path}: {NO_APP}")              # said, nothing read
        relative = await self._confined(row, clean, path, "opened")          # every link followed
        if not relative:                                                     # the checkout itself
            raise ValueError(f"not opened: {path} is the checkout itself, not a file")
        self._shows_only(path, relative)                                     # by the name of the file a link leads to
        if not await self._changes.on_disk(row, relative):                   # confined, but not there
            raise ValueError(f"not opened: {path}: No such file or directory")
        full = posixpath.join(await self._changes.root(row), relative)       # resolved, absolute
        try:
            await asyncio.to_thread(self._app.open, Path(full))              # one `stat`, then started apart
        except DefaultAppError as error:                                     # not a plain file, or no opener
            problem = Problem(kind="default-app", message=f"not opened: {path}: {error}", raw=None)  # said
            return OpenAnswer(opened=None, target=clean, problem=problem)    # nothing was opened
        return OpenAnswer(opened="default-program", target=clean, problem=None)  # started

    def _shows_only(self, said: str, name: str) -> None:
        """Refuse `name`, naming `said`, when a file so named may start a program where it is «opened»: a program's own
        ending on every system, where something may be there to run it, and what else that system would start."""
        if ending(name) in PROGRAMS or starts(name, self._hub.host):         # judged by its ending, nothing read
            raise ValueError(f"not opened: {said}: {STARTS}")                # nothing is handed on

    async def _confined(self, row: Row, relative: str, said: str, verb: str) -> str:
        """`relative` (to the checkout) after every link is followed, relative to the checkout; refused in words that
        name `said` and `verb` when it leaves the checkout or cannot be resolved."""
        try:
            return await self._changes.confine(row, relative)                # links followed
        except OutsideRoot as error:                                         # a link or a path that leaves it
            raise ValueError(f"not {verb}: {said} lies outside {self._where(row)}") from error
        except OSError as error:                                             # a loop of links, unreadable
            raise ValueError(f"not {verb}: {said}: {error.strerror or error}") from error

    def _where(self, row: Row) -> str:
        """The checkout as a refusal names it: the session's, or the worktree Files shows instead."""
        folder = self._changes.shown_folder(row)                             # the session's folder, or the worktree
        return f"the checkout of {shown_name(row)}" if folder == row.cwd else f"the worktree shown, {folder}"

    def _row(self, path: str, verb: str) -> Row:
        """The selected row as the last poll listed it; a `LookupError` in the words of `usecases.links` when none."""
        key = self._hub.view.selected                                        # the shared selection
        row = next((r for r in self._sessions.rows() if r.key == key), None)  # the follow rule: read now
        if row is None:                                                      # nothing selected
            raise LookupError(f"not {verb}: {path} names a file, and no session is selected")
        return row                                                           # the session whose tree it is
