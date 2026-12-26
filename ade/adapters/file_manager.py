"""The only module that shows a file in the desktop's file manager: the item selected in its folder, else the folder.

First the desktop is asked over the session bus (`gdbus call … org.freedesktop.FileManager1.ShowItems`, the
freedesktop.org «File Manager DBus Interface»: «the file manager is supposed to select the passed items within their
respective parent folders»), with the path as a `file://` address, percent-encoded, so no quote or backslash ever
reaches the list's text; `gdbus` is bounded by its own `--timeout` and waited for at most `_WAIT_S`. When that
cannot be done (no `gdbus`, an error, the bound passed), the parent folder is opened alone with `xdg-open`, started
apart and never waited for (`adapters/spawn`). Both are argument lists, never a shell line; neither child reads or
writes anything of ours, and each gets the process's own environment (`adapters/env` cleaned it at start).

`exists` is the one look at a path outside the session's checkout: one `lstat`, which follows no final link and opens,
reads and lists nothing. It is the same on every host; `reveal` is the first host's (`adapters/hosted`). `for_window`
says whether the app's own window has to show a path itself: not here, where the desktop brings its file manager forward.
"""
from __future__ import annotations

import os                                                                    # the one `lstat`
import subprocess                                                            # the desktop's call, bounded
from pathlib import Path                                                     # what is shown

from ade.adapters.spawn import spawn                                         # the folder alone, started apart

_SHOW_ITEMS = ("gdbus", "call", "--session", "--timeout", "2", "--dest", "org.freedesktop.FileManager1",
               "--object-path", "/org/freedesktop/FileManager1", "--method",
               "org.freedesktop.FileManager1.ShowItems")                     # the desktop's call, before its two values
_WAIT_S = 3.0                                                                # the call is waited for this long at most
_OPENER = "xdg-open"                                                         # the folder in the person's file manager


class FileManagerError(RuntimeError):
    """Nothing could be shown: neither the desktop's call nor `xdg-open` could be started."""


class FileManager:
    """Shows paths in the person's file manager; never opens a file itself. `home` is the home folder, as the
    launcher read it, from which a `~/…` path is read."""

    def __init__(self, home: str):
        """Nothing is started until `reveal`."""
        self.home = home                                                     # a plain value, read by the use case

    def reveal(self, path: Path) -> str:
        """Show the absolute `path` selected in its folder (`"item"`), else open its folder alone (`"folder"`).
        Raises `ValueError` for a relative path and `FileManagerError` when nothing could be started."""
        line = [*_SHOW_ITEMS, f"['{path.as_uri()}']", ""]                    # the address; an empty startup id
        if self._asked(line):                                                # the desktop selected it
            return "item"                                                    # done
        try:
            spawn([_OPENER, str(path.parent)])                               # the folder, never the file
        except OSError as error:                                             # `xdg-open` missing too
            raise FileManagerError(f"no file manager could be started: {_OPENER}: {error.strerror}") from error
        return "folder"                                                      # its folder, nothing selected

    def for_window(self, path: Path) -> str | None:
        """`path` as the app's own window is to show it, on a host where a file manager comes forward only for the program
        in front; None where `reveal` does it, whoever asks. Refused as `reveal` refuses it."""
        return None                                                          # the desktop's call is enough

    def exists(self, path: Path) -> bool:
        """True when something is at `path` (a dangling link counts): one `lstat`, nothing else."""
        try:
            os.lstat(path)                                                   # the one look
        except OSError:                                                      # missing, or not reachable
            return False                                                     # not there
        return True                                                          # there

    @staticmethod
    def _asked(line: list[str]) -> bool:
        """True when the desktop's call ran and answered 0; False when it could not start, failed or hung (killed
        and reaped by `subprocess.run` at the bound)."""
        try:
            done = subprocess.run(line, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=_WAIT_S)  # bounded, waited for
        except (OSError, subprocess.TimeoutExpired):                         # no `gdbus`, or no answer in time
            return False                                                     # the folder alone then
        return done.returncode == 0                                          # selected
