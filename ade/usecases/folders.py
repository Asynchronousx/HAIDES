"""Choosing a folder in the new-session panel (as the person's shell does it): the «another folder» field's
answer. Not the poll's job (`usecases/sessions`
keeps one), so a module of its own; `Sessions.folders_matching` hands it the reader, the home and the folders
sessions run in (`model.used`).

The rule is `model.complete`, pure: this module reads only what the rule asks for (`to_list`: the directory at hand,
never one for a bare name a used folder matches) through `adapters.fs_reader.list_folders`, names only, no file named,
nothing opened, and hands the listing (or why it could not be read, in the app's words) back to `answer`. For the
person at the window: its command, `folders`, is of the person's kind and refused at the control endpoint.

`FolderPicker` is `pick-folder`'s: the system's folder dialog (`adapters.folder_dialog`), opened at
the folder the field names, else the home; also of the person's kind.
"""
from __future__ import annotations

from typing import Sequence                                                  # the used folders

from ade.adapters.env import Env                                             # the home
from ade.adapters.folder_dialog import FolderDialog                          # the system's folder dialog
from ade.adapters.fs_reader import FsReader                                  # the disk, read-only
from ade.model.complete import (NO_FOLDER, NO_SUCH, FolderMatchState, absolute, answer, read_typed, to_list,  # the
                                typed_parts)                                 # rule, pure
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import LINUX, inner, is_placeless, unslashed        # a path's written forms
from ade.model.session import shown_path                                     # a folder as the person reads it
from ade.model.settings import FOLDERS_MAX_SHOWN                             # the list's cap
from ade.model.used import UsedFolder                                        # a folder sessions run in


def _why(error: OSError) -> str:
    """Why a directory cannot be listed, in the app's words: never the system's raw text or its error number."""
    if isinstance(error, FileNotFoundError):                                 # nothing there
        return NO_SUCH                                                       # the common case
    if isinstance(error, NotADirectoryError):                                # a file
        return NO_FOLDER                                                     # said
    if isinstance(error, PermissionError):                                   # the system refuses the read
        return "not readable here (permission refused)"                      # said
    return f"could not be read ({(error.strerror or type(error).__name__).lower()})"  # a loop of links, an I/O error


async def _homes(fs: FsReader, home: str) -> tuple[str, ...]:
    """The home as given and as resolved on disk (on this machine `/home` is a link), each once."""
    try:
        resolved = await fs.resolve(home)                                    # links followed
    except OSError:                                                          # no such home: as given
        resolved = home                                                      # one spelling
    return tuple(dict.fromkeys((home, resolved)))                            # in order, no repeat


async def folders_matching(fs: FsReader, home: str, typed: str, used: Sequence[UsedFolder] = (),
                           host: str = LINUX) -> FolderMatchState:
    """The «another folder» field's answer for `typed` (`model.complete.answer`): the text read against `home`
    (`read_typed`), the directory the rule names listed (`to_list`; none for an empty field, nor for a bare name a
    used folder matches), `used` the folders sessions run in, in their one order (`model.used.used_folders`). A
    directory that is not there or cannot be read answers no entries and says why, in the app's words (the used
    folders are still offered). Nothing is refused for its form. `shown` is the text absolute as
    the person reads it against the home as given AND as resolved on disk, as `FolderPicker.pick` says a folder.
    `host`: the system whose paths these are."""
    home = inner(home, host)                                                 # in the one form of a path
    text = read_typed(typed, home, host)                                     # the text, read: pure
    where, names, why = to_list(text, used), None, None                      # the one read the rule asks for
    if where is not None:                                                    # a directory to list
        try:
            names = await fs.list_folders(where)                             # the folders' names, nothing else
        except OSError as error:                                             # gone, a file, refused
            why = _why(error)                                                # said, never the raw error
    state = answer(text, used, names, why, FOLDERS_MAX_SHOWN)                # everything decided there
    if state["absolute"] is not None:                                        # a folder typed
        state["shown"] = shown_path(state["absolute"], await _homes(fs, home), host)  # the home resolved too
    return state                                                             # the page writes from it


class FolderPicker:
    """The system's folder dialog for «another folder»: where it opens, and its answer as the page
    takes it. Built by the launcher only where there is a dialog adapter; `pick-folder` is its one command."""

    def __init__(self, dialog: FolderDialog, fs: FsReader, env: Env):
        """The dialog's adapter; the disk, read-only (where it opens, the home resolved); the environment's home."""
        self._dialog, self._fs, self._env = dialog, fs, env                  # collaborators
        self._host = LINUX                                                   # whose paths these are

    def use_host(self, host: str) -> None:
        """Read `host`'s paths from now on (the launcher's, once, as `ViewHub.use_host`)."""
        self._host = host                                                    # asked at each pick

    async def pick(self, typed: str | None = None) -> dict[str, str | None]:
        """Open the dialog at the folder `typed` (the field's text) names, else at the folder its last part lies in,
        else at the home; `{path, shown}` (absolute, and as the person reads it, `~/…`), or `{path: None}` when
        cancelled. Raises `adapters.folder_dialog.FolderDialogError` in the app's words (another one open, the
        dialog could not open, the bound)."""
        host = self._host                                                    # whose paths these are
        home = inner(str(self._env.home()), host)                            # as the environment gives it
        chosen = await self._dialog.choose(await self._start(typed, home))   # one at a time, bounded
        if chosen is None:                                                   # cancelled
            return {"path": None}                                            # nothing chosen
        path = inner(chosen, host)                                           # in the one form of a path
        return {"path": path, "shown": shown_path(path, await _homes(self._fs, home), host)}  # `~/…` under the home

    async def _start(self, typed: str | None, home: str) -> str:
        """Where the dialog opens: the folder `typed` names when there is one, else the folder its last part lies
        in, else the home (an empty text, a folder that is not there; a text with no mark is read under the home)."""
        host = self._host                                                    # whose paths these are
        text = inner((typed or "").strip(), host)                            # the field's text
        candidates = [absolute(text, home, host), typed_parts(text, home, host)[0]] if text else []  # it, or its folder
        for folder in candidates:                                            # the first that is a folder
            if is_placeless(folder, host) or barred(folder, host, near=folder):  # `\\x`, `C:`; a device's name
                continue                                                     # never read
            try:
                await self._fs.list_folders(folder)                          # readable: a folder
            except OSError:                                                  # not there, a file, refused
                continue                                                     # the next one
            return unslashed(folder, host)                                   # one spelling
        return home                                                          # the home
