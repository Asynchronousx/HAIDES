"""What is said while a checkout cannot be watched, and whether it is worth trying again. Pure.

The watcher's own words stay for the pointer; the note says in plain ones what is so: Files and the Diff tab are read
again on the clock, how often, and that the watch is tried again by itself. Two reasons are told apart. The system lets
one account watch only so much at a time, all its programs together: with many of them at it, sessions of coding CLIs
too, the next is refused until one ends. And a folder with too many folders in it (a home) is never watched: another try
would only count them again.
"""
from __future__ import annotations

from typing import NamedTuple                                                # what is said, and what follows

from ade.model.path_form import LINUX                                        # whose settings can be named
from ade.model.settings import COUNTS_TICK_S, WATCH_AGAIN_S, WATCH_MAX_DIRS  # how often; the bound of folders

_LIMIT = ("os error 24", "os error 28", "errno 24", "errno 28", "watch limit reached")  # EMFILE, ENOSPC of inotify, as
#                                                                              the watcher and the system write them
_TOO_LARGE = f"more than {WATCH_MAX_DIRS:,} folders"                         # the helper's own refusal
_READ = f"Files and the Diff tab are read again every {COUNTS_TICK_S:g} s"   # what goes on meanwhile
_AGAIN = f"{_READ}, and the watch is tried again every {WATCH_AGAIN_S:g} s"   # and what comes
_SETTINGS = ("more can be allowed by the system's settings fs.inotify.max_user_instances (programs at once) and "
             "fs.inotify.max_user_watches (folders at once)")                # where a person can allow more


class Lost(NamedTuple):
    """A watch that could not start, or ended."""
    message: str                                                             # for the tab
    raw: str                                                                 # under the pointer
    again: bool                                                              # whether another try can do better


def lost(why: str, host: str = LINUX) -> Lost:
    """What is said of `why`, the watcher's own words; `host`: the system they come from."""
    if why.startswith(_TOO_LARGE):                                           # as large at the next try
        return Lost(f"this folder is too large to be watched: {_READ}", why, False)
    if host == LINUX and any(sign in why.lower() for sign in _LIMIT):        # no place left, for now
        return Lost(f"too many programs watch files at once on this computer: {_AGAIN}", f"{_SETTINGS}\n{why}", True)
    return Lost(f"the checkout cannot be watched: {_AGAIN}", why, True)
