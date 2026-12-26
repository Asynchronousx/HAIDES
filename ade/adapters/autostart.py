"""The desktop's autostart entry of HAIDES: `${XDG_CONFIG_HOME:-~/.config}/autostart/haides.desktop`, the
per-person entry of the XDG Autostart specification (§2.1), written, removed and read here and nowhere else (guard:
one of the writers). It starts the backend at login without a window.

    Exec=env [CLAUDE_CONFIG_DIR=<its value>] PATH=<the PATH> <interpreter> -m ade --no-window

A desktop session's processes have neither the person's `CLAUDE_CONFIG_DIR` nor `~/.local/bin` (where `claude` is)
on their PATH (both are set by an interactive shell only), so the entry carries those two values as they
are when `on` runs, taken through `Env` (the environment every `claude` the app runs gets): the config folder only
when it is set, the PATH whole. The interpreter is `sys.executable` as invoked, never resolved (a virtual
environment's `bin/python` is a link to the system's). `Path` is the folder that holds the `ade` package (`-m`
imports from the start folder, which the specification leaves unset); `TryExec` is the interpreter (an entry whose
`TryExec` is not an installed program MUST NOT be autostarted, §2.2.3); `X-Ade-Managed=true` marks it as this app's,
and `off` removes no other. `on` refuses, in words, when `ade` does not import with that interpreter from that folder.

`Exec` is written by the Desktop Entry specification's «The Exec key» (§7): `%` doubled; an argument holding a
reserved character (space, tab, newline, `"`, `'`, `\\`, `>`, `<`, `~`, `|`, `&`, `;`, `$`, `*`, `?`, `#`, `(`, `)`,
a backtick) in double quotes, with `"`, the backtick, `$` and `\\` escaped there by a backslash; then the string
escape of every value (a backslash doubled, applied before the quoting rule): one backslash is four in the file. A
program's path may not hold `=` (`env` would also read it as a variable), and no value may hold a newline or another
control character: those are refused in words.
"""
from __future__ import annotations

import os                                                                    # the file's mode, unlink
import sys                                                                   # the interpreter, as invoked
import tempfile                                                              # the temporary name beside the entry
from pathlib import Path                                                     # the entry, the folders

from ade.adapters import _process                                            # the import check, bounded
from ade.adapters._moved import moved                                        # over the old file
from ade.adapters.backend_start import FOLDER                                # the folder that holds the package
from ade.adapters.env import Env                                             # the folders and the two values
from ade.model.session import shown_path                                     # a path as `~/…` under the home

FILE_NAME = "haides.desktop"                                                 # under `<config home>/autostart`
FILE_MODE = 0o644                                                            # the desktop reads it
MANAGED = "X-Ade-Managed"                                                    # this app's mark
GROUP = "[Desktop Entry]"                                                    # the one group read and written
PROGRAM = ("-m", "ade", "--no-window")                                       # what the interpreter runs at login
CARRIED = ("CLAUDE_CONFIG_DIR", "PATH")                                      # the two values the entry carries
ON, OFF, SWITCHED_OFF, GONE, FOREIGN = "on", "off", "switched off", "interpreter gone", "foreign"  # `status`
RESERVED = frozenset(" \t\n\"'\\><~|&;$*?#()`")                              # quoted in an `Exec` argument (§7)
QUOTED_ESCAPES = frozenset('"`$\\')                                          # escaped by a backslash inside quotes
CHECK = "import ade.__main__, sys; sys.stdout.write(ade.__file__)"           # what `on` runs with the interpreter
CHECK_TIMEOUT_S, MAX_BYTES = 30.0, 64 * 1024                                 # the check's bounds; a file read whole


class AutostartRefused(ValueError):
    """`on` or `off` refused, in words; nothing was changed."""


