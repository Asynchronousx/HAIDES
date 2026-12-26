"""Where Claude Code's command is on the second host when no PATH says so: the folders of its two installers whose place
is written down, looked in after every folder of the PATH.

An app started from the desktop there gets the system's short PATH, which holds neither; the login shell's holds the
right one (`adapters/login_env`), unless that shell gives no answer in time. The native installer keeps its command in
`~/.local/bin`, as on the first host (Claude Code's setup page). Homebrew links the program of a cask into `bin` under
its own folder, `/opt/homebrew` by default (its pages «Installation» and «Cask Cookbook»; the cask `claude-code`). npm's
place depends on how Node was installed: it is written nowhere, so it is not guessed here.
"""
from __future__ import annotations

import os                                                                    # the list's separator, the default one
from pathlib import Path                                                     # the home

NATIVE = Path(".local", "bin")                                               # under the home: the native installer's
HOMEBREW = Path("/opt/homebrew/bin")                                         # Homebrew's, by default


def with_places(path: str | None, home: Path) -> str:
    """The PATH `path` as given (None: the list a program is looked for in when an environment has no PATH), then each
    of the two folders it does not hold."""
    given = (os.defpath if path is None else path).split(os.pathsep)         # every entry, in order
    places = (str(home / NATIVE), str(HOMEBREW))                             # as entries of the list
    return os.pathsep.join([*given, *(place for place in places if place not in given)])  # the person's own first
