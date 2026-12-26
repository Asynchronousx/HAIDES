"""Never two programs in one conversation: whether a conversation has a process under another account of its CLI,
asked at every door that starts one (`Lifecycle.resume`, `restart`, `trust_and_resume`, a pane that attaches, a
terminal that nobody sees). Claude Code starts the second one without a word, and each of the two then lacks what the
other was told (measured with 2.1.358).

Two accounts may each hold a conversation of one id that is not one conversation: a person copied a folder, and went
on in both. So the texts tell it (`SameConversation.shares`), never the id alone.
"""
from __future__ import annotations

import asyncio                                                               # several accounts at once
from typing import Awaitable, Callable, Iterable                              # what is waited for, and asked

from ade.adapters.clock import Clock                                         # how long an answer is waited for
from ade.adapters.source_port import SessionSource, same_of                  # an account
from ade.model.command_line import CliError                                  # an account that cannot be asked
from ade.model.same_conversation import OUT_RUNS, RUNS, SILENT, alive        # who holds it; the words
from ade.model.session import Row                                            # a session
from ade.model.source import full_key, own_row, source_of                    # whose it is
from ade.usecases.sessions import Sessions                                   # the lists
from ade.usecases.sources import Sources                                     # the accounts


WAITS_S = 10.0                                                               # for the answer of an account: at a start of
#                                                                              the app it is asked who it is first
AGAIN_S = 10.0                                                               # within which a second press is a person's word


class RunsElsewhere(ValueError):
    """It has a process under another account, or nobody knows: nothing was started."""


class Silent(RunsElsewhere):
    """An account that has the conversation gave no answer: nobody knows."""


