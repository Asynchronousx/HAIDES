"""The third host's desktop: an address in the person's browser, a path shown in its folder, a file opened with its
program, the installed fonts. Calls of the system; no program is started by a line of words.

- **What opens a file there may run it.** No bit of a file says that it is a program: its ending does, and the desktop
  opens a script, a shortcut or an installer by running it. So a file is refused when its ending is one the app knows
  for that (`model.hostile_path.starts`), when the system calls it dangerous
  (https://learn.microsoft.com/en-us/windows/win32/api/shlwapi/nf-shlwapi-associsdangerous), and when this machine runs
  it by its name (`PATHEXT`).
- **A name without an ending is not opened at all**: the desktop then looks for a program of that name, and `README`
  runs the `README.bat` beside it. A folder `tools` runs `tools.bat` in the same way, and does not when its name ends
  with a slash: it is always given so (both measured, `tests/windows/lab_desktop.py`).
- **A path on another computer is not looked at**, as in `windows.files`: a session can print one, and a click on it
  would sign in there with the person's own name.
- **Only the program in front may bring another one forward**
  (https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setforegroundwindow), and this process has no
  window: its file manager stays behind the app. So the app's own window shows a path itself (`for_window`); `reveal`
  is for a page in a browser.
- **These calls may hand their work to an object of another program**, so each runs on a thread that was made ready for
  it (https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shellexecutew). Their callers are off
  the loop already.
"""
from __future__ import annotations

import asyncio                                                               # the fonts, off the loop
import contextlib                                                            # a thread made ready, then given back
import ntpath                                                                # that system's names, on every host
import os                                                                    # the opener; the one `stat`
import stat                                                                  # what kind of file it is
from ctypes import byref                                                     # an answer's place
from pathlib import Path                                                     # what is shown or opened
from typing import Any, Iterator                                             # a font as the system hands it on

from ade.adapters.browser import Browser, BrowserError, _checked             # the contract, the first host's refusal
from ade.adapters.default_app import FOLDER, PROGRAM, SPECIAL, DefaultApp, DefaultAppError  # the contract, its words
from ade.adapters.env import Env                                             # what this machine runs by its name
from ade.adapters.file_manager import FileManager, FileManagerError          # the contract
from ade.adapters.font_lister import FontLister, FontListError, _sorted_unique  # the contract, its order
from ade.adapters.windows import winapi                                      # the calls to the system
from ade.adapters.windows.files import ELSEWHERE, _leads                     # whether a path reaches another computer
from ade.model.hostile_path import starts                                    # the endings that start a program there
from ade.model.path_form import WINDOWS                                      # that system, by its name

BARE = "has no ending that says which program opens it"                      # said of `README`, `LICENSE`, `.bat`


def open_default(url: str) -> None:
    """Open `url` in the person's default browser, never waited for. Raises `BrowserError` for an address that is not
    `http(s)` and when the system opens nothing."""
    _checked(url)                                                            # before anything is asked
    try:
        with _ready():                                                       # this thread
            os.startfile(url)                                                # what is set for its kind of address
    except OSError as error:                                                 # no browser is set
        raise BrowserError(f"no browser could be started: {error.strerror}") from error  # the system's words


class WinBrowser(Browser):
    """Opens a window on an address in the person's own browser: no other one is looked for there."""

    def open_window(self, url: str) -> None:
        """Open `url`; `BrowserError` as `open_default` says it."""
        open_default(url)                                                    # the same way, for a start from source


class WinFileManager(FileManager):
    """Shows paths in the person's file manager; never opens a file itself."""

    def reveal(self, path: Path) -> str:
        """Show the absolute `path` selected in its folder (`"item"`), else open its folder alone (`"folder"`). Raises
        `ValueError` for a relative path and `FileManagerError` when nothing could be shown."""
        self.for_window(path)                                                # refused alike
        try:
            with _ready():                                                   # this thread
                if _selected(str(path)):                                     # the file manager has it
                    return "item"                                            # done
                os.startfile(os.path.join(path.parent, ""))                  # the folder, never a program of its name
        except OSError as error:                                             # not there either
            raise FileManagerError(f"no file manager could be started: {error.strerror}") from error
        return "folder"                                                      # its folder, nothing selected

    def for_window(self, path: Path) -> str | None:
        """`path`, for the window that is in front. Raises `ValueError` for a relative path and `FileManagerError` for one
        that reaches another computer."""
        if not path.is_absolute():                                           # nobody knows from where
            raise ValueError(f"not an absolute path: {path}")                # as on the first host
        if _leads(str(path)):                                                # not asked, not signed in to
            raise FileManagerError(ELSEWHERE)                                # by name
        return str(path)                                                     # as that system writes it

    def exists(self, path: Path) -> bool:
        """True when something is at `path` (a dangling link counts); False, with nothing asked, for a path that
        reaches another computer."""
        return not _leads(str(path.parent)) and super().exists(path)         # one look, at this computer alone


