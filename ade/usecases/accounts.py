"""The accounts that a person adds beside the one the app already runs on, of the same coding CLI or of another. Each is
a folder, with a name if its person gave it one, and a source of sessions like any other (`usecases/sources`) from the moment it
is added. No CLI joins the app by itself: one that is found on this computer can be added, and nothing more is done with it.

What an account may be called and where it may be kept is `model/accounts`; how it becomes a source is its CLI's to say
(`AccountMaker`, and `usecases/held` for the CLIs that a file describes); the list is a file of the app's own
(`adapters/sources_store`), written before anything else changes. The app makes an account's folder when it is not there
and puts nothing in it, ever: the person signs in with the CLI's own login (`usecases/account`), and what they signed in
to stays where that login keeps it.

Each account is checked by the default source's own rule (`usecases/readiness`), and what is wrong with it is said by
its name in the list's bar while the list holds a session of it, after what is wrong with the default one, and always
where an account is chosen. One that cannot be used costs nobody else's sessions anything. A forgotten one leaves the
list at once: its folder, its login and its running sessions are as they were, and so are the app's own notes about those
sessions, which serve again if the same folder is added under the same name.

Any account can be renamed, the default one too, or left without a name (`rename`): its CLI's name then stands for it,
with its number («Claude Code 2»), which it has from its adding on. A name is no part of an id once the account is
there, so a new one moves no folder, no record and no session.
"""
from __future__ import annotations

import asyncio                                                               # one change at a time
from contextlib import suppress                                              # a folder that is another's
from dataclasses import replace                                              # an account's mark, set or taken off
from typing import Mapping                                                   # what an answer adds

from ade.adapters.clock import Clock                                         # a stamp; the 30 s rule
from ade.adapters.log import Log                                             # what was added, forgotten, not read
from ade.adapters.record_store import RecordStore                            # whose sessions a kept record holds
from ade.adapters.source_port import AccountMaker, SessionSource             # how one is made; what it is then
from ade.adapters.sources_store import SourcesStore                          # the file, and an account's folder
from ade.model.account import IN, OUT, UNKNOWN                               # whether anybody is signed in
from ade.model.accounts import AccountsState, AccountState, AddableState, not_given  # the answers
from ade.model.driving import PtyKind                                        # the login's view
from ade.model.path_form import inner, same                                  # a path's written forms
from ade.model.record import stamp                                           # a file set aside
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.source import DEFAULT, PROGRAM, SourceGone, full_key, renamed, source_of, unnamed  # whose row a key names
from ade.model.source_list import AddedSource, numbered                      # an account, as it is kept
from ade.model.view import select                                            # the selection let go
from ade.usecases.account_first import FirstSignIns                          # one added a moment ago
from ade.usecases.account_room import Room                                   # what one may be called, and where
from ade.usecases.held import Held                                           # the CLIs that a file describes
from ade.usecases.in_time import ended_within                                # a CLI that does not answer
from ade.usecases.readiness import Readiness                                 # each one's check
from ade.usecases.sessions import Sessions                                   # the list; what is said of it
from ade.usecases.sources import Sources                                     # where they join
from ade.usecases.terminal import Terminal                                   # the pane
from ade.usecases.view import ViewHub                                        # the selection

NONE_HERE = "this backend keeps no account but the one it already runs on"   # built without a list
THE_DEFAULTS = "its folder is the one the app already runs on here: its sessions are in the list as that one's"
ADDED_S = 4.0                                                                # a new CLI's first answer, at most


