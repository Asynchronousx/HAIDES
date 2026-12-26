"""One session at rest, its CLI's record and its terminal, all made up: what `usecases/typing_rule` looks at. The rule
itself is the real one."""
from __future__ import annotations

import asyncio                                                               # a read that takes a moment
from contextlib import asynccontextmanager                                   # the terminal nobody sees
from types import SimpleNamespace                                            # a source
from dataclasses import replace                                              # a record that says more

from ade.model.row import Row
from ade.model.source import HELD, Capabilities, Source, source_of
from ade.model.terminal.program_status import Record as Said
from ade.model.turns import Event, Record, Told, record
from ade.usecases.typing_rule import Typist
from tests.fakes.clock import FakeClock
from tests.fakes.log import FakeLog

KEY = "a1b2c3d4"
TOLD = Capabilities(HELD, told=True, leads=True)


def row(key: str = KEY, **more) -> Row:
    """A session at rest after a turn."""
    given = dict(key=key, kind="background", cwd="/work", started_at=1, id=key, session_id=f"c-{key}", name=f"n {key}",
                 pid=7, state="done", status="idle", waiting_for=None, raw={"id": f"c-{key}"}, has_prompt=True)
    return Row(**{**given, **more})


def asked(text: str, mark: object = "m1", **more) -> Record:
    """A record whose last turn goes on."""
    return replace(record([Event(Told.PROMPT, text, fresh=True)], mark), **more)


def answered(text: str, words: str = "done", mark: object = "m1", **more) -> Record:
    """A record whose last turn has ended."""
    return replace(record([Event(Told.PROMPT, text, fresh=True), Event(Told.WORDS, words), Event(Told.ENDED)], mark), **more)


class View:
    """A terminal: what was typed in it by the rule."""

    def __init__(self):
        self.typed, self.opened = [], 0
        self.unsent = self.stirred = False
        self.steers, self.works = 0, 1
        self.spoken, self.doing = True, None

    def says(self, state: str) -> None:
        """Its program says what it does."""
        self.doing = Said(id="", state=state)

    def type_line(self, keys: str) -> None:
        self.typed.append(keys)


class Turns:
    """A record that says the next of `given`, and stays at the last."""

    def __init__(self, given):
        self.given, self.has_untold, self.on_line, self.reads, self.plainly = list(given), False, False, 0, True

    async def read(self, _row, _mark=None):
        self.reads += 1
        return self.given.pop(0) if len(self.given) > 1 else self.given[0]

    def asks_plainly(self) -> bool:
        return self.plainly

    async def untold(self, _row) -> bool:
        return self.has_untold

    def unsent(self, _screen: bytes):
        return self.on_line


class Unseen:
    """Terminals nobody sees: how many were opened, and their sizes."""

    def __init__(self, view: View):
        self.view, self.sizes = view, []

    @property
    def opened(self) -> int:
        return len(self.sizes)

    @asynccontextmanager
    async def on(self, _source, _row, size, _line):
        self.sizes.append(size)
        yield self.view, lambda: b""


class Rig:
    """The rule over one CLI. `during_poll` happens while the list is read for the last look."""

    def __init__(self, rows=None, records=None, can: Capabilities = TOLD):
        self.clock, self.view, self.rows = FakeClock(), View(), [row()] if rows is None else rows
        self.source, self.turns = Source("", "made-up", "Made-up CLI", None, can), Turns(records or [answered("x")])
        self.unseen, self.keys, self.sizes = Unseen(self.view), {}, {}
        self.during_poll, self.overlap, self._now, self.unlisted = None, 0, 0, False
        self.typist = Typist(self, self, self.unseen, self.clock, FakeLog(), self.last_key,
                             lambda key: self.sizes.get(key, (80, 24)))

    # what the rule asks of the sources, the source and the sessions
    def of(self, _key: str):
        async def view(_row):
            self.view.opened += 1
            return self.view
        return SimpleNamespace(source=self.source, turns=self.turns, view=view)

    def shown_rows(self):
        return tuple(self.rows)

    def unread(self, _key: str) -> bool:
        return self.unlisted

    async def poll_once(self, _key: str = "") -> None:
        self._now += 1
        self.overlap = max(self.overlap, self._now)
        await asyncio.sleep(0)
        if self.during_poll is not None:
            self.during_poll()
        self._now -= 1

    def last_key(self, key: str, any_of_its: bool):
        there = [at for one, at in self.keys.items() if one == key or any_of_its and source_of(one) == source_of(key)]
        return max(there, default=None)