class WinDefaultApp(DefaultApp):
    """Opens one file with the person's default program, unless opening it would run it."""

    def open(self, path: Path) -> None:
        """Open the absolute `path`. Raises `DefaultAppError` with one reason when it may not be opened, and with the
        system's words when no program is set for it."""
        self.for_window(path)                                                # refused alike
        try:
            with _ready():                                                   # this thread
                os.startfile(path)                                           # what is set for its ending
        except OSError as error:                                             # nothing is, or it did not start
            raise DefaultAppError(f"no program opened it: {error.strerror}") from error  # the system's words

    def for_window(self, path: Path) -> str | None:
        """`path`, for the window that is in front, once it may be opened: a program that this process starts stays
        behind the app. Raises `DefaultAppError` with one reason when it may not."""
        reason = refusal(path)                                               # one `stat`, then its name
        if reason:                                                           # not a file to open
            raise DefaultAppError(reason)                                    # nothing starts
        return str(path)                                                     # as that system writes it


class WinFontLister(FontLister):
    """Lists fonts; installs and reads none."""

    async def monospace_families(self) -> list[str] | None:
        """The family names, each once, sorted. Raises `FontListError` when the system gives no list."""
        try:
            return _sorted_unique(await asyncio.to_thread(_of_one_width))    # some hundred fonts
        except OSError as error:                                             # not even a place to draw
            raise FontListError(f"the system gave no list of its fonts: {error.strerror}", "") from error

    async def system_monospace(self) -> str | None:
        """None: this system names no font for «monospace»; each browser has its own."""
        return None                                                          # nothing is asked


def refusal(path: Path) -> str:
    """Why `path` may not be opened with the default program, or "" when it may: where it leads, one `os.stat`, its
    kind, then its name. A path that is not there raises `DefaultAppError` with the system's words."""
    if _leads(str(path)):                                                    # nothing out there is asked
        return ELSEWHERE                                                     # by name
    try:
        mode = os.stat(path).st_mode                                         # the one look
    except OSError as error:                                                 # gone, or not reachable
        raise DefaultAppError(error.strerror or str(error)) from error       # said in the system's words
    if stat.S_ISDIR(mode):                                                   # a folder
        return FOLDER                                                        # the file manager's, not an opener's
    if not stat.S_ISREG(mode) or ntpath.isreserved(path):                    # a device, a stream, a name with a tail
        return SPECIAL                                                       # its real name is another one
    ending = ntpath.splitext(path.name)[1].lower()                           # `.txt`
    if not ending:                                                           # the system would look for a program
        return BARE                                                          # of that name
    by_name = Env().environment().get("PATHEXT", "").lower().split(";")      # more once a language is installed
    run = starts(path.name, WINDOWS) or ending in by_name or winapi.AssocIsDangerous(ending)  # any of the three says so
    return PROGRAM if run else ""                                            # run, or shown


def _selected(path: str) -> bool:
    """True when the file manager showed `path` in its folder, selected."""
    place, found = winapi.POINT(), winapi.DWORD()                            # the item's own name; what is not asked
    if winapi.SHParseDisplayName(path, None, byref(place), 0, byref(found)) < 0:  # an HRESULT: nothing is there
        return False                                                         # the folder alone then
    try:
        return winapi.SHOpenFolderAndSelectItems(place, 0, None, 0) >= 0     # the item itself, in its folder
    finally:
        winapi.CoTaskMemFree(place)                                          # its name was given to us


def _of_one_width() -> "list[str]":
    """The families whose characters are all of one width, as the system lists them, in a worker thread."""
    names: "list[str]" = []                                                  # each one once a character set

    def found(font: Any, metrics: Any, kind: int, given: int) -> int:
        """The system calls this for each; it goes on while the answer is not 0."""
        one = font.contents                                                  # there during the call alone
        name = winapi.text(one.face)                                         # its family
        if one.pitch & winapi.PITCHES == winapi.FIXED_PITCH and not name.startswith("@"):  # `@…`: turned, for columns
            names.append(name)                                               # kept
        return 1                                                             # the next one
    place, call = winapi.CreateCompatibleDC(None), winapi.FontCall(found)    # the screen's kind; kept while it runs
    try:
        winapi.EnumFontFamiliesExW(place, byref(winapi.LogFont(charset=winapi.ANY_CHARSET)), call, 0, 0)  # every family
    finally:
        winapi.DeleteDC(place)                                               # given back
    return names                                                             # not sorted yet


@contextlib.contextmanager
def _ready() -> Iterator[None]:
    """This thread made ready for an object of another program, and given back as it was."""
    said = winapi.CoInitializeEx(None, winapi.APARTMENT)                     # negative: it was ready in another way
    try:
        yield                                                                # the call
    finally:
        if said >= 0:                                                        # made ready here
            winapi.CoUninitialize()                                          # once for each
