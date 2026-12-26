"""The one writer of the log: events, errors, the commands run without their prompt text, and each
outside command with its caller, kind and outcome.

`event` takes a closed list of field names, so that «never terminal bytes, prompts, key text, file contents or diff
text» is one test. A command line is logged as `argv`, and only through `CommandLine.redacted()`.
"""
from __future__ import annotations

import datetime                                                              # the instant as text (no clock read here)
import json                                                                  # one JSON object per line
import os                                                                    # the file's mode at creation
import re                                                                    # the shape of an event's kind
from collections.abc import Sequence                                         # a list value

from ade.adapters.clock import Clock                                         # the wall clock (guard: the one reader)
from ade.adapters.env import Env                                             # where the log's folder is
from ade.model.command_line import PROMPT_MARK                               # what a logged line shows for a prompt

FIELDS = frozenset({"argv", "caller", "code", "cols", "command", "command_kind", "count", "cwd", "error", "ms", "name",
                    "outcome", "page", "path", "pid", "port", "reason", "rows", "session", "setting", "size", "state",
                    "status", "version"})                                    # the closed list; a new name enters here
FILE_NAME = "haides.log"                                                     # under the data folder
_KIND = re.compile(r"[a-z][a-z0-9_.-]{0,63}")                                # a kind is a word of the code, never text
_SCALARS = (str, int, float, bool, type(None))                               # what a field may hold, or a list of them
_CLOCK = Clock()                                                             # the instant of each line


class LogFieldError(ValueError):
    """A field outside the closed list: refused, so that nothing unlisted can reach the log."""


def _plain(name: str, value: object) -> object:
    """A field's value as it is written: a scalar, a path as text, or a list of scalars. Bytes (a terminal's or a
    file's) and any other object are refused, so that nothing but plain values reaches the log."""
    if isinstance(value, (bytes, bytearray, memoryview)):                    # a terminal's or a file's bytes
        raise LogFieldError(f"field {name!r}: bytes are never logged")       # refused: the message says why
    if isinstance(value, os.PathLike):                                       # a path
        return os.fspath(value)                                              # as text
    if isinstance(value, _SCALARS):                                          # a plain value
        return value                                                         # as it is
    if isinstance(value, Sequence) and all(isinstance(item, _SCALARS) for item in value):  # a list of plain values
        return list(value)                                                   # as a JSON array
    raise LogFieldError(f"field {name!r}: a {type(value).__name__} is not a plain value")  # anything else


def _checked_argv(value: object) -> object:
    """A command line may carry nothing after its bare `--` but `PROMPT_MARK`: the prompt is never logged."""
    items = list(value) if isinstance(value, Sequence) and not isinstance(value, str) else []  # the line's words
    if "--" in items and items[items.index("--") + 1:] != [PROMPT_MARK]:     # a prompt part that is not redacted
        raise LogFieldError("field 'argv': a prompt after `--` is logged only as " + PROMPT_MARK)
    return value                                                             # nothing to hide


def _validated(kind: str, fields: dict[str, object]) -> dict[str, object]:
    """The fields as they are written, or `LogFieldError` naming what is refused (the fake log uses it too)."""
    if not isinstance(kind, str) or not _KIND.fullmatch(kind):               # a kind is a short word
        raise LogFieldError(f"kind {kind!r}: a lowercase word of the code, never text")
    unknown = sorted(set(fields) - FIELDS)                                   # names outside the closed list
    if unknown:                                                              # refused as a whole: nothing is written
        raise LogFieldError(f"fields outside the closed list: {unknown}")    # named
    if "argv" in fields:                                                     # a command line
        _checked_argv(fields["argv"])                                        # its prompt, if any, is redacted
    return {name: _plain(name, value) for name, value in fields.items()}     # each value plain


class Log:
    """One JSON line per event, appended under the app's data folder."""

    def __init__(self, env: Env):
        """Nothing is opened until the first event."""
        self._env = env                                                      # `app_dirs().data` holds the file

    def event(self, kind: str, **fields: object) -> None:
        """Append one line: the wall-clock instant, `kind`, and the fields. Raises `LogFieldError` for a field
        that is not in `FIELDS`; a disk that takes no line is no reason for what was done to fail."""
        values = _validated(kind, fields)                                    # refused before anything is opened
        at = datetime.datetime.fromtimestamp(_CLOCK.now(), datetime.UTC)     # the instant, in UTC
        line = json.dumps({"at": at.isoformat(timespec="milliseconds"), "kind": kind, **values},
                          ensure_ascii=False, separators=(",", ":")) + "\n"  # one line, no newline inside
        folder = self._env.app_dirs().data                                   # resolved at each event
        try:
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)                # the app's own folder
            fd = os.open(folder / FILE_NAME, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)  # private to the person
            with os.fdopen(fd, "a", encoding="utf-8") as handle:                 # closed whatever happens
                handle.write(line)                                               # one write: one whole line
        except OSError:                                                      # a full disk, say: what was done is done
            return                                                           # and nothing of it fails for its line