class OneAlive:
    """The question, over the accounts there are now, and those that were taken out of the app (`usecases/places`)."""

    def __init__(self, sources: Sources, sessions: Sessions, clock: Clock, waking: Callable[[Row], bool]):
        """Nothing is read. `waking`: whether a pane is bringing a row up just now, whose process no list says yet."""
        self._sources, self._sessions, self._clock, self._waking = sources, sessions, clock, waking
        self._out: Callable[[str], Iterable[SessionSource]] = lambda cli: ()  # none was taken out
        self._asked: dict[tuple[str, str], float] = {}                       # who was told that nobody knows, and when

    def use_places(self, given: Callable[[str], Iterable[SessionSource]]) -> None:
        """The accounts of a CLI that were taken out of the app."""
        self._out = given

    def others(self, key: str) -> tuple[SessionSource, ...]:
        """The other accounts of the CLI that `key` is of, those that can hold one conversation with it."""
        mine = self._sources.of(key)
        if same_of(mine) is None:                                            # its accounts share nothing
            return ()
        return tuple(one for one in self._sources.all() if one is not mine and one.source.cli == mine.source.cli
                     and same_of(one) is not None)

    async def holders(self, key: str, conversation: str) -> tuple[SessionSource, ...]:
        """Those of them that have the text of `conversation` (as its CLI calls it) that the account of `key` has, or of
        which that is not known."""
        return await self._holding(self.others(key), key, conversation)

    async def refuse(self, key: str, conversation: str | None, person: bool = False) -> None:
        """`RunsElsewhere`, in one line, unless every other account that has the conversation of the row `key` was read
        just now and has no process in it, and no other row of its own account has one. One that gives no answer refuses
        it too (`Silent`), but for a person (`person`) who asks a second time within `AGAIN_S`."""
        if conversation is not None and self._second(key, conversation):
            await self._sessions.poll_once(key)                              # it may have ended since the last read
            if self._second(key, conversation):
                raise RunsElsewhere(RUNS.format(label=self._sources.of(key).source.label))
        asked, pressed = (source_of(key), conversation), self._clock.monotonic()  # before the wait for an answer
        try:
            await self.refuse_others(key, conversation)
        except Silent:
            if not person:                                                   # nothing starts by itself on a guess
                raise
            told, self._asked[asked] = self._asked.get(asked, float("-inf")), self._clock.monotonic()
            if pressed - told > AGAIN_S:                                     # the first press, not the second
                raise

    async def refuse_others(self, key: str, conversation: str | None) -> None:
        """The same of the other accounts alone, whoever asks: for what ends the session of this one itself."""
        if conversation is None or same_of(mine := self._sources.of(key)) is None:
            return
        silent = None
        for one in await self.holders(key, conversation):
            its, label = full_key(one.source.id, ""), one.source.label
            read = await self._within(self._sessions.poll_once(its))
            if not read or self._sessions.problem(its) is not None or self._sessions.unread(its):
                silent = silent or label                                     # another one may say that it runs there
            elif self._held_by(conversation, self._sessions.rows_of(its)):
                raise RunsElsewhere(RUNS.format(label=label))
        for one in await self._holding(tuple(self._out(mine.source.cli)), key, conversation):
            rows = await self._rows(one)
            if rows is None:
                silent = silent or one.source.label
            elif alive(conversation, rows) is not None:
                raise RunsElsewhere(OUT_RUNS.format(label=one.source.label))
        if silent is not None:
            raise Silent(SILENT.format(label=silent))

    def _second(self, key: str, conversation: str) -> bool:
        """Whether another row of the account of `key` has a process in it."""
        return alive(conversation, self._sessions.rows_of(key), key) is not None

    def _held_by(self, conversation: str, rows: Iterable[Row]) -> bool:
        """Whether one of `rows` has a process in it, or is being brought up."""
        rows = tuple(rows)
        return alive(conversation, rows) is not None or any(row.session_id == conversation and self._waking(row)
                                                            for row in rows)

    async def _holding(self, accounts: tuple[SessionSource, ...], key: str, talk: str) -> tuple[SessionSource, ...]:
        """Those of `accounts` that have the text that the account of `key` has of it, or may have."""
        if not accounts or not (file := await _file(self._sources.of(key), talk)):  # nothing they could share
            return ()
        found = await asyncio.gather(*(_shares(one, file) for one in accounts))
        return tuple(one for one, shares in zip(accounts, found) if shares)

    async def _rows(self, one: SessionSource) -> tuple[Row, ...] | None:
        """The list of an account that the app has no more, read now; None: it cannot be."""
        found: list[tuple[Row, ...]] = []

        async def read() -> None:
            """Once."""
            found.append((await one.read_rows()).rows)
        try:
            return found[0] if await self._within(read()) else None
        except (CliError, OSError, ValueError):                              # its program, its folder
            return None

    async def _within(self, work: Awaitable[None]) -> bool:
        """`work`, waited for until its time is up: whether it was done. It goes on alone then."""
        task, late = asyncio.ensure_future(work), asyncio.get_running_loop().create_future()
        timer = self._clock.call_later(WAITS_S, lambda: late.done() or late.set_result(None))
        await asyncio.wait({task, late}, return_when=asyncio.FIRST_COMPLETED)
        timer.cancel()
        if task.done():
            task.result()                                                    # its error is the caller's
            return True
        task.add_done_callback(lambda ended: ended.cancelled() or ended.exception())  # nobody else hears of it
        return False

    async def resting(self, key: str, conversation: str | None) -> tuple[Row, ...]:
        """The rows of that conversation that rest in the other accounts, read just now, first those that hold something
        of a person's: their CLI may keep them, and the rest is then not touched. `RunsElsewhere` as `refuse_others`: the
        session of this account may run, for it is ended first."""
        if conversation is None:
            return ()
        await self.refuse_others(key, conversation)                          # none is taken from under a program
        drawn = {row.key for row in self._sessions.shown_rows()}             # a row of its own is a conversation of its own
        found = [(one, row) for one in await self.holders(key, conversation)
                 for row in self._sessions.rows_of(full_key(one.source.id, ""))
                 if row.session_id == conversation and row.kind == "background" and row.key not in drawn]
        keeps = [(await same_of(one).stood(own_row(row))).keeps for one, row in found]
        return tuple(row for _, (_, row) in sorted(zip(keeps, found), key=lambda pair: not pair[0]))

    async def barred(self, row: Row, person: bool = False) -> str | None:
        """Why no pane may attach `row`, or None; `person`: somebody pressed for it. One that runs here is attached though
        another account gives no answer: nothing is started."""
        try:
            await self.refuse(row.key, own_row(row).session_id, person)
        except Silent as why:
            return None if row.pid is not None else str(why)
        except RunsElsewhere as why:
            return str(why)
        return None

    async def held(self, key: str) -> frozenset[str]:
        """The conversations of the account of `key`, as its CLI calls them, that a row holds: every one it lists or
        that is drawn of it, and those that go on, or run, in another account of its CLI. None of them is offered, nor
        resumed: its row opens it."""
        listed, shown = self._sessions.rows_of(key), self._sessions.shown_rows()
        mine = {row.session_id for row in (*listed, *shown) if row.session_id and source_of(row.key) == source_of(key)}
        drawn, others = {row.key for row in shown}, self.others(key)
        every = {one.source.id: (*self._sessions.rows_of(full_key(one.source.id, "")), *shown) for one in others}
        away = {row.session_id for id, rows in every.items() for row in rows
                if row.session_id and source_of(row.key) == id and (row.pid is not None or row.key in drawn)}
        same = [talk for talk in sorted(away - mine) if await self.holders(key, talk)]  # not only one id
        return frozenset(mine.union(same))


async def _file(source: SessionSource, conversation: str) -> str | None:
    """Where the account has it; None: nowhere, or it cannot be read."""
    try:
        return await same_of(source).file(conversation)
    except (OSError, ValueError):
        return None


async def _shares(source: SessionSource, file: str) -> bool:
    """Whether it has that text; where that is not known (its folder cannot be read, or its CLI has not said yet that it
    is its own) it is taken for a yes: its list then decides."""
    try:
        return await same_of(source).shares(file)
    except (OSError, ValueError):
        return True