class Autostart:
    """The entry: written by `on`, removed by `off`, read by `status`."""

    def __init__(self, env: Env, interpreter: str | None = None, folder: Path = FOLDER):
        """`interpreter` None: `sys.executable` as invoked (a test gives its own); `folder` the one `Path` names."""
        self._env, self._folder = env, folder                                # the folders; where `-m ade` imports
        self._interpreter = (sys.executable or "") if interpreter is None else interpreter  # never resolved

    def path(self) -> Path:
        """`${XDG_CONFIG_HOME:-~/.config}/autostart/haides.desktop`, read at each call."""
        return self._env.app_dirs().config.parent / "autostart" / FILE_NAME  # the app's config folder's parent

    def read(self) -> dict[str, str] | None:
        """The keys of the entry's `[Desktop Entry]` group, each value with its string escapes undone; None when
        there is no entry."""
        try:
            with self.path().open("rb") as handle:                           # read only
                text = handle.read(MAX_BYTES).decode("utf-8", "replace")     # bounded
        except (FileNotFoundError, NotADirectoryError):                      # none
            return None                                                      # off
        return _keys(text)                                                   # the group's keys

    def status(self) -> str:
        """`ON`; `OFF` (no entry); `SWITCHED_OFF` (`Hidden=true` or `X-GNOME-Autostart-enabled=false`, §2.2.1);
        `GONE` (its `TryExec` is not a program any more); `FOREIGN` (an entry this app did not write)."""
        keys = self.read()                                                   # the entry, or None
        if keys is None:                                                     # no file
            return OFF                                                       # off
        if keys.get(MANAGED) != "true":                                      # not this app's
            return FOREIGN                                                   # left as it is
        if keys.get("Hidden") == "true" or keys.get("X-GNOME-Autostart-enabled") == "false":  # switched off
            return SWITCHED_OFF                                              # by the desktop's settings
        return ON if _program(keys.get("TryExec", "")) else GONE             # its interpreter, still there?

    def said(self) -> str:
        """`status` in one line, for `ade --autostart status`."""
        state, where = self.status(), _shown(self.path(), self._env)         # the state; the entry as `~/…`
        return {ON: f"on: haides starts with the desktop, without a window ({where}).",
                OFF: "off: haides does not start with the desktop.",
                SWITCHED_OFF: f"on, but switched off in the desktop's settings ({where}): `haides --autostart on` "
                              "switches it on again.",
                GONE: f"on, but its interpreter is gone ({where}): `haides --autostart on` writes it again.",
                FOREIGN: f"an entry not written by haides is there ({where}): haides leaves it as it is."}[state]

    async def on(self) -> str:
        """Write the entry (its folder made when missing; whole, mode `FILE_MODE`) after the import check, or leave
        an identical one as it is; the words. Raises `AutostartRefused` for a value that cannot be written, an
        interpreter with which `ade` does not import from the folder, or an entry this app did not write."""
        text = entry_text(self._interpreter, self._folder, self._carried())  # refused here when it cannot be
        if self.status() == FOREIGN:                                         # another program's entry
            raise AutostartRefused(f"an entry not written by haides is there ({_shown(self.path(), self._env)}): it "
                                   "is left as it is; nothing was written")
        await self._check()                                                  # `ade` imports there, or refused
        where = _shown(self.path(), self._env)                               # the entry as `~/…`
        if _bytes(self.path()) == text.encode("utf-8"):                      # the same entry already
            return f"haides already starts with the desktop ({where}): the entry is unchanged."
        _write(self.path(), text)                                            # whole, or not at all
        return (f"haides starts with the desktop from the next login, without a window ({where}); "
                "`haides --autostart off` switches it off.")

    def off(self) -> str:
        """Remove the entry when this app wrote it; the words. Raises `AutostartRefused` for an entry it did not
        write (left as it is)."""
        state, where = self.status(), _shown(self.path(), self._env)         # what is there
        if state == OFF:                                                     # nothing to remove
            return "haides does not start with the desktop: there was no entry."
        if state == FOREIGN:                                                 # not this app's
            raise AutostartRefused(f"the entry {where} was not written by haides: it is left as it is")
        _unlink(self.path())                                                 # this app's own
        return f"haides no longer starts with the desktop: its entry was removed ({where})."

    def _carried(self) -> dict[str, str]:
        """The two values the entry carries, from the environment every `claude` the app runs gets: the config
        folder when it is set (an empty one is unset, as `Env.config_dir` reads it), the PATH whole."""
        environment = self._env.pty_environment()                            # the launcher's own, cleaned
        return {name: environment[name] for name in CARRIED if environment.get(name)}  # set and not empty

    async def _check(self) -> None:
        """`ade` imports with the interpreter from the folder, as the desktop would run it (its start folder, the two
        values and the home only), or `AutostartRefused` saying why."""
        env = {"HOME": str(self._env.home()), **self._carried()}             # what a login session would add
        if not self._folder.is_dir():                                        # nowhere to start it
            raise AutostartRefused(f"the folder {self._folder} is not there: nothing was written")
        try:
            ran = await _process.run((self._interpreter, "-c", CHECK), str(self._folder), env, CHECK_TIMEOUT_S,
                                     MAX_BYTES)                              # bounded, always reaped
        except OSError as error:                                             # no such program, or not runnable
            raise AutostartRefused(f"the interpreter {self._interpreter} could not be run "
                                   f"({error.strerror or error}): nothing was written") from None
        said = ran.stderr.decode("utf-8", "replace").strip().splitlines()    # the last line names the error
        if ran.code != 0:                                                    # did not import, or timed out
            why = said[-1] if said else f"exit code {ran.code}"              # its words
            raise AutostartRefused(f"ade does not import with {self._interpreter} from {self._folder} ({why}): "
                                   "nothing was written")
        found = Path(ran.stdout.decode("utf-8", "replace")).resolve().parents[1]  # `<folder>/ade/__init__.py`
        if found != self._folder.resolve():                                  # another copy of ade
            raise AutostartRefused(f"with {self._interpreter}, ade imports from {found}, not from {self._folder}: "
                                   "nothing was written")


