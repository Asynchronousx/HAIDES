"""The one clicked string of the terminal's screen, opened (`open-link`) or shown in its folder (`reveal-link`); and,
read-only, what a click would do (`link`: the page underlines only what the backend confirmed).

The page finds the candidates on the screen and sends the one string a click named, as it stands; every decision is
taken here. `model.paths.clean_clicked` keeps a path or an `http`/`https` address and refuses anything else. A path is
read as the session's terminal shows it (relative to the session's folder, absolute, or `~/…` from the home folder);
a plain relative path that is not there is read once more inside each folder directly under the session's shown
folder (one level only, never a dot folder, at most `model.paths.NESTED_MOST` folders: `Changes.nested_holder`) and
taken when exactly one of them holds it; else it is refused in the first reading's words. Every reading goes through
the same confinement as every read (`Changes.confine`, links followed): inside the selected session's checkout it
opens in the file pane, exactly as `open-file` does, or is shown selected in its folder by the file manager. Outside
it, `open-link` refuses it with why; a path outside that exists (`FileManager.exists`, one `lstat` of the path as the
screen wrote it, `model.paths.outside_path`) is underlined as `outside` and only ever shown in its folder. An address
is handed to `Browser.open_window` and to nothing else; a browser or a file manager that cannot be started is said as
a `Problem`. Nothing here writes to a checkout or to a pty, nothing is fetched, and the code of this module opens,
reads and lists nothing outside the checkout (the confinement it calls is unchanged; the look one folder down lists
the shown folder alone and opens nothing).

Built from what `usecases.commands.table.Deps` carries, so the launcher is untouched.
"""
from __future__ import annotations

import asyncio                                                               # the adapters' calls run in a thread
import posixpath                                                             # a path as the terminal shows it
from pathlib import Path                                                     # what the file manager is given
from typing import NotRequired, TypedDict                                                 # the answer's shape

from ade.adapters.browser import Browser, BrowserError                       # the one way an address is opened
from ade.adapters.file_manager import FileManager, FileManagerError          # the one way a folder is shown
from ade.model.path_form import inner, join                                 # a path's written forms
from ade.model.paths import OutsideRoot, clean_clicked, nested_path, outside_path  # the clicked string's rules
from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.state import Problem                                          # what the page receives
from ade.usecases.changes import Changes                                     # confinement to the checkout
from ade.usecases.filepane import open_in_pane                               # the file pane's one rule
from ade.usecases.sessions import Sessions                                   # the rows of the last poll
from ade.usecases.view import ViewHub                                        # the view, the file pane's panel


class LinkAnswer(TypedDict):
    """The answer of `open-link`: what was opened (`file`, `browser`, or None when the browser failed), the
    checkout-relative path or the address, and the problem when there was one."""
    opened: str | None
    target: str
    problem: Problem | None


class RevealAnswer(TypedDict):
    """The answer of `reveal-link`: how it was shown (`item`, selected in its folder; `folder`, the folder alone; `window`,
    left to the window that asked, which shows `path`; None when nothing could be started), the checkout-relative path
    or, outside it, the absolute one, and the problem."""
    shown: str | None
    target: str
    problem: Problem | None
    path: NotRequired[str]                                                   # absolute, with `window` alone


class LinkSeen(TypedDict):
    """The answer of `link`: what a click on the string would do, `file` (a path relative to the selected session's
    checkout), `browser` (the address) or `outside` (an absolute path outside the checkout that exists, only ever
    shown in its folder), opening nothing."""
    kind: str
    target: str


class _Missing(ValueError):
    """A path refused because it is not there (the words are `open-link`'s)."""


async def show_in_folder(files: FileManager, full: str, target: str, window: bool, said: str = "") -> RevealAnswer:
    """The absolute path `full` shown in its folder, answered as `target`. `window`: the app's own window asks, and can
    show it too; it is left to it where the file manager stays behind otherwise (`FileManager.for_window`). An error
    of the file manager is the answer's `Problem`, `said` before its words."""
    path, own = Path(full), None                                             # what is shown; what the window is to show
    try:                                                                     # both may look at a disk: off the loop
        own = await asyncio.to_thread(files.for_window, path) if window else None
        shown = "window" if own else await asyncio.to_thread(files.reveal, path)  # bounded
    except FileManagerError as error:                                        # nothing could be started
        problem = Problem(kind="file-manager", message=f"{said}{error}", raw=None)  # said, not hidden
        return RevealAnswer(shown=None, target=target, problem=problem)      # nothing was shown
    answer = RevealAnswer(shown=shown, target=target, problem=None)          # `item`, `folder` or `window`
    return RevealAnswer(**answer, path=own) if own else answer               # the path for that window alone


