"""The only module that opens a file with the desktop's default program: `xdg-open <absolute path>`, started apart
(`adapters/spawn.start`), one argument, never a shell line. The path is absolute, so it can never read as an option.

Before the start, one `os.stat` of the path decides whether it may be opened at all: a folder, a FIFO, a device, a
socket and a launcher (a name ending in `.desktop`) are refused with this module's own error and nothing starts: what
a desktop's opener would do with them is not relied on. A file with an execute bit is opened only when it is text: a
script (the person's hooks, mode 755, refused until 13 Dec) opens in whatever the desktop opens its type with, while a
program that is not text is refused. «Not text» is a NUL byte among its first 8000 bytes, read once, and only for a
file with an execute bit; the read opens without blocking and looks again at what it opened, so a file swapped for a
FIFO after the `stat` is refused, never waited on. A UTF-16 text file holds NUL bytes, so one that can run is refused
as a program: the known limit of the rule.

After the start the opener's answer is waited for at most `WAIT_S`: 0 is opened; another code is this module's error,
in words carrying the code and its meaning in `man xdg-open`; an opener still running at the bound counts as opened
(a desktop's opener may stay in the foreground) and is reaped whenever it ends. The use case hands this module a path
it confined to the session's checkout already.
"""
from __future__ import annotations

import os                                                                    # the one `stat`; the one read
import stat                                                                  # what kind of file it is
import subprocess                                                            # the opener's answer, bounded
from pathlib import Path                                                     # what is opened

from ade.adapters.spawn import start                                         # started apart, reaped, handed back

_OPENER = "xdg-open"                                                         # the desktop's default program for a file
_LAUNCHER = ".desktop"                                                       # a launcher's name ends so, any case
_ANY_EXECUTE = 0o111                                                         # the execute bit of owner, group, others
_PROBE = 8000                                                                # the bytes read to tell text from a program
WAIT_S = 2.0                                                                 # how long the opener's answer is waited for
_MEANINGS = {1: "error in command line syntax", 2: "the file does not exist",  # `man xdg-open`, EXIT CODES
             3: "a required tool could not be found", 4: "the action failed"}
FOLDER = "is a folder"                                                       # the refusals' words, one each
SPECIAL = "is not a regular file"                                            # a FIFO, a device, a socket
PROGRAM = "is a program, which is not started from here"                     # not text and can run, or a launcher


class DefaultAppError(RuntimeError):
    """Nothing was opened: the path may not be opened this way, no opener could be started, or it answered a
    failure."""


class DefaultApp:
    """Opens one plain file, or a text file that can run, with the person's default program."""

    def open(self, path: Path) -> None:
        """Open the absolute `path` with `xdg-open`, its answer waited for at most `WAIT_S`. Raises `DefaultAppError`
        with one reason when the path may not be opened (`refusal`), when `xdg-open` cannot be started, or when it
        answers a code other than 0 within the bound."""
        reason = refusal(path)                                               # one `stat`, perhaps one read
        if reason:                                                           # not a file to open
            raise DefaultAppError(reason)                                    # nothing starts
        try:
            proc = start([_OPENER, str(path)])                               # two arguments, no shell
        except OSError as error:                                             # `xdg-open` missing, or not runnable
            raise DefaultAppError(f"no default program could be started: {_OPENER}: {error.strerror}") from error
        code = _answer(proc)                                                 # its end, or 0 at the bound
        if code:                                                             # it said nothing opened
            raise DefaultAppError(unopened(code))                            # in words carrying the code

    def for_window(self, path: Path) -> str | None:
        """The path when only the app's own window can bring the program that opens it to the front, looked at as `open`
        looks at it; None where the program comes forward by itself: here."""
        return None                                                          # `open` does it


def _answer(proc: subprocess.Popen) -> int:
    """The opener's exit code within `WAIT_S`, or 0 when it still runs then (opened; the reaper of `adapters/spawn`
    waits for its end beside this wait)."""
    try:
        return proc.wait(timeout=WAIT_S)                                     # its end, bounded
    except subprocess.TimeoutExpired:                                        # still in the foreground
        return 0                                                             # counted as opened


def unopened(code: int) -> str:
    """The words of an opener that answered `code`: the code, then its meaning in `man xdg-open` for 1–4."""
    meaning = _MEANINGS.get(code)                                            # the manual's words, when it gives them
    return f"no program opened it: {_OPENER} answered {code}" + (f" ({meaning})" if meaning else "")  # the words


def refusal(path: Path) -> str:
    """Why `path` may not be opened with the default program, or "" when it may: one `os.stat` (links followed),
    then its kind, its name and, only with an execute bit, its first bytes. A path that is not there, or a file that
    cannot be read, raises `DefaultAppError` with the system's words."""
    try:
        mode = os.stat(path).st_mode                                         # the one look
    except OSError as error:                                                 # gone, or not reachable
        raise DefaultAppError(error.strerror or str(error)) from error       # said in the system's words
    if stat.S_ISDIR(mode):                                                   # a folder
        return FOLDER                                                        # the file manager's, not an opener's
    if not stat.S_ISREG(mode):                                               # a FIFO, a device, a socket
        return SPECIAL                                                       # never handed on
    if path.name.lower().endswith(_LAUNCHER):                                # a launcher
        return PROGRAM                                                       # never started from here
    if mode & _ANY_EXECUTE:                                                  # it can run: text or a program
        return _program(path)                                                # its first bytes decide
    return ""                                                                # a plain file


def _program(path: Path) -> str:
    """For a file with an execute bit: `PROGRAM` when a NUL byte is among its first `_PROBE` bytes (not text),
    `SPECIAL` when what was opened is no longer a regular file, "" for text (an empty file too). One open without
    blocking, one read; a failure raises `DefaultAppError` with the system's words."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)                      # never waits, even on a FIFO
    except OSError as error:                                                 # gone, or not readable
        raise DefaultAppError(error.strerror or str(error)) from error       # said in the system's words
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):                           # swapped since the `stat`
            return SPECIAL                                                   # never read
        head = os.read(fd, _PROBE)                                           # its first bytes, once
    except OSError as error:                                                 # unreadable
        raise DefaultAppError(error.strerror or str(error)) from error       # said in the system's words
    finally:
        os.close(fd)                                                         # closed whatever happened
    return PROGRAM if b"\0" in head else ""                                  # a program, or text
