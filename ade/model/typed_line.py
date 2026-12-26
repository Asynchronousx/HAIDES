"""A command line as a person types it, for the words of the window. Pure."""
from __future__ import annotations

import re                                                                    # the signs that end a quoted text
import shlex                                                                 # a value inside a shell's line

from ade.model.path_form import LINUX, WINDOWS, native                       # which system's shell; its way of a path

# Each of these ends a quoted text in PowerShell, and two of them in a row stand for one (the language's specification,
# 2.3.5.2: https://learn.microsoft.com/en-us/powershell/scripting/lang-spec/chapter-02)
_QUOTES = re.compile("['\u2018\u2019\u201a\u201b]")                          # the plain one, and four typographic ones


def with_folder(variable: str, folder: str, line: str, host: str = LINUX) -> str:
    """`line` run with `variable` naming `folder`: in PowerShell on the third system, in a POSIX shell on the others."""
    if host == WINDOWS:                                                      # no variable before a command there
        return f"$env:{variable}={_quoted(folder)}; {line}"                  # for that window from then on
    return f"{variable}={shlex.quote(folder)} {line}"                        # for that one command


def in_folder(folder: str, line: str, host: str = LINUX) -> str:
    """`line` run in `folder`, wherever the person's shell stands: in the same two shells."""
    if host == WINDOWS:                                                      # it goes there whatever its name holds
        return f"Set-Location -LiteralPath {_quoted(folder)}; {line}"        # `cd` would read `[` as a pattern
    return f"cd {shlex.quote(folder)} && {line}"                             # nothing runs when it is not there


def _quoted(folder: str) -> str:
    """A folder as PowerShell reads it whole: each quote sign in it doubled, as itself."""
    doubled = _QUOTES.sub(r"\g<0>\g<0>", native(folder, WINDOWS))            # in its own way of a path
    return f"'{doubled}'"                                                    # nothing in it is read as a word