class _Elsewhere(ValueError):
    """A path refused because it lies outside the checkout (the words are `open-link`'s); `path` is the absolute path
    the screen wrote (`model.paths.outside_path`)."""

    def __init__(self, message: str, path: str):
        """The refusal's words, and where the path lies."""
        super().__init__(message)                                            # said as today
        self.path = path                                                     # what may be shown


class Links:
    """Opens, or shows in its folder, what a click on the terminal's screen named, for the selected session."""

    def __init__(self, hub: ViewHub, sessions: Sessions, changes: Changes, browser: Browser, file_manager: FileManager):
        """Nothing is opened until `open_clicked`, nothing shown until `reveal_clicked`."""
        self._hub, self._sessions, self._changes, self._browser = hub, sessions, changes, browser  # the pane, a window
        self._files = file_manager                                           # the folder, and whether a path is there

    async def open_clicked(self, text: str) -> LinkAnswer:
        """Open the clicked string: a path inside the selected session's checkout in the file pane, an `http` or
        `https` address in the browser. Anything else is refused with why (`ValueError`); a path with no session
        selected is refused (`LookupError`)."""
        clicked = clean_clicked(text, self._hub.host)                        # a path, an address, or nothing
        if clicked is None:                                                  # a word, another scheme, a space inside
            raise ValueError(f"not opened: {text!r} is neither a path nor an http or https address")
        if clicked.kind == "url":                                            # an address
            return await self._browse(clicked.value)                         # the browser, and nothing else
        return self._show((await self._confined(clicked.value))[1])          # the file pane; outside: refused

    async def reveal_clicked(self, text: str, window: bool = False) -> RevealAnswer:
        """Show the clicked path selected in its folder: a path inside the selected session's checkout, read as
        `open_clicked` reads it, or a path outside it that exists. An address, anything else, a path that is not
        there are refused with why (`ValueError`); a path with no session selected (`LookupError`). `window`: as in
        `show_in_folder`."""
        clicked = clean_clicked(text, self._hub.host)                        # a path, an address, or nothing
        if clicked is None:                                                  # a word, another scheme, a space inside
            raise ValueError(f"not shown: {text!r} is neither a path nor an http or https address")
        if clicked.kind == "url":                                            # an address has no folder
            raise ValueError(f"not shown: {clicked.value} is an address, which has no folder")
        try:
            row, relative = await self._confined(clicked.value, "shown")     # the same reading as `open-link`
        except _Elsewhere as error:                                          # outside the checkout
            if not await asyncio.to_thread(self._files.exists, Path(error.path)):  # one `lstat`
                raise ValueError(f"not shown: {clicked.value}: No such file or directory") from None
            return await show_in_folder(self._files, error.path, error.path, window)  # by its absolute path
        root = await self._changes.root(row)                                 # the checkout, links resolved
        return await show_in_folder(self._files, posixpath.join(root, relative), relative, window)  # absolute there

    async def would_open(self, text: str) -> LinkSeen | None:
        """What a click on `text` would do, with the same check (`clean_clicked`, then `_confined` for a path) and
        nothing opened: the page underlines a candidate only then. None where both `open_clicked` and
        `reveal_clicked` would refuse it."""
        clicked = clean_clicked(text, self._hub.host)                        # a path, an address, or nothing
        if clicked is None:                                                  # a word, another scheme, a space inside
            return None                                                      # nothing to open
        if clicked.kind == "url":                                            # an address
            return LinkSeen(kind="browser", target=clicked.value)          # the browser would take it
        try:
            return LinkSeen(kind="file", target=(await self._confined(clicked.value))[1])  # the file pane would show it
        except _Elsewhere as error:                                          # outside: shown only if it is there
            there = await asyncio.to_thread(self._files.exists, Path(error.path))  # one `lstat`
            return LinkSeen(kind="outside", target=error.path) if there else None
        except (LookupError, ValueError):                                    # no session, not there, not a file
            return None                                                      # refused: no underline

    async def _browse(self, url: str) -> LinkAnswer:
        """Hand the address to `Browser.open_window` (its installed-check is a blocking process: in a thread)."""
        try:
            await asyncio.to_thread(self._browser.open_window, url)          # off the loop
        except BrowserError as error:                                        # no browser, or an address it refused
            problem = Problem(kind="browser", message=str(error), raw=None)  # said, not hidden
            return LinkAnswer(opened=None, target=url, problem=problem)      # nothing was opened
        return LinkAnswer(opened="browser", target=url, problem=None)        # asked for

    async def _confined(self, path: str, verb: str = "opened") -> tuple[Row, str]:
        """The selected session's row and `path` relative to its checkout, after every link is followed; refused
        (in words naming `verb`) when no session is selected, when it leaves the checkout (`_Elsewhere`, carrying
        the absolute path as written) or is not there. A path that is not there takes one more reading at most,
        through the same confinement: a `~/…` path is read from the home folder (`_from_home`) and only there; a plain
        relative path (`model.paths.nested_path`) inside the one folder directly under the shown folder that holds
        it (`_from_folders`) and only there; any other path is refused as it was."""
        row = self._selected()                                               # the session whose screen it is
        if row is None:                                                      # nothing selected
            raise LookupError(f"not {verb}: {path} names a file, and no session is selected")
        try:
            return row, await self._inside(row, path, path, verb)            # as the screen wrote it: it wins
        except _Missing as missing:                                          # not there
            if path.startswith("~/"):                                        # the home's form
                return row, await self._from_home(row, path, verb, missing)  # the home's reading, alone
            folded = nested_path(path, self._hub.host)                       # a plain relative path, folded
            if folded is None:                                               # absolute, climbing, another `~`
                raise                                                        # refused as today
            return row, await self._from_folders(row, folded, path, verb, missing)  # one folder down, alone

    async def _from_home(self, row: Row, path: str, verb: str, missing: _Missing) -> str:
        """`~/…` read from the home folder: inside the checkout and there, its relative path; outside it,
        `_Elsewhere` with the first refusal's words; anything else, the first refusal unchanged."""
        try:
            full = join(self._home(), path[2:], host=self._hub.host)         # under the home folder
            return await self._inside(row, full, path, verb)                 # once more
        except _Elsewhere as error:                                          # outside: perhaps shown
            raise _Elsewhere(str(missing), error.path) from missing          # said as before
        except ValueError:                                                   # not there in the home either
            raise missing from None                                          # the first refusal

    async def _from_folders(self, row: Row, folded: str, said: str, verb: str, missing: _Missing) -> str:
        """`folded` read inside the one folder directly under the shown folder that holds it
        (`Changes.nested_holder`: one look, no git), through the same `_inside`, its words naming `said` as the
        screen wrote it. No such folder, two or more, a look the disk refuses, or any refusal of the found file
        (outside the checkout too: never `_Elsewhere`, so nothing the screen never wrote is shown or looked up):
        the first refusal, unchanged."""
        try:
            holder = await self._changes.nested_holder(row, folded)          # its name, or None
        except OSError:                                                      # the folder gone, unreadable
            raise missing from None                                          # the first refusal
        if holder is None:                                                   # none, two or more, too many folders
            raise missing from None                                          # the first refusal
        try:
            return await self._inside(row, posixpath.join(holder, folded), said, verb)  # confined as every read
        except ValueError:                                                   # not there, outside, unreadable
            raise missing from None                                          # the first refusal, never `_Elsewhere`

    async def _inside(self, row: Row, path: str, said: str, verb: str) -> str:
        """`path` (relative to the session's shown folder, or absolute) relative to the checkout; each refusal names
        `said`, the path as the screen wrote it."""
        folder = self._changes.shown_folder(row)                             # the session's folder, or the worktree
        try:
            relative = await self._changes.confine(row, join(folder, path, host=self._hub.host))  # links followed
        except OutsideRoot as error:                                         # a path or a link that leaves it
            where = f"the checkout of {shown_name(row)}" if folder == row.cwd else f"the worktree shown, {folder}"
            elsewhere = outside_path(folder, path, self._home(), self._hub.host)  # the absolute path as written
            words = f"not {verb}: {said} lies outside {where}"               # today's words
            raise (ValueError(words) if elsewhere is None else _Elsewhere(words, elsewhere)) from error
        except FileNotFoundError as error:                                   # not there
            raise _Missing(f"not {verb}: {said}: {error.strerror or error}") from error
        except OSError as error:                                             # a loop of links, unreadable
            raise ValueError(f"not {verb}: {said}: {error.strerror or error}") from error
        if not relative:                                                     # the checkout itself
            raise ValueError(f"not {verb}: {said} is the checkout itself, not a file")
        if not await self._changes.on_disk(row, relative):                   # confined, but not there
            raise _Missing(f"not {verb}: {said}: No such file or directory")  # as the screen showed it
        return relative                                                      # inside, relative to the checkout

    def _home(self) -> str:
        """The home folder, as the file manager was given it."""
        return inner(self._files.home, self._hub.host)                       # in the one form of a path

    def _show(self, relative: str) -> LinkAnswer:
        """The file pane shows the file, as `open-file` does (`usecases.filepane`, the one rule of its mode)."""
        open_in_pane(self._hub, relative)                                    # shown, even while folded
        return LinkAnswer(opened="file", target=relative, problem=None)      # what the pane shows

    def _selected(self) -> Row | None:
        """The selected row as the last poll listed it, or None."""
        key = self._hub.view.selected                                        # the shared selection
        return next((row for row in self._sessions.rows() if row.key == key), None)  # the follow rule: read now
