"""The coding CLIs that a file describes, as a whole: which there are, and what the launcher starts and ends.

A description is an offer and no more. A CLI joins the app when a person adds an account of it (`usecases/accounts`),
and then it is a source of sessions (`usecases/held_source`) beside the app's others. The files are read when somebody
asks (`look`): to add one, to say what can be added, and at a start only when an account of one was kept. A file that
cannot be used is said with its reason and hides none of the others.

The terminals of all of them are one set (`usecases/held_views`), so that the limit, and the order in which they come
back at a start, hold for all of them together.
"""
from __future__ import annotations

import asyncio                                                               # the ends, side by side
from dataclasses import replace                                              # the marks, once every file is read
from functools import partial                                                # one opening for each session
from pathlib import PurePath                                                 # which CLI a file is of
from typing import Collection                                                # the CLIs whose usual account is here

from ade.adapters.descriptions import BadFile, Descriptions, Found           # the files
from ade.adapters.source_port import SessionSource                           # one that joins the app
from ade.model.accounts import AddableState, UnusableState                   # what a person is told of them
from ade.model.cli_description import Description                            # what a file says
from ade.model.cli_sign import letters                                       # of one that nobody drew a sign for
from ade.model.held.closing import Alone                                     # what is known of one that ends
from ade.model.held.entry import OPEN                                        # a program that says nothing of itself
from ade.model.held.rule import to_reopen                                    # which come back at a start
from ade.model.row import Row                                                # a session
from ade.model.source import full_key, split_key                             # whose session a key names
from ade.model.terminal.program_status import BLOCKED, WORKING               # what is at work
from ade.usecases.held_accounts import HeldAccounts                          # how an account of one becomes a source
from ade.usecases.held_parts import Parts
from ade.usecases.held_source import HeldSource                              # one of them as a source
from ade.usecases.held_view import HeldView                                  # a session's terminal
from ade.usecases.sources import Sources                                     # every source of the app

OURS = "the app runs on a CLI of this name already, by a way of its own: give the file another name"


