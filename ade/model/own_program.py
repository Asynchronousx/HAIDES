"""How a session runs `haides`: by its bare name, which every shell reads the same way, with the place of the program told
after it in words: a session's shell may set a PATH of its own, or find the other HAIDES of this computer. The session
then writes that path as its own shell wants it (sh, cmd and PowerShell quote in three ways). Where the path itself
stands in a command, HAIDES has quoted it (`command`). Pure.
"""
from __future__ import annotations

import re                                                                    # what no shell breaks
import shlex                                                                 # the quotes of sh
from typing import NamedTuple                                                # what is known

NAME = "haides"                                                              # as it is typed
WHOLE = re.compile(r"[\w@%+=:,./~-]+", re.ASCII)                             # what the third host's shells keep whole


class Program(NamedTuple):
    """Where it is."""
    path: str = NAME                                                         # the whole path; the name alone: not known
    windows: bool = False                                                    # its shells have no `<<`


def command(program: Program) -> str:
    """Its path as it stands in a command, between quotation marks where a shell would break it in two: on a Mac it
    always holds a space. PowerShell also wants an `&` before them; sh and cmd do not know that sign so."""
    if not program.windows:
        return shlex.quote(program.path)
    return path if WHOLE.fullmatch(path := _path(program)) else f'"{path}"'


def _path(program: Program) -> str:
    """Its path as every shell there reads it: on the third host with `/`. Git Bash, in which Claude Code runs its
    commands there (https://code.claude.com/docs/en/setup), takes a `\\` outside quotation marks for a sign of its own
    and drops it: `C:UsersoneAppData…: command not found`. PowerShell takes both."""
    return program.path.replace("\\", "/") if program.windows else program.path


def place(program: Program) -> str:
    """What follows a line that holds the bare name. No sign of any shell's in it."""
    return "" if program.path == NAME else f". Where the name {NAME} is not found, it is the program {_path(program)}"
