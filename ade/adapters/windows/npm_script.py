"""What a script that npm wrote starts, read from the script itself: the program, and what stands before its arguments.

npm puts a CLI that it installed on the PATH as a batch file (`codex.cmd`), and a batch file is never run here
(`windows.run`): it reads its arguments as commands, a prompt among them. But npm writes every one of them in one shape
(`writeShim_` in its package `cmd-shim`: https://github.com/npm/cmd-shim/blob/v9.0.2/lib/index.js; the same since 4.1,
but for the place where `PATHEXT` is set), and in that shape what it starts is named:

- the package's own program (OpenCode, Claude Code: `…\\bin\\opencode.exe`);
- or Node.js with the package's own file, which asks for it in its first line (Codex: `…\\bin\\codex.js`), after the
  options that line has. The script takes the Node.js beside itself, else the one on the PATH.

So that is started, as the script would, and no command processor stands between. A script that differs from the shape
by one word is not read further: nobody knows what it does with its arguments. An update may name another file: whoever
starts one reads it again (`windows.run`).
"""
from __future__ import annotations

import os                                                                    # the script, and what it names
import re                                                                    # the shape
from dataclasses import dataclass                                            # what was read

END, MOST = ".cmd", 4096                                                     # its name's end; none is a quarter as long
_HEAD = ("@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\n"  # its folder
         "CALL :find_dp0\r\n")
_NODE = ('\r\nIF EXIST "%dp0%\\node.exe" (\r\n  SET "_prog=%dp0%\\node.exe"\r\n) ELSE (\r\n  SET "_prog=node"\r\n')
_GO = "endLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "            # no question at Ctrl+C
_NAME = r'[^"%:\r\n]+'                                                       # from the script's folder, as it stands
_RUN = rf'"%_prog%" (?P<options>[^"%&|<>^()!\r\n]*) "%dp0%\\(?P<file>{_NAME})" %\*\r\n'  # options: words, with no sign
                                                                             # that a script reads
_SHAPES = tuple(re.compile(shape) for shape in (
    re.escape(_HEAD) + rf'"%dp0%\\(?P<file>{_NAME}\.exe)"   %\*\r\n',       # the package's own program
    re.escape(f"{_HEAD}{_NODE}  SET PATHEXT=%PATHEXT:;.JS;=;%\r\n)\r\n\r\n{_GO}") + _RUN,  # Node.js: 4.1 to 9.0.0
    re.escape(f"{_HEAD}{_NODE})\r\n\r\n{_GO}set PATHEXT=%PATHEXT:;.JS;=;% & ") + _RUN))  # and since 9.0.1


@dataclass(frozen=True)
class Behind:
    """What one of them starts."""
    file: str                                                                # the package's own, by its full path
    options: tuple[str, ...] | None                                          # Node.js's own, before it; None: a program


def behind(script: str) -> Behind | None:
    """What `script`, a full path, starts; None when npm did not write it. Raises `OSError` when it cannot be read."""
    if not script.lower().endswith(END):                                     # the shape is a batch file's
        return None                                                          # never opened
    with open(script, "rb") as file:                                         # as it stands now
        text = file.read(MOST + 1).decode("utf-8", "replace")                # npm's own writing; a longer one is not
    found = next(filter(None, (shape.fullmatch(text) for shape in _SHAPES)), None)  # the whole of it, or nothing
    if found is None:                                                        # another script
        return None
    said = found.groupdict()                                                 # what it names
    own = os.path.normpath(os.path.join(os.path.dirname(script), *said["file"].split("\\")))  # one file on the disk
    return Behind(own, None if said.get("options") is None else tuple(said["options"].split()))
