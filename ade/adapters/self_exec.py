"""The app run again by itself: the one module that knows whether the app is packaged, and that
answers «the command line that runs helper `<name>`» and, packaged, the client's.

From source a helper is a module run by the app's own interpreter, `[<python>, -m, <module>, …]` (as the watcher's
helper has always been started). Packaged, there is no interpreter to give `-m` to: the application's own program
runs it, `[<the app>, --helper, <name>, …]`, and `ade/__main__.py` dispatches that line to the helper's own
`main(argv)`. The helpers are one closed tuple, `HELPERS`, which the packaging reads to take each of them in.

Whether the app is packaged is read from the interpreter (`getattr(sys, "frozen", False)`: from source `sys.frozen`
does not exist); the guard lets no other module read it. Every function that depends on it takes `packaged` (None:
as this process is), so that a check gives the answer instead of building the package.
"""
from __future__ import annotations

import importlib                                                             # a helper's module, when it is asked for
import sys                                                                   # the interpreter, and whether it is frozen
from typing import Callable, Sequence                                        # a helper's `main`

HELPER_FLAG = "--helper"                                                     # `ade --helper <name> …`
HELPERS: tuple[tuple[str, str], ...] = (                                     # (name, module): closed
    ("watch", "ade.adapters._watch_helper"),                                 # the recursive watcher
    ("folder-dialog", "ade.adapters.macos._folder_dialog_osascript"),        # the second host's folder dialog
)


class UnknownHelper(LookupError):
    """No helper of that name: the message names the ones there are."""


def is_packaged() -> bool:
    """True inside the packaged application (a frozen interpreter), False from source."""
    return bool(getattr(sys, "frozen", False))                               # absent from source


def helper_module(name: str) -> str:
    """The module of helper `name`; `UnknownHelper` for any other name."""
    for known, module in HELPERS:                                            # the closed tuple
        if known == name:                                                    # this one
            return module                                                    # its module
    raise UnknownHelper(f"no helper {name!r}: the helpers are {', '.join(n for n, _ in HELPERS)}")


def helper_argv(name: str, packaged: bool | None = None) -> list[str]:
    """The command line that runs helper `name`, its own arguments to follow: `[<python>, -m, <module>]` from
    source, `[<the app>, --helper, <name>]` packaged (`packaged` None: as this process is)."""
    module = helper_module(name)                                             # refused before anything
    if is_packaged() if packaged is None else packaged:                      # no interpreter to give `-m` to
        return [sys.executable, HELPER_FLAG, name]                           # the app runs it itself
    return [sys.executable, "-m", module]                                    # the app's own interpreter


def client_argv(packaged: bool | None = None) -> list[str] | None:
    """The client's command line (`ade <command> …`, its words to follow), for the launcher the shell's mode writes
    for its sessions: `[<the app>]` packaged (the frozen program reaches `ade/cli/ade.py`), None from
    source (the client is the `ade` of whoever runs it: no launcher). `packaged` None: as this process is. An
    interpreter that cannot name itself gives an empty program, which the launcher refuses."""
    if is_packaged() if packaged is None else packaged:                      # the app runs the client itself
        return [sys.executable or ""]                                        # None or "" when it cannot say
    return None                                                              # from source: nothing to write


def helper_main(name: str) -> Callable[[Sequence[str]], int]:
    """Helper `name`'s own `main(argv)`, its module imported now (no other helper's is); `UnknownHelper` for any
    other name."""
    return importlib.import_module(helper_module(name)).main                 # as `-m` would run it