class Accounts:
    """The added accounts: read at the start, added, listed, checked, forgotten."""

    def __init__(self, sources: Sources, sessions: Sessions, terminal: Terminal, hub: ViewHub, clock: Clock, log: Log,
                 store: SourcesStore | None = None, maker: AccountMaker | None = None,
                 records: RecordStore | None = None, held: Held | None = None):
        """None yet, and nothing read. With no `store` or no `maker` (the default CLI's) there is only the default
        account, and adding one is refused in words. `records` says whose sessions a kept record holds; `held` makes the
        accounts of every other CLI, None: of none. What is wrong with an account goes to the bar, a failed read of its
        list and the end of a login come here."""
        self._sources, self._sessions, self._terminal = sources, sessions, terminal  # fellow use cases
        self._hub, self._clock, self._log = hub, clock, log                  # the selection; the outside world
        self._store, self._maker, self._records = store, maker, records      # the file; one more source; the records
        self._held = held                                                    # the other CLIs
        self._kept: tuple[AddedSource, ...] = ()                             # what the file holds, in its order
        self._first = ""                                                     # what the default one is called
        self._first_check: Readiness | None = None                           # its check, where there is one
        self._windows: Callable[[str], Awaitable[None]] | None = None        # those in windows of their own
        self._gone: Callable[[str], Awaitable[None]] | None = None           # told of one that was forgotten
        self._unused: dict[str, str] = {}                                    # those that did not join: why
        self._checks: dict[str, Readiness] = {}                              # those that did: each one's check
        self._closed: str | None = None                                      # why nothing is written over the file
        self._lost: str | None = None                                        # what became of a file nobody can read
        self._room = Room(sources, clock, hub.host, maker, records, self._makes, lambda: self._kept)  # names, places
        self._asked: set[asyncio.Task] = set()                               # new ones, asked for the first time
        self._running, self._one = False, asyncio.Lock()                     # between start and stop; one change
        self._firsts = FirstSignIns(sources, sessions)                       # whose first sign-in is to come
        sessions.on_read(self._polled)                                       # a failed read asks a check
        terminal.on_view_ended(self._view_ended)                             # and so does a login's end

    async def load(self) -> None:
        """At the start, before any record or list is read: the accounts of the file join. What describes the other CLIs
        is read only when one of them is of such a CLI. One that cannot be used is kept in the file and said (the log,
        `accounts`). A file that cannot be read was set aside, and none joins; where the system refused even that,
        nothing is written over it. Both are said as well."""
        if self._store is None or self._maker is None:                       # only the default one
            return                                                           # nothing to read
        try:
            read = await self._store.read(stamp(self._clock.now()))          # in a worker thread
        except OSError as error:                                             # damaged, and it could not be set aside
            self._closed = self._lost = f"the list of accounts cannot be read, nor put aside: {error}"  # no change
            return self._log.event("sources.unreadable", error=self._closed)  # said once
        if read.set_aside is not None:                                       # damaged: renamed, not overwritten
            self._lost = f"the list of accounts could not be read, and was put aside: {read.set_aside}"  # `accounts`
            self._log.event("sources.unreadable", error=read.set_aside)      # said once, with its new name
        if self._held is not None and any(one.cli != self._maker.cli for one in read.sources):  # of another CLI
            await self._held.look()                                          # what describes them, as it is now
        self._kept = numbered([replace(one, label=self._room.told_apart(one)) for one in read.sources], self._maker.cli)
        self._first = read.first_name                                        # written back whole at each change
        self._sources.call(DEFAULT, self._first)                             # before a page is told of it
        for added in self._kept:                                             # in the order they were added
            why = self._refused(added)                                       # what this start cannot use
            if why is None:                                                  # an account like any other
                await self._join(added)                                      # its record is read with the default's
            else:                                                            # kept for the start that can
                self._unused[added.id] = why                                 # said by `accounts`
                self._log.event("sources.unused", name=self._room.title(added), error=why)  # and once in the log

    @property
    def trouble(self) -> str | None:
        """What became of a list of accounts that could not be read at the start; None: nothing."""
        return self._lost

    def use_first(self, check: Readiness) -> None:
        """Take the check of the default account: asked again as an added one's is (`again`)."""
        self._first_check = check                                            # before the start

    def use_windows(self, given: Callable[[str], Awaitable[None]]) -> None:
        """Wait for `given(id)` before an account leaves: its sessions in windows of their own come back first."""
        self._windows = given                                                # before the start

    def use_gone(self, told: Callable[[str], Awaitable[None]]) -> None:
        """Tell `told(id)` of an account that was forgotten (`usecases/last_starts`)."""
        self._gone = told                                                    # before the start

    def start(self) -> None:
        """At the backend's start, after the pane was given its first card: each account is checked, in tasks nobody
        waits for."""
        self._running = True                                                 # one added later is checked at once
        for check in self._checks.values():                                  # side by side
            check.start()                                                    # then by the 30 s rule

    def stop(self) -> None:
        """At the backend's stop: no check from now on."""
        self._running = False                                                # one added now is not checked
        for check in self._checks.values():                                  # each
            check.stop()                                                     # the one under way ends
        for asked in self._asked:                                            # and a CLI that never answered
            asked.cancel()

    def listed(self) -> list[AccountState]:
        """Every account, the default one first, those that could not be used included; what became of a list that could
        not be read is said with the default one. Nothing is run."""
        mine = self._sources.default.source                                  # the one the app runs on
        folder = None if self._maker is None else self._maker.folder()       # where it is now
        lost: Mapping[str, str] = {} if self._lost is None else {"note": self._lost}  # why there are no others
        first = AccountState(source=DEFAULT, name=mine.account or mine.label, cli=mine.cli, folder=folder,
                             problem=self._why(DEFAULT), **lost)             # it runs as the app was started
        return [first, *(self._state(added) for added in self._kept)]        # in the order they were added

    async def state(self) -> AccountsState:
        """What `accounts` answers: every account, and what else can be added, one more of the CLI the app runs on
        first. That is looked for here alone, when somebody asks: a file for each CLI, a look along the PATH for its
        program. Nothing is run."""
        usual = {one.cli for one in self._kept if one.home is None}          # the CLIs that are here as they are
        addable, unusable = ([], []) if self._held is None else await self._held.addable(usual)
        offered = [AddableState(**one, called=unnamed(one["label"], self._room.number(one["cli"])))  # with no name
                   if one["several"] else one for one in (*self._one_more(), *addable)]
        return AccountsState(accounts=self.listed(), addable=offered, unusable=unusable)

    async def others(self) -> list[AddableState]:
        """The coding CLIs beside the app's own that are on this computer, in the app or not: what the first screen leads
        with where the app's own is missing (`usecases/readiness`). Nothing is run."""
        described = [] if self._held is None else (await self._held.addable(()))[0]  # a look along the PATH for each
        return [one for one in described if one["found"]]                    # in the order they are offered

    def _one_more(self) -> list[AddableState]:
        """The CLI the app runs on, of which there can be one more account in a folder; none in a backend that keeps no
        list. Whether its program is there is known from its check."""
        if self._store is None or self._maker is None:                       # only the default one
            return []                                                        # nothing can be added to it
        maker, found = self._maker, self._sessions.lacking().get(DEFAULT) != PROGRAM  # as last checked
        return [AddableState(cli=maker.cli, label=maker.label, program=maker.cli, found=found, added=True, several=True)]

    def note(self, id: str) -> str | None:
        """What is said beside the added account `id`: what the app's start had of a login or a service and it does not
        get, by name. None when there was none, and for any other source: the default one runs as the app was started."""
        added = next((one for one in self._kept if one.id == id), None)      # one of the file
        try:
            return None if added is None else not_given(self._makes(added.cli).left_out())  # never a value
        except ValueError:                                                   # what described its CLI is gone
            return None                                                      # nothing is known of it

    def verdict(self, id: str) -> str | None:
        """Why the added account `id` cannot be used now, in the bar's words (`Readiness.said`): nobody is signed in to
        it, its program is gone. None: it can, that is not known, or it is none of these."""
        check = self._checks.get(id)                                         # its own
        return None if check is None else check.said                         # as it was last checked

    def unsigned(self, id: str) -> bool:
        """Whether the person uses the added account `id` with nobody signed in (`use_unsigned`)."""
        return any(one.id == id and one.unsigned for one in self._kept)      # as the file has it

    async def use_unsigned(self, id: str, on: bool) -> None:
        """The person's word on the account `id`, kept with it: it works with nobody signed in, by a key of their own
        that the app neither reads nor keeps (`on`); or it is to be signed in to again. A CLI that offers no such use
        refuses it in words, and so does a list that cannot be written; nothing is run."""
        async with self._one:                                                # never in the middle of an add
            if on:                                                           # the CLI the app runs on knows a key
                self._sources.offering("unsigned", full_key(id, ""))         # from no key by its own check
            if self.unsigned(id) == on:                                      # said already
                return                                                       # nothing is written
            await self._write(self._able(), tuple(replace(one, unsigned=on) if one.id == id else one
                                                  for one in self._kept))    # for every start from now on
            if (check := self._checks.get(id)) is not None:                  # None: it never joined
                check.use_unsigned(on)                                       # what is said of it follows

    async def add(self, name: str = "", folder: str | None = None, cli: str | None = None) -> AccountState:
        """One more account: `name` as the person calls it, "" for no name, `folder` where its CLI is to keep it, made
        when it is not there; none: the CLI's usual account, where it keeps that, or one more beside it (`account_room`). `cli`
        as `state` names it; none: the one the app runs on. Refused in words, with nothing changed: a CLI that no file describes,
        or only one that cannot be used; a name that is taken or cannot be read; a folder that is not a whole path, is
        another account's, is inside one or holds one, cannot be made, or that the CLI cannot be told; its usual account
        twice; a program that is not found; a list that cannot be written.
        Then its CLI is asked, for the first time, who is signed in there: the answer says it, never with an address."""
        async with self._one:                                                # two of one name never pass together
            store = self._able()                                             # or refused
            if self._held is not None and cli not in (None, self._maker.cli):  # of another CLI
                await self._held.look()                                      # what describes it, as it is now
            maker = self._makes(cli or self._maker.cli)                      # or refused
            called = self._room.called(maker.cli, maker.label, name)         # or refused
            id, home = await self._room.place(store, maker, called, folder)  # one that nobody has, and where
            await self._room.possible(store, maker, home)                    # or refused
            added = AddedSource(id or await self._room.id(maker, called, home), maker.cli, called, home,
                                number=self._room.number(maker.cli))         # what is kept
            try:
                made = home is not None and await store.make(home)           # or taken as it is
            except OSError as error:                                         # a file, no parent, a refusal of the disk
                raise RuntimeError(f"the folder {home} cannot be made: {error.strerror or error}") from None  # said
            await self._write(store, (*self._kept, added))                   # before anything runs for it
            source = await self._join(added)                                 # its sessions are read from now on
            self._log.event("account.added", name=self._room.title(added))   # no folder, no address
        signed_in, problem = await self._standing(added.id, source)          # the first time it is asked
        if problem is None and not source.source.can.login_adds:             # its sign-in can come, and is its only one
            self._firsts.added(added.id, signed_in, made)                    # cancelled, it leaves again
        return {**self._state(added, problem), "made": made, "signed_in": signed_in}  # for who added it

    async def rename(self, source: str | None, name: str) -> AccountState:
        """The account called `source` (or of that id; none: the default one) is called `name` from now on, "" for no
        name. Nothing but the name changes, in the file first. Refused in words: a name that another account of its CLI
        has, or that a command would take for something else; a list that cannot be written; no such account."""
        async with self._one:                                                # two of one name never pass together
            store, id = self._able(), self._whose(source)                    # or refused
            added = next((one for one in self._kept if one.id == id), None)  # None: the default one
            cli, label = (self._maker.cli, self._maker.label) if added is None else (added.cli, self._room.plain(added))
            called = self._room.called(cli, label, name, id)                 # or refused
            await self._write(store, tuple(replace(one, label=called) if one.id == id else one for one in self._kept),
                              called if added is None else self._first)      # for every start from now on
            there = next((one.source for one in self._sources.all() if one.source.id == id), None)  # as it is told
            if there is not None:                                            # None: this start cannot use it
                self._sources.call(id, called)                               # every word of it from now on
                self._sessions.put_sources()                                 # the page is told
                self._sessions.order_again()                                 # its heading, in a list by CLI
                self.again(id, said=True)                                    # what stands in the bar names it
            return next(one for one in self.listed() if one["source"] == id)  # as it is now

    def again(self, id: str, said: bool = False) -> None:
        """Ask at once whether the account `id` can be used: somebody signed in or out of it, or (`said`) only when
        what is said of it now names it. Nobody waits for the answer."""
        check = self._first_check if id == DEFAULT else self._checks.get(id)  # its own; None: it has none
        if check is not None and self._running and (not said or check.said is not None):
            check.again()                                                    # whatever the 30 s rule says

    def signed(self, id: str) -> None:
        """A sign-in of the account `id` ended by itself, whether it worked or not: the account is an old one now."""
        self._firsts.over(id)                                                # it stays, signed out perhaps

    async def cancelled(self, id: str, whole: bool) -> str | None:
        """The person cancelled a sign-in of the account `id` (`whole`: the CLI's whole screen). When it was the first one
        of an account added a moment ago, of which nothing exists (`FirstSignIns`), the account leaves as a forgotten one
        does, its folder where it is: its name. Else None: it stays, and is asked at once who is signed in."""
        added = next((one for one in self._kept if one.id == id), None)      # None: the default one, or it left
        if added is not None and await self._firsts.nothing_of(id, whole):   # nothing of it ever existed
            with suppress(RuntimeError, ValueError, SourceGone):             # the list cannot be written: it stays
                await self.forget(id)                                        # its rows, its check, the file
                return self._room.title(added)                               # as the person called it
        self.again(id)                                                       # the login may have worked just before
        return None                                                          # it stays

    async def forget(self, name: str) -> list[AccountState]:
        """The account called `name` (or of that id) leaves the app: its rows, its problem and its check go at once,
        the pane lets go of its session, a terminal the app keeps open for it is hung up. Nothing of it is deleted,
        stopped or signed out: refused in words while a session at work would end with its terminal. Answers what is
        left; an account of no such name is a `SourceGone` in words."""
        async with self._one:                                                # never in the middle of an add
            store = self._able()                                             # or refused
            added = self._named(name)                                        # or refused
            busy = () if self._held is None else self._held.at_work(added.id)  # what only its terminal keeps
            if busy:                                                         # closing it would stop them
                raise RuntimeError(f"{self._room.title(added)} has sessions that would end with it, at work now or not "
                                   f"known to be at rest: {', '.join(shown_name(row) for row in busy)}; stop them first")
            await self._write(store, tuple(one for one in self._kept if one.id != added.id))  # for the next start
            check = self._checks.pop(added.id, None)                         # None: it never joined
            if check is not None:                                            # it is in the list now
                check.stop()                                                 # asked nothing more
                try:
                    await self._let_go(added.id)                             # the selection, and the pane
                finally:                                                     # whatever the pane says to that
                    self._sources.remove(added.id)                           # its rows; its keys name nobody
                    if self._held is not None:                               # its terminals, when the app keeps some
                        await self._held.leave(added.id)                     # what its CLI's server runs goes on
            self._unused.pop(added.id, None)                                 # nor is it said not to be used
            self._firsts.over(added.id)                                      # nor waited for
            if self._gone is not None:                                       # nor started on
                await self._gone(added.id)
            self._log.event("account.forgotten", name=self._room.title(added))  # which one
        return self.listed()                                                 # the others

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _able(self) -> SourcesStore:
        """The file of a change, or a `RuntimeError` in words."""
        if self._store is None or self._maker is None:                       # only the default one
            raise RuntimeError(NONE_HERE)                                    # said
        if self._closed is not None:                                         # a file nobody may write over
            raise RuntimeError(self._closed)                                 # said
        return self._store                                                   # it can be written

    def _makes(self, cli: str) -> AccountMaker:
        """Who makes the accounts of `cli`: a `ValueError`, in words, when nobody here does."""
        if cli == self._maker.cli:                                           # the CLI the app runs on
            return self._maker                                               # no file describes it
        if self._held is None:                                               # built without the others
            raise ValueError(f"this backend keeps no account of {cli}")      # said
        return self._held.maker(cli)                                         # as the files were last read

    def _refused(self, added: AddedSource) -> str | None:
        """Why an account of the file is not used by this start, or None. Told by its text alone: no folder is looked
        at, so that one on a disk that does not answer holds up no start."""
        try:
            maker = self._makes(added.cli)                                   # who can make it a source
        except ValueError as error:                                          # what described its CLI is gone, or broken
            return str(error)                                                # kept for the day it is back
        if (why := maker.refuses(added.home)) is not None:                   # a folder its CLI cannot be told, or none
            return why                                                       # said
        if maker is self._maker and same(inner(added.home, self._hub.host), maker.folder(), self._hub.host):
            return THE_DEFAULTS                                              # its sessions once, not twice
        if any(one.source.id == added.id for one in self._sources.all()):    # another CLI's id
            return f"something else is called {added.id} here"               # its rows would be read as the other's
        return None                                                          # it joins

    async def _join(self, added: AddedSource) -> SessionSource:
        """The account as a source among the others, with its own check. While the app runs its list is read at once."""
        maker = self._makes(added.cli)                                       # whoever makes them
        source = maker.source(added, self._sources.default)                  # nothing is run
        source.source = renamed(replace(source.source, number=added.number), added.label)  # told by it with no name
        if self._held is not None:                                           # a CLI that lists nothing by itself
            await self._held.join(source)                                    # what the app kept of its sessions, first
        self._checks[added.id] = Readiness(source, self._clock, self._hub, self._sessions, None, self._log)  # no card
        self._checks[added.id].use_unsigned(added.unsigned)                  # as the person said of it
        self._sources.add(source)                                            # its record, its reads
        self._sessions.use_judge(added.id, self._checks[added.id])           # a verdict in the bar
        return source                                                        # for who asks more of it

    async def _write(self, store: SourcesStore, kept: tuple[AddedSource, ...], first: str | None = None) -> None:
        """The file, whole, and only then the list in memory; a disk that refuses is a `RuntimeError` in words. `first`:
        what the default account is called from now on; None: as it was."""
        named = self._first if first is None else first                      # its name goes with the list
        try:
            await store.write(kept, named)                                   # all or nothing
        except OSError as error:                                             # full, or not ours to write
            raise RuntimeError(f"the list of accounts cannot be written: {error.strerror or error}; it is as it "
                               "was") from None                              # said
        self._kept, self._first = kept, named                                # as the next start reads it

    async def _standing(self, id: str, source: SessionSource) -> tuple[bool | None, str | None]:
        """Whether anybody is signed in to a new account (None: not known), and what is wrong with it: also that its CLI
        said nothing for `ADDED_S`, which is as long as the form waits. One that is signed out or silent is checked by
        the 30 s rule from now on, so that it is said beside its name until that is over."""
        asked = asyncio.get_running_loop().create_task(self._first_asked(id, source))  # it goes on whoever waits
        self._asked.add(asked)                                               # held until it ended
        asked.add_done_callback(self._asked.discard)
        if await ended_within(self._clock, asked, ADDED_S):                  # an answer, or a refusal
            return asked.result()
        check, whose = self._checks.get(id), source.source                   # None: forgotten meanwhile
        if check is not None and self._running:                              # in a task of its own
            check.again()                                                    # what is wrong is said beside its name
        return None, (f"no answer from {whose.account or whose.label} within {ADDED_S:.0f} s. It is added, and it is "
                      "asked again by itself")                               # the form goes on

    async def _first_asked(self, id: str, source: SessionSource) -> tuple[bool | None, str | None]:
        """What `_standing` answers, however long the CLI takes."""
        try:
            state = (await source.account()).state                           # asked for the first time
        except ValueError as error:                                          # it reads another folder: not used
            return None, str(error)                                          # both folders named
        check = self._checks.get(id)                                         # None: forgotten meanwhile
        if state == OUT and check is not None and self._running:             # nobody is signed in
            await check.now()                                                # said wherever it is named
        return {IN: True, OUT: False, UNKNOWN: None}[state], None            # never who

    def _state(self, added: AddedSource, problem: str | None = None) -> AccountState:
        """An account as it is answered; `problem` when it is known better than by its last read."""
        out = self.note(added.id)                                            # the credentials taken out
        said: Mapping[str, object] = ({} if out is None else {"note": out}) | (  # only what there is
            {"unsigned": True} if added.unsigned else {}) | (
            {"unnamed": unnamed(self._room.plain(added), added.number)} if added.number > 1 else {})  # by its number
        return AccountState(source=added.id, name=self._room.title(added), cli=added.cli,
                            folder=added.home, problem=problem or self._why(added.id), **said)

    def _why(self, id: str) -> str | None:
        """What is wrong with an account now, in the bar's words, or why it did not join; None: nothing. Of an added one
        also what the bar does not say, since the list holds no session of it."""
        key, judged = full_key(id, ""), self.verdict(id)                     # its verdict, an added one's
        said = self._sessions.said_of(key) if id == DEFAULT else self._sessions.problem(key)  # or its list's problem
        return self._unused.get(id) or judged or (None if said is None else said["message"])  # in words

    def _whose(self, name: str | None) -> str:
        """The id of the account that a person names, the default one's with no name."""
        if not name:                                                         # left out
            return DEFAULT                                                   # the one the app runs on
        with suppress(SourceGone):                                           # the default one, then
            return self._named(name).id                                      # those not used too
        return source_of(self._sources.named(name))                          # or refused, in words

    def _named(self, name: str) -> AddedSource:
        """The added account of that id, else of that name, whatever the case; `SourceGone` in words for none, and a
        `ValueError` for a name that two CLIs' accounts have."""
        for told in (lambda one: one.id, self._room.title):                  # an id before a name
            these = [one for one in self._kept if told(one).casefold() == name.casefold()]  # those not used too
            if len(these) > 1:                                               # which one would be meant?
                raise ValueError(f"there are several accounts called {name}: name one by its id "
                                 f"({', '.join(one.id for one in these)})")  # said
            if these:                                                        # this one
                return these[0]                                              # as it is kept
        there = ", ".join(one.label or one.id for one in self._kept) or "none"  # those that could be meant
        raise SourceGone(f"no added account is called {name}: there is {there}")  # said

    async def _let_go(self, id: str) -> None:
        """Nothing is selected any more, when the row selected is of the account `id`: the pane's program ends as when
        another row is picked, and the session runs on. Asked again after each wait: a person may pick meanwhile."""
        if self._windows is not None:                                        # there may be some
            await self._windows(id)                                          # back in the main one first
        while source_of(self._hub.view.selected) == id:                      # one of its rows
            self._sessions.let_go()                                          # the panels empty at once
            self._hub.apply(lambda view: select(view, None))                 # the start card
            self._sessions.follow_soon()                                     # rooted on nothing
            await self._terminal.attach(None)                                # the pane lets go of it

    async def _polled(self, row: object) -> None:
        """After every poll of any source: an account whose list failed is checked, at most every 30 s."""
        for check in tuple(self._checks.values()):                           # each asks for its own list
            await check.polled(row)                                          # it only schedules

    def _view_ended(self, kind: PtyKind) -> None:
        """A login ended in the pane, of whichever account: each is asked at once whether anybody is signed in."""
        for check in tuple(self._checks.values()):                           # the pane does not say whose it was
            check.view_ended(kind)                                           # any other view: nothing