class Held:
    """All of them."""

    def __init__(self, descriptions: Descriptions, parts: Parts, sources: Sources):
        """Nothing is read or run."""
        self._descriptions, self._parts, self._sources = descriptions, parts, sources  # the files; the outside world
        self._found = Found()                                                # the files, as they were last read
        self._own: dict[str, HeldSource] = {}                                # those in the app, by the source's id
        self._reopening: asyncio.Task[None] | None = None                    # the terminals a start opens again

    # ---- which there are ------------------------------------------------------------------------------------------
    async def look(self) -> Found:
        """Every description as it is now, and every file that cannot be used. One that takes the name of the CLI the
        app runs on already is among those: what is kept of an account names its CLI by that word alone."""
        read, taken = await self._descriptions.read(), self._sources.default.source.cli  # `claude`
        here = [one for one in read.good if self._parts.host in one.systems]  # another system's is none of them
        self._found = Found(tuple(one for one in here if one.name != taken),
                            (*read.bad, *(BadFile(one.name, OURS) for one in read.good if one.name == taken)))
        return self._found                                                   # for `maker`

    def maker(self, cli: str) -> HeldAccounts:
        """Who makes the accounts of the CLI of this name, as its file was at the last `look`. A `ValueError`, in words,
        when no file describes it, or only one that cannot be used."""
        for described in self._found.good:                                   # one of a name
            if described.name == cli:                                        # this one
                marks = tuple(one.marks for one in self._found.good)         # what any of them leaves behind
                return HeldAccounts(described, replace(self._parts, marks=marks))
        for bad in self._found.bad:                                          # the reason, where there is a file
            if PurePath(bad.path).stem == cli:
                raise ValueError(f"the file that describes {cli} cannot be used: {bad.path}: {bad.message}")
        there = ", ".join(one.name for one in self._found.good) or "none"    # those that could be meant
        raise ValueError(f"no file describes a coding CLI called {cli}; those described: {there}")  # said

    def _shown(self, one: Description) -> dict[str, str]:
        """What a page draws of a CLI that is not in the app: its sign, or its letter; how a person gets it, on this
        system."""
        letter = {"letter": letters([one.program])[one.program]}             # for one that nobody drew a sign for
        sign = {"sign": one.drawing, "line": one.sign} if one.drawing else letter  # one of both
        line = one.install and one.install.for_system(self._parts.host)            # none for this system, or none at all
        page = {"page": one.install.page} if one.install else {}             # its maker's
        return {**sign, **page, **({"install": line} if line else {})}

    async def addable(self, usual: Collection[str]) -> tuple[list[AddableState], list[UnusableState]]:
        """What a person can add, and the files that cannot be used, each with its reason: the files are read now, and
        each program is looked for. Nothing is run. `usual`: the CLIs whose usual account is in the app."""
        found = await self.look()                                            # as they are now
        makers = [self.maker(one.name) for one in found.good]                # in the order of the names
        missing = [await maker.missing() for maker in makers]                # a look along the PATH for each
        return [AddableState(cli=one.name, label=one.label, program=one.program, found=why is None,
                             added=one.name in usual, several=one.account.variable is not None,
                             **self._shown(one))
                for one, why in zip(found.good, missing)], [
                    UnusableState(file=bad.path, why=bad.message) for bad in found.bad]

    # ---- those in the app -----------------------------------------------------------------------------------------
    async def join(self, source: SessionSource) -> None:
        """`source` is about to join the app: when it is one of these, what was kept of its sessions is read, before
        anybody asks for them, and it ends with the app. Nothing for one of another kind."""
        if isinstance(source, HeldSource):                                   # one of these
            await source.load()                                              # its sessions
            self._own[source.source.id] = source                             # from here on

    async def leave(self, id: str) -> None:
        """The source `id` has left the app: what its sessions said last is written, then their terminals are hung up,
        as a closed window hangs up its own. What its CLI's server runs goes on. Nothing for one of another kind."""
        source = self._own.pop(id, None)                                     # None: not one of these
        if source is not None:                                               # it was here
            await source.close()                                             # nothing of it opens from now on
            await self._parts.views.close_of(id)                             # all of them at once

    def at_work(self, id: str) -> tuple[Row, ...]:
        """The sessions of the source `id` that would end with their terminal and are at work, wait for the person, or
        are run by a program nobody can follow: what `leave` would stop."""
        source, busy = self._own.get(id), (WORKING, BLOCKED, OPEN)           # None: not one of these
        return () if source is None else tuple(row for row in source.losing() if row.state in busy)

    def reopen(self, shown: str | None) -> asyncio.Task[None]:
        """Open the terminals again that a person needs at once, in the background: the one of the session `shown`, then
        those that were at work or waited when the app ended (`Row.key`, as the app holds it)."""
        last = [one for source in self._own.values() for one in source.last()]  # each key, and what it said last
        wanted = [partial(self._again, key) for key in to_reopen(last, shown)]
        self._reopening = asyncio.get_running_loop().create_task(self._parts.views.reopen(wanted))
        return self._reopening                                               # for who wants to wait

    def losing(self) -> tuple[Row, ...]:
        """The sessions that end when the app does: what a window asks about before it closes."""
        return tuple(row for source in self._own.values() for row in source.losing())

    def alone(self) -> dict[str, Alone]:
        """Each session that ends when the app does, by the key the app holds it under, with what is known of its
        terminal beside its row."""
        views, keys = self._parts.views, (full_key(id, row.key) for id, source in self._own.items() for row in source.losing())
        again = lambda key: self._own[split_key(key)[0]].comes_back(split_key(key)[1])  # nothing of it is lost
        return {key: Alone(view.unsent, view.sent, view.said is None, again(key))  # said: nothing, or nothing any more
                for key in keys if (view := views.get(key)) is not None}     # its terminal is open

    async def end(self) -> None:
        """The app ends: what each session said last is written, then every terminal is hung up."""
        if self._reopening is not None:                                      # the app was closed soon after its start
            self._reopening.cancel()                                         # no terminal comes after this
        await asyncio.gather(*(source.close() for source in self._own.values()))
        await self._parts.views.end_all()

    async def _again(self, key: str) -> HeldView | None:
        """One of them opened again; None for one whose account was forgotten since the start."""
        id, own = split_key(key)                                             # whose, and which
        source = self._own.get(id)
        return None if source is None else await source.again(own)
