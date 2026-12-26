"""May git be asked here. `Asked.may` is the one function that answers it, and this is the one module that has git run
(guard): whatever is asked outside a session's own folder passes through it.

Git obeys the settings of the repository it runs in, and some of them start a program. So it is asked in a folder only
when one of these holds, looked up on the disk right before each run, with no git (`adapters.git_place`):

1. a person said yes to it: the folder of the session itself, for which Claude Code asked for trust before it worked
   there (for each repository by itself, one inside another included), and every worktree of that same repository, which
   shares its git directory and is named by it;
2. what it says itself is harmless: each of its settings stands on a short list (`model.git_settings`), and nothing else
   there leads elsewhere.

Any other folder is closed: git is not started, and the reason is said (`Closed`). There is no question and no setting
for it: whoever wants the changes of such a folder opens a session there, where Claude Code asks.

A repository that has no `.git` is not asked anywhere, the session's own folder included: its files are ordinary content
of the folder they lie in, and nobody is told that git would obey them.

In a folder of the second kind git is not given what the person set up for all their repositories either, but for what
says which files count as changed (`GitReader.run_apart`): their programs are not for files that somebody else made.

A submodule has settings of its own, and git runs itself in each one. In a folder of the second kind they are therefore
not looked into (`UNOPENED`): neither to say whether one has changes, nor to draw them. One that points at another
commit is still said.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # an answer
from typing import Callable, Mapping                                         # whose paths these are; the options

from ade.adapters.git_place import UNMARKED, GitPlaces, Place                # where a folder's repository is
from ade.adapters.git_reader import GitReader, GitResult                     # git itself; what it prints
from ade.model.path_form import LINUX, split                                 # the system; the folder above a top

_UNSEEN, _UNDRAWN = "--ignore-submodules=dirty", "--submodule=short"         # whether it has changes; what they are
UNOPENED: Mapping[str, tuple[str, ...]] = {                                  # each subcommand that would start a git in
    "status": (_UNSEEN,), "diff": (_UNSEEN, _UNDRAWN), "show": (_UNSEEN, _UNDRAWN)}  # a submodule → what keeps it out


class Closed(RuntimeError):
    """Git is not asked in this folder. The message is what is there: a setting and its file."""


class NoCheckout(Closed):
    """There is nothing to ask: the folder is no checkout's top."""


@dataclass(frozen=True)
class Answer:
    """Whether git may be asked in one folder."""
    place: Place | None                                                      # its checkout; None: it is no top of one
    ours: bool                                                               # a worktree of the session's repository
    closed: str | None                                                       # why not; None: it may


class Asked:
    """Git, asked where it may be."""

    def __init__(self, git: GitReader, places: GitPlaces):
        """The reader is kept here and nowhere else; no other system's paths until `use_host`."""
        self._git, self._places = git, places                                # git; what is where on the disk
        self._host: Callable[[], str] = lambda: LINUX                        # whose paths these are

    def use_host(self, host: Callable[[], str]) -> None:
        """Read the system whose paths these are through `host`, as the `Locator` it belongs to."""
        self._host = host                                                    # asked at every run

    async def may(self, folder: str, home: str) -> Answer:
        """Whether git may be asked in `folder`, itself the top of a checkout, for a session whose own folder is
        `home`."""
        host = self._host()                                                  # as named now
        place = await self._places.holding(folder, host, 1)                  # this folder alone, never one above it
        if place is None:                                                    # no `.git` in it, or none git would take
            return Answer(None, False, None)                                 # nothing to ask
        own = await self._places.holding(home, host)                         # the session's repository, as git finds it
        ours = own is not None and place.mutual and place.common == own.common  # one directory, and named by it
        return Answer(place, ours, None if ours else place.closes)           # the first kind, or its own settings

    async def own(self, folder: str, subcommand: str, *args: str) -> GitResult:
        """Git in a session's own folder, or in the top it found from there: `Closed` where it would take a repository
        that has no `.git`."""
        if await self._places.unmarked(folder, self._host()):                # as the disk is at this moment
            raise Closed(UNMARKED)                                           # nothing was run
        return await self._git.run(folder, subcommand, *args)                # the person's yes covers it

    async def run(self, folder: str, home: str, subcommand: str, *args: str) -> GitResult:
        """Git in another folder, asked about first, now: `Closed` when it may not be asked there."""
        answer = await self.may(folder, home)                                # as the disk is at this moment
        if answer.place is None:                                             # gone, or no checkout any more
            raise NoCheckout("no git directory")                             # nothing was run
        if answer.closed is not None:                                        # not known to be harmless
            raise Closed(answer.closed)                                      # nothing was run
        top = answer.place.top                                               # its links followed
        above = split(top, self._host())[0]                                  # where git looks for no other repository
        if answer.ours:                                                      # the session's own repository
            return await self._git.run_at(top, above, subcommand, *args)     # as the person set git up
        first = UNOPENED.get(subcommand, ())                                 # each submodule has its own settings
        return await self._git.run_apart(top, above, subcommand, *first, *args)  # as nobody did