def entry_text(interpreter: str, folder: Path, carried: dict[str, str]) -> str:
    """The whole entry `on` writes, or `AutostartRefused` for a value that cannot be written (a relative or empty
    interpreter, one with `=`, a newline or another control character in any value)."""
    if not interpreter or not os.path.isabs(interpreter):                    # unknown, or relative
        raise AutostartRefused(f"the interpreter's path must be absolute, not {interpreter!r}: nothing was written")
    if "=" in interpreter:                                                   # §7: no `=` in a program's path
        raise AutostartRefused(f"the interpreter's path {interpreter} holds `=`, which `Exec` does not allow: "
                               "nothing was written")
    named = {"the interpreter's path": interpreter, "the folder": str(folder), **carried}  # every value written
    for name, value in named.items():                                        # each one
        if any(ord(c) < 0x20 or ord(c) == 0x7F for c in value):             # a newline, a tab, another control
            raise AutostartRefused(f"{name} holds a newline or another control character, which a desktop entry "
                                   "cannot hold: nothing was written")
    words = ["env", *(f"{k}={v}" for k, v in carried.items()), interpreter, *PROGRAM]  # the command line
    lines = [GROUP, "Type=Application", "Name=HAIDES",
             "Comment=The HAIDES backend, started without a window; the command haides opens its window",
             "Exec=" + " ".join(exec_argument(w) for w in words), "TryExec=" + _string(interpreter),
             "Path=" + _string(str(folder)), "Terminal=false", "X-GNOME-Autostart-enabled=true", f"{MANAGED}=true"]
    return "\n".join(lines) + "\n"                                           # one key per line


def exec_argument(arg: str) -> str:
    """One argument of `Exec` as the file holds it (Desktop Entry specification, «The Exec key»)."""
    text = arg.replace("%", "%%")                                            # a literal percent sign
    if not text or any(c in RESERVED for c in text):                         # quoting required
        text = '"' + "".join("\\" + c if c in QUOTED_ESCAPES else c for c in text) + '"'  # escaped inside
    return _string(text)                                                     # then the string escape


def _string(value: str) -> str:
    """A value of type string as the file holds it: each backslash doubled (`\\\\`)."""
    return value.replace("\\", "\\\\")                                       # the one escape a path needs


def _unstring(value: str) -> str:
    """A string value read back: `\\s`, `\\n`, `\\t`, `\\r` and `\\\\` undone (the specification's five)."""
    out, rest = [], iter(value)                                              # the result; the characters
    for c in rest:                                                           # in order
        if c != "\\":                                                        # a plain character
            out.append(c)                                                    # kept
            continue                                                         # the next
        n = next(rest, "")                                                   # the escaped one
        out.append({"s": " ", "n": "\n", "t": "\t", "r": "\r", "\\": "\\"}.get(n, "\\" + n))  # undone, or kept
    return "".join(out)                                                      # the value


def _keys(text: str) -> dict[str, str]:
    """The keys of the `[Desktop Entry]` group of a desktop entry's text (comments and other groups left out)."""
    keys, inside = {}, False                                                 # the keys; within the group
    for raw in text.splitlines():                                            # each line
        line = raw.strip()                                                   # spaces around
        if line.startswith("["):                                             # a group's header
            inside = line == GROUP                                           # the one read
        elif inside and "=" in line and not line.startswith("#"):            # a key
            key, value = line.split("=", 1)                                  # at the first `=`
            keys.setdefault(key.strip(), _unstring(value.strip()))           # the first one wins
    return keys                                                              # by name


def _program(value: str) -> bool:
    """True when `value` (a `TryExec`) names a program still there: an absolute path to an executable file; a bare
    name is not judged here (this app writes only absolute ones)."""
    if not os.path.isabs(value):                                             # not this app's form
        return bool(value)                                                   # taken as present
    return os.path.isfile(value) and os.access(value, os.X_OK)               # there, and runnable


def _shown(path: Path, env: Env) -> str:
    """`path` as `~/…` when it is under the home, else whole."""
    return shown_path(str(path), [str(env.home())])                          # lexical: nothing resolved


def _bytes(path: Path) -> bytes | None:
    """The entry's bytes, or None when there is none."""
    try:
        with path.open("rb") as handle:                                      # read only
            return handle.read(MAX_BYTES + 1)                                # bounded
    except (FileNotFoundError, NotADirectoryError):                          # none
        return None                                                          # to write


def _write(path: Path, text: str) -> None:
    """Write `text` to `path` whole (a temporary name in the same folder, flushed, then moved over it), mode
    `FILE_MODE`, its folder made when missing."""
    path.parent.mkdir(parents=True, exist_ok=True)                           # `autostart`, as the desktop makes it
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")  # never `*.desktop`
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:                 # closed whatever happens
            handle.write(text)                                               # the entry
            handle.flush()                                                   # out of Python's buffer
            os.fsync(handle.fileno())                                        # onto the disk
        os.chmod(temporary, FILE_MODE)                                       # the desktop reads it
        moved(temporary, path)                                               # whole, on one file system
    except BaseException:                                                    # anything went wrong
        _unlink(Path(temporary))                                             # no temporary file left behind
        raise                                                                # the cause, as raised


def _unlink(path: Path) -> None:
    """Remove `path`; a missing file is fine."""
    try:
        os.unlink(path)                                                      # gone
    except FileNotFoundError:                                                # already gone
        pass                                                                 # nothing to remove
