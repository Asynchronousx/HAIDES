"""An added account's own folder: nothing of the account is used until Claude Code says that it reads it.

The account is a variable of the environment, and a variable can be set again after the app has set it: by a settings
file of that very folder, or by a program of the same name that stands before Claude Code on the PATH. The sessions, the
login and the history of one account would then be shown, and acted on, as another's. So `claude auth status`, which
says which folder it read, is asked before the account's first list, and at each check of its sign-in from then on. It
is asked only of an account that was added: it may write Claude Code's own files in a folder that has none.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import os                                                                    # two spellings of one folder

from ade.adapters.claude.cli import ClaudeCli                                # the account's own runs
from ade.adapters.claude.program import Program                              # the version, known for every account
from ade.model.claude.supported import parse_version, verdict                # whether it may be asked
from ade.model.path_form import LINUX, inner, same                           # a path's written forms

NOT_SAID = "Claude Code has not said which folder it reads for this account: nothing of it is used"  # so far


class OwnFolder:
    """Whether the folder of one added account is the one Claude Code reads for it."""

    def __init__(self, cli: ClaudeCli, program: Program, folder: str):
        """`cli` runs with the account's own environment; `folder` is the one that was set there. Nothing is run."""
        self._cli, self._program, self._folder = cli, program, folder        # who is asked, and about what
        self._host = LINUX                                                   # whose paths, until told: today's
        self.refusal: str | None = NOT_SAID                                  # why it is not used; None: it may be
        self._asking = asyncio.Lock()                                        # one answer serves whoever waits for it

    def use_host(self, host: str) -> None:
        """The system whose paths these are. Told once, before any read."""
        self._host = host                                                    # asked at each comparison

    async def look(self, home: str) -> None:
        """Before anything of the account is used: asked once, and again each time as long as the answer is no. What it
        says is in `refusal`."""
        async with self._asking:                                             # a check under way answers first
            if self.refusal is not None:                                     # not known yet, or another's folder
                await self._ask(home)                                        # asked now

    async def signed_in(self, home: str) -> bool | None:
        """Asked now (`ClaudeCli.standing`): whether anybody is signed in to the account, None when that is not known
        or the folder is not its own. A version that is too old is not asked: `auth status` could then sign the person
        out. A program that cannot start raises `CliError`, as `Program.known` does."""
        async with self._asking:                                             # one at a time
            return await self._ask(home)                                     # whoever waits to look finds it known

    async def _ask(self, home: str) -> bool | None:
        """`signed_in`, for who holds the lock."""
        version = parse_version(await self._program.known(self._cli, home))  # as last printed
        if verdict(True, version, None, self._host) is not None:             # too old: the default's check says it
            return None                                                      # what was known stays
        signed_in, folder = await self._cli.standing(home)                   # one bounded run
        await self.judge(folder)                                             # first of all: whose answer it is
        return signed_in if self.refusal is None else None                   # never another account's

    async def judge(self, said: object) -> None:
        """Keep what the folder of an answer says: this account's own, or another. An answer that names none changes
        nothing: a run that failed proves neither."""
        if not isinstance(said, str) or not said:                            # no answer in time, or another shape
            return                                                           # as at the last look
        own, read = inner(self._folder, self._host), inner(said, self._host)  # each in the one form of a path
        one = same(own, read, self._host) or await asyncio.to_thread(_one_place, own, read)  # links followed
        self.refusal = None if one else (f"it reads {said}, not {self._folder}, the folder of this account: "
                                         "nothing of it is used")            # both named


def _one_place(one: str, other: str) -> bool:
    """Whether two paths lead to one folder; not when either leads nowhere."""
    try:
        return os.path.samefile(one, other)                                  # through any link
    except OSError:                                                          # one is not there
        return False                                                         # not known to be the same
