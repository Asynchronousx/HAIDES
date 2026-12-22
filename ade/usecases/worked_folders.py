"""The checkouts a session worked in besides its own: the other folders of the Files switch (`usecases.worktree`).

From the folders of its worked paths (`model.worked_folders.candidates`), in order of first work: each folder is
resolved on disk (a folder gone is skipped, so a removed checkout leaves at the next read); one under a temporary
folder or the ignored ones (resolved once), under a top already found in this read or under a worktree of the
session's repository is skipped without a look; any other is looked up by `Locator.checkout_of`, once per folder: a top
is kept for the backend's life, «none» until the next selection (`forget_none`). Only a checkout is ever listed
(`model.worked_folders.keep`), the first `WORKED_FOLDERS_MAX`. At most `PROBE_MAX` folders are looked up in one read;
the rest at the next. These are the folders of whatever files a session read, so no git is run for them, ever: the disk
says which checkout each lies in (`adapters.git_place`).
"""
from __future__ import annotations

from typing import Sequence                                                  # folders

from ade.adapters.fs_reader import FsReader                                  # a folder resolved
from ade.model.paths import is_inside                                        # whole segments, `..` folded
from ade.model.worked_folders import TEMP_FOLDERS, WORKED_FOLDERS_MAX, keep  # the rules
from ade.usecases._checkout import Locator                                   # a folder's checkout

PROBE_MAX = 40                                                               # folders looked up in one read, at most


class WorkedFolders:
    """The tops found per folder and the folders with none; asked by `Worktrees` for one row at a time."""

    def __init__(self, locator: Locator, fs: FsReader):
        """Nothing asked until `read`."""
        self._locator, self._fs = locator, fs                                # the top of a folder; the disk
        self._tops: dict[str, str] = {}                                      # resolved folder → its top: for good
        self._none: set[str] = set()                                         # resolved folders outside any checkout
        self._ignored: tuple[str, ...] | None = None                         # as given and resolved, once

    def forget_none(self) -> None:
        """A selection: every folder found outside a checkout is asked about again at its next read."""
        self._none.clear()                                                   # a clone made since is found

    async def ignored(self, given: Sequence[str]) -> tuple[str, ...]:
        """`given` as written and, once, each resolved on disk (one that cannot be resolved stays as written)."""
        if self._ignored is None:                                            # not resolved yet
            found = list(given)                                              # as written
            for path in given:                                               # each, resolved
                found.append(await self._real(path) or path)                 # gone: as written
            self._ignored = tuple(dict.fromkeys(found))                      # each spelling once
        return self._ignored                                                 # the first answer, kept

    async def read(self, folders: Sequence[str], ignored: Sequence[str], own_root: str,
                   trees: Sequence[str]) -> tuple[tuple[str, ...], bool]:
        """The checkouts listed for these candidate `folders` (in order), and whether folders were left unasked
        (the probe bound reached). `own_root` is the session's own top, `trees` its repository's worktrees."""
        tops: list[str] = []                                                 # the tops found, in order of first work
        probes, left = 0, False                                              # looked up; folders left for the next read
        for folder in folders:                                               # in order of first work
            if len(keep(tops, own_root, trees)) >= WORKED_FOLDERS_MAX:       # the list is full
                break                                                        # nothing more is asked
            real = await self._real(folder)                                  # links followed; None: gone
            if real is None or any(is_inside(base, real) for base in (*TEMP_FOLDERS, *ignored, *tops, *trees)):
                continue                                                     # gone, scratch, transcripts, or known
            new = real not in self._tops and real not in self._none          # never looked up yet
            if new and probes >= PROBE_MAX:                                  # over the bound
                left = True                                                  # asked at the next read
                continue                                                     # the next folder
            probes += new                                                    # one more
            top = await self._top(real)                                      # cached, or looked up now
            if top is not None:                                              # a checkout
                tops.append(top)                                             # kept in order
        return keep(tops, own_root, trees), left                             # the checkouts listed

    async def _top(self, real: str) -> str | None:
        """The top of the checkout holding the resolved folder `real`: as kept, or looked up once and kept."""
        if real in self._tops or real in self._none:                         # asked before
            return self._tops.get(real)                                      # its top, or none
        top = await self._locator.checkout_of(real)                          # from the disk: no git
        if top is None:                                                      # outside any checkout
            self._none.add(real)                                             # until the next selection
        else:                                                                # a checkout
            self._tops[real] = top                                           # for good
        return top                                                           # its top, or none

    async def _real(self, path: str) -> str | None:
        """`path` with its links followed on disk; None when it cannot be (gone, a loop)."""
        try:
            return await self._fs.resolve(path)                              # the adapter's `realpath`
        except OSError:                                                      # nothing there
            return None                                                      # not resolved
