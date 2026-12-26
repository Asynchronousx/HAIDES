"""A press on a file that the pane cannot show: the file opened with the computer's own program, and never one that
runs. The name and the file's first bytes decide by an allowed list (`model.outside`); then the system's own half looks
once more and opens it (`adapters.default_app`). The path is confined as every read is, every link followed, and what is
handed on is the file itself, never the link. Nothing here writes.

Two ways in: `pressed`, for a press on the file wherever it is listed (`open-file` of the window): what is not of the list
opens in the pane, with why when it was of the list by its name alone; `ask`, for the pane's own «open outside»
(`open-default` with `listed`), which takes the texts of the list too and is refused in words.
"""
from __future__ import annotations

import asyncio                                                               # the opener's calls run in a thread
import posixpath                                                             # a file's name
from pathlib import Path                                                     # what the opener is given
from typing import NamedTuple, NotRequired, TypedDict                        # the answers' shapes

from ade.adapters.default_app import DefaultApp, DefaultAppError             # the one way a file is opened
from ade.adapters.fs_reader import BinaryFile, FsReader                      # its first bytes; a pipe, a device
from ade.model.outside import HEAD_BYTES, ODD, holds, kind_outside, offered  # the allowed list
from ade.model.paths import OutsideRoot, unreadable                          # a path that leaves it; a refusal's words
from ade.model.session import Row                                            # a session
from ade.usecases.changes import Changes                                     # confinement to the checkout
from ade.usecases.checkout_file import place                                 # where the file stands

UNLISTED = "is not of a kind that is opened from here"                       # neither in the list nor a text of it
NO_APP = "no default program can be started here"                            # a backend built without the opener


class OutsideAnswer(TypedDict):
    """What a press answers when the file was opened outside: `opened`, `outside` or `window` (left to the window that
    asked, which opens `path`), and the words for the message line."""
    opened: str
    said: str
    path: NotRequired[str]                                                   # absolute, with `window` alone


class Kept(NamedTuple):
    """The file stays in the pane; `why` when its name promised more, else ""."""
    why: str = ""


class Outside:
    """Opens a file of a session's checkout with the computer's own program. `usecases.tree.Tree` builds it, on its own
    reader."""

    def __init__(self, fs: FsReader, changes: Changes):
        """Nothing is read until a press."""
        self._fs, self._changes = fs, changes                                # the disk; the checkout

    async def pressed(self, app: DefaultApp | None, row: Row | None, path: str, window: bool = False) -> OutsideAnswer | Kept:
        """A press on the file at `path`: opened outside when its name and its bytes are of the list, else kept for the
        pane. `window`: the app's own window asks and can open it itself."""
        if row is None or kind_outside(path) is None:                        # a text, a picture, anything not listed
            return Kept()                                                    # nothing was read
        try:
            return await self._opened(app, row, path, window)                # confined, looked at, opened
        except (OSError, ValueError) as error:                               # leads out, gone, not what it says
            return Kept(str(error))                                          # the pane says it

    async def ask(self, app: DefaultApp | None, row: Row, path: str, window: bool = False) -> OutsideAnswer:
        """The pane's «open outside»: as a press, and for the texts of the list too. Refused in words (`ValueError`,
        `OSError`)."""
        if not offered(path):                                                # never offered for it
            raise ValueError(f"not opened: {path}: {UNLISTED}")              # nothing was read
        return await self._opened(app, row, path, window)                    # the same way

    async def _opened(self, app: DefaultApp | None, row: Row, path: str, window: bool) -> OutsideAnswer:
        """The one way out: confined, its name read again once every link is followed, its bytes looked at, opened."""
        try:
            relative, full = await place(self._changes, row, path)           # inside the checkout, links followed
            head, _cut = (await self._fs.read_bytes(full, HEAD_BYTES)) if offered(relative) else (b"", False)  # a look
        except OutsideRoot:                                                  # a link, or a path, that leads out
            raise ValueError(f"not opened: {path}: lies outside the checkout") from None  # its target is not named
        except BinaryFile:                                                   # a pipe, a device
            raise ValueError(f"not opened: {path}: is not a regular file") from None  # never waited on
        except OSError as error:                                             # gone, unreadable, a loop of links
            raise unreadable(path, error) from None                          # never the system's raw words
        if not holds(relative, head):                                        # by the name of the file itself
            raise ValueError(f"not opened: {path}: {ODD if offered(relative) else UNLISTED}")  # never handed on
        if app is None:                                                      # a backend built without it
            raise ValueError(f"not opened: {path}: {NO_APP}")                # said
        try:
            own = await asyncio.to_thread(app.for_window, Path(full)) if window else None  # the window's, where it must
            if own is None:                                                  # everywhere else
                await asyncio.to_thread(app.open, Path(full))                # looked at once more, then started apart
        except DefaultAppError as error:                                     # it can run, or no program is set
            raise ValueError(f"not opened: {path}: {error}") from None       # in its words
        said = f"{posixpath.basename(path)}: opened outside HAIDES"          # for the message line
        return OutsideAnswer(opened="window", said=said, path=own) if own else OutsideAnswer(opened="outside", said=said)
