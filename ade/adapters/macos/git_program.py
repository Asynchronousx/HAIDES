"""Which program stands for git on the second host.

That system has a `/usr/bin/git` from the start, and it is no git: it hands each call on to the one in the developer tools.
Where nobody installed those, it opens a window of the system's that offers to install them, at every call (seen on GitHub's
macOS 26, `tests/macos/lab_git.py`), and the app asks git by itself, every few seconds, about each folder it shows. So the
stand-in is never started here: `xcode-select -p` says where the tools are, or that there are none, without a window
(its manual: «Prints the path to the currently selected developer directory»), and the tools' own git is run from there.

Any other git on the PATH, a package manager's for one, is an ordinary program: it is started by its name, as on the first
host. Tools that are installed while the app runs are found by themselves: «none» is asked again after `AGAIN_S`.
"""
from __future__ import annotations

import asyncio                                                               # the disk in a thread; the loop's clock
import errno                                                                 # how «no such file» is numbered
import os                                                                    # whether a program is there
from typing import Mapping                                                   # an environment

from ade.adapters import _process                                            # the PATH's lookup; one bounded run
from ade.adapters.git_reader import EXECUTABLE, GitMissing, GitProgram       # git's name, none of it, the first half

STAND_IN = "/usr/bin/git"                                                    # the system's own, which is no git
SELECT = "/usr/bin/xcode-select"                                             # the system's, never the PATH's
WITHIN = "usr/bin/git"                                                       # git's place in the developer tools
TIMEOUT_S, MAX_BYTES = 5.0, 4096                                             # it answers in milliseconds, one line
AGAIN_S = 10.0                                                               # how long «there is none» is believed


class MacGitProgram(GitProgram):
    """`GitProgram` that never starts the stand-in."""

    def __init__(self):
        """Nothing asked yet."""
        self._tools: str | None = None                                       # the tools' own git, once it was found
        self._again = 0.0                                                    # when «none» is asked again, on the loop's clock

    async def now(self, environ: Mapping[str, str]) -> str:
        """The word itself for any git but the stand-in; for the stand-in the developer tools' own git, by its whole path;
        `GitMissing` when there are no tools."""
        if await asyncio.to_thread(_process.installed, EXECUTABLE, environ) != STAND_IN:  # as a run would find it
            return EXECUTABLE                                                # an ordinary program, or none: the run says so
        if self._tools is None or not await asyncio.to_thread(_runs, self._tools):  # not known, or the tools were removed
            self._tools = await self._told(environ)                          # as things stand
        if self._tools is None:                                              # no tools
            raise GitMissing(errno.ENOENT, "no developer tools", STAND_IN)   # nothing was started
        return self._tools                                                   # never the stand-in

    async def _told(self, environ: Mapping[str, str]) -> str | None:
        """The place of the tools' own git, where `xcode-select` says that the tools are; None when it names none, or when
        it was asked a moment ago. Tools with no git in them (an upgrade of the system may leave them so) are none as well:
        the run finds no such program."""
        clock = asyncio.get_running_loop().time                              # it never goes back
        if clock() < self._again:                                            # asked a moment ago
            return None                                                      # there was none
        try:
            ran = await _process.run((SELECT, "-p"), None, environ, TIMEOUT_S, MAX_BYTES)  # it reads, and opens nothing
        except OSError:                                                      # a system without it
            ran = _process.Ran(None, b"", b"", False)                        # it says nothing
        self._again = clock() + AGAIN_S                                      # its answer is believed until then
        found = os.path.join(os.fsdecode(ran.stdout.rstrip(b"\n")), WITHIN)  # `<the tools>/usr/bin/git`
        return found if ran.code == 0 and os.path.isabs(found) else None     # it named a folder, or it did not


def _runs(path: str) -> bool:
    """Whether `path` is a program that can be started."""
    return os.path.isfile(path) and os.access(path, os.X_OK)                 # read on the disk
