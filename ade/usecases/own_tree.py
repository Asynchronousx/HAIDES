"""A session that works in a Git worktree of its own (`model.source.Start.worktree`): where one can be started, and which
worktree it was given.

The worktree is made by the CLI itself, never by the app, which runs no git command that writes. Some make it later, at
the session's first edit, and list the session there from then on: nothing is left to do here. Others make it before
they start, and tell nobody where: then the one worktree that git lists afterwards and did not list before is the
session's (`run`). With none, or with two, nobody can say which it is: the session keeps the folder it was started in,
and the log says so.
"""
from __future__ import annotations

import asyncio                                                               # one such start at a time
import posixpath                                                             # a folder below a worktree's top
from typing import Awaitable, Callable, Protocol                             # what is asked of the others

from ade.adapters.git_place import GitPlaces                                 # which repository a folder is in
from ade.adapters.log import Log                                             # a worktree nobody can name
from ade.model.command_line import CliResult, CommandLine                    # a start's line, and how it ended
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.paths import relative_to_root                                 # a folder below the top of its checkout
from ade.model.source import Source, full_key                                # what a CLI can do; a row's key

Listed = Callable[[str], Awaitable[frozenset[str] | None]]                   # a folder → its repository's worktrees; None:
                                                                             # git did not say


class MakesTrees(Protocol):
    """A source whose CLI makes the worktree before the session runs in it."""
    source: Source                                                           # whose sessions these are

    async def run(self, line: CommandLine) -> CliResult:
        """The start, until its program runs; the answer's words are the session's own key."""

    def stands_in(self, key: str, folder: str) -> None:
        """The session works in `folder` from now on."""


async def in_repository(places: GitPlaces, folder: str, host: str) -> bool:
    """Whether `folder`, a whole path with its links followed, is in a repository that has files, so that a worktree of
    it can be made. No git is run."""
    if barred(folder, host):                                                 # on another machine: to look is to connect
        return False
    place = await places.holding(folder, host)                               # a few looks at the disk
    return place is not None and not place.bare                              # there is a checkout to make another of


class OwnTrees:
    """Starts whose session is to have a worktree of its own."""

    def __init__(self, places: GitPlaces, listed: Listed, system: Callable[[], str], log: Log):
        """`listed`: the worktrees git lists for a folder's repository, read when asked; `system`: whose paths these
        are."""
        self._places, self._listed, self._host, self._log = places, listed, system, log
        self._one = asyncio.Lock()                                           # a new worktree is told by what was there

    async def checked(self, source: Source, folder: str) -> None:
        """`ValueError`, in words, unless a session on `source` can have one in `folder`: one that was asked to keep out
        of a folder must never edit in it."""
        if not source.can.worktree:                                          # nothing to do with the folder
            raise ValueError(f"{source.account or source.label} starts no session in a worktree of its own")
        if not await in_repository(self._places, folder, self._host()):      # a plain folder, or a bare repository
            raise ValueError(f"{folder} is in no Git repository: a session there cannot have a worktree of its own")

    async def run(self, source: MakesTrees, line: CommandLine) -> CliResult:
        """`source.run(line)`, a start's in the folder `line.cwd`, and the session stands in the worktree that it was
        given, as deep in it as the start was in its own checkout."""
        async with self._one:                                                # the next one waits for this one's
            before = await self._listed(line.cwd)                            # those that are there already
            ran = await source.run(line)                                     # the CLI makes it, then shows itself
            if ran.code == 0:                                                # the session is there
                await self._found(source, line.cwd, ran.stdout, before)      # and its worktree with it
        return ran                                                           # as it was written

    async def _found(self, source: MakesTrees, folder: str, key: str, before: frozenset[str] | None) -> None:
        """The one worktree that is new since `before` becomes the folder of the session `key`."""
        after = await self._listed(folder) if before is not None else None   # nothing to hold it against otherwise
        new = () if before is None or after is None else tuple(after - before)
        if len(new) != 1:                                                    # none, several, or git did not say
            self._log.event("worktree.unknown", session=full_key(source.source.id, key), count=len(new))
            return                                                           # the session stays where it was started
        place, host = await self._places.holding(folder, self._host()), self._host()  # the checkout it started from
        below = "" if place is None else relative_to_root(place.top, folder, host)  # how deep in it
        source.stands_in(key, posixpath.join(new[0], below) if below not in ("", ".") else new[0])
