"""The client's launcher: one small script, `<folder>/haides`, that runs the client (`haides <command> …`)
for the sessions of the packaged app. Packaged, there is no `haides` on anyone's `PATH`: the client is the frozen backend
itself (`<the app> <command> …` reaches `ade/cli/ade.py`), and this file gives it that NAME. The shell's mode writes
it at each start, after the login shell's environment is read, and puts its folder first on the `PATH` of everything
the backend runs (`ade/shell_mode.py`). From source nothing is written (`self_exec.client_argv` is None).

The script's form is fixed:

    #!/bin/sh
    [ -e <the program> ] || { printf '%s\\n' '<GONE_LINE>' >&2; exit 2; }
    exec <every word of the command line> "$@"

each word quoted with `shlex.quote` (a path may hold a space or a quote). A program that is gone (an AppImage's files
live under a mount that goes with the app) says `GONE_LINE` on standard error and ends with `GONE_CODE`, the client's
own code for «no backend runs» (`EXIT_NO_BACKEND`, `ade/cli/ade.py`). A program that goes between the test and the
`exec` gives the shell's own message and code: accepted.

It is written as the settings file is (`settings_store._write`): a temporary file of a unique name in the same folder,
removed on any failure, renamed over the old one; the folder made 0700 when this module makes it, the file's mode set
to 0755 on its descriptor before the rename, whatever the umask. One of the modules that write files (guard).

Nothing here is said in the log: `write` RETURNS what happened (`Outcome`), and its caller says it once. A failure
leaves nothing usable: an empty or relative program; a folder whose path holds the `PATH` separator (it could not be
one entry); a folder that cannot be made or written (the error's type name); a launcher that cannot be run once
written (a folder mounted noexec: a shell would then silently run the NEXT `haides` on the `PATH`).

On the third host no script is found by a name: there the packaged program itself is called `haides`, and what goes on
the `PATH` is its own folder (`windows/client_launcher.py`, `Outcome.folder`).
"""
from __future__ import annotations

import os                                                                    # the folder, the descriptor, the rename
import shlex                                                                 # each word as the shell reads it back
import tempfile                                                              # the temporary name beside the file
from dataclasses import dataclass                                            # what happened
from pathlib import Path                                                     # the folder
from typing import Sequence                                                  # the client's command line

from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.env import APP_NAME                                        # the launcher's name: `haides`
from ade.model.login_env import SEPARATOR                                    # between a PATH's entries

WRITTEN, NONE, FAILED = "written", "none", "failed"                          # an outcome's states
OWN = "own"                                                                  # the app's own program has the name
NO_ABSOLUTE_PROGRAM = "no absolute program"                                  # an empty or relative program
SEPARATOR_IN_FOLDER = "separator in folder"                                  # a `:` in the folder's path
NOEXEC = "noexec"                                                            # written, and cannot be run there
GONE_CODE = 2                                                                # `ade/cli/ade.py`'s EXIT_NO_BACKEND
GONE_LINE = ("haides: the app that wrote this command is not running, or was moved or removed: "
             "start the app, then run the command again")                    # the one line, no path in it
FILE_MODE = 0o755                                                            # run by its name, read by anyone
FOLDER_MODE = 0o700                                                          # the app's own folder


@dataclass(frozen=True)
class Outcome:
    """What `write` did: `state` (`WRITTEN`, `NONE`, `FAILED`, or `OWN` where nothing has to be written) and, with
    `FAILED` only, `error`, the kind of failure (an error's type name or one of this module's words), never a path or a
    value; `folder`, for the `PATH` and never for the log, where it is not the one that was asked for."""
    state: str                                                               # written, none, failed or own
    error: str | None = None                                                 # with a failure only
    folder: Path | None = None                                               # with `OWN` only

    def fields(self) -> dict[str, str]:
        """The log event's fields: `state`, and `error` with a failure."""
        return {"state": self.state} if self.error is None else {"state": self.state, "error": self.error}


def write(folder: Path, argv: Sequence[str] | None) -> Outcome:
    """Write `<folder>/haides`, the launcher of the client command line `argv` (its words, the program first); `NONE`
    with nothing written when `argv` is None (from source); `FAILED` with its kind, nothing left to run, otherwise.
    Raises nothing for a file or a folder that cannot be written."""
    if argv is None:                                                         # from source: the `haides` of whoever runs it
        return Outcome(NONE)                                                 # nothing written
    if not argv or not argv[0] or not os.path.isabs(argv[0]):                # `sys.executable` may be either
        return Outcome(FAILED, NO_ABSOLUTE_PROGRAM)                          # nothing written
    if SEPARATOR in str(folder):                                             # it would split into two PATH entries
        return Outcome(FAILED, SEPARATOR_IN_FOLDER)                          # nothing written
    launcher = folder / APP_NAME                                             # `<folder>/haides`
    try:
        _made(folder)                                                        # 0700 when made here
        _replaced(launcher, _script(argv).encode("utf-8", "surrogateescape"))  # whole, or the old one kept
    except (OSError, ValueError) as error:                                   # cannot be made or written; a bad name
        return Outcome(FAILED, type(error).__name__)                         # never its path
    if not os.access(launcher, os.X_OK):                                     # a folder mounted noexec
        _removed(launcher)                                                   # nothing that looks runnable is left
        return Outcome(FAILED, NOEXEC)                                       # the PATH must not name it
    return Outcome(WRITTEN)                                                  # run by its name from now on


def _script(argv: Sequence[str]) -> str:
    """The launcher's text for the command line `argv` (the module's fixed form)."""
    program, words = shlex.quote(argv[0]), " ".join(shlex.quote(word) for word in argv)  # each word quoted
    return (f"#!/bin/sh\n"                                                   # run by the system's shell
            f"[ -e {program} ] || {{ printf '%s\\n' {shlex.quote(GONE_LINE)} >&2; exit {GONE_CODE}; }}\n"
            f"exec {words} \"$@\"\n")                                        # the client, with every argument


def _made(folder: Path) -> None:
    """`folder` made with `FOLDER_MODE` whatever the umask when it is not there; one that is there is left as it is
    (a file of that name fails at the write that follows)."""
    folder.parent.mkdir(parents=True, exist_ok=True, mode=FOLDER_MODE)       # the data folder: the log's, usually
    try:
        os.mkdir(folder, FOLDER_MODE)                                        # made here
    except FileExistsError:                                                  # there already, of whatever kind
        return                                                               # never changed
    os.chmod(folder, FOLDER_MODE)                                            # the umask took nothing


def _replaced(path: Path, data: bytes) -> None:
    """Write `data` to a temporary name of its own in `path`'s folder, mode `FILE_MODE` on the descriptor, flushed to
    disk, then renamed over `path`; the temporary file is removed on any failure (the old `path` stays whole)."""
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # unique, mode 0600
    try:
        with os.fdopen(fd, "wb") as handle:                                  # closed whatever happens
            handle.write(data)                                               # the whole script
            handle.flush()                                                   # out of Python's buffer
            os.fchmod(handle.fileno(), FILE_MODE)                            # 0755, the umask aside
            os.fsync(handle.fileno())                                        # onto the disk
        moved(temporary, path)                                               # atomic on one file system
    except BaseException:                                                    # anything went wrong
        _removed(Path(temporary))                                            # no temporary file is left behind
        raise                                                                # the cause, as raised


def _removed(path: Path) -> None:
    """`path` removed when it can be: one already gone is fine, and a removal that fails raises nothing (the error
    that led here is the one said)."""
    try:
        os.unlink(path)                                                      # gone
    except OSError:                                                          # already moved or gone, or refused
        pass                                                                 # nothing more can be done
