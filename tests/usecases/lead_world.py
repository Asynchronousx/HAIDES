"""Sessions that take orders, all made up, with nobody at the keys: who leads, its desk and the typing rule are the real
ones over them. Whatever is typed where it must not be is kept in `broken`."""
from __future__ import annotations

import asyncio                                                               # what was started has to run
from dataclasses import replace                                              # a session's row
from types import SimpleNamespace                                            # a source, a caller, a hub

from ade.adapters.source_port import BEGINNING
from ade.model.own_program import Program
from ade.model.source import HELD, Capabilities, Source, full_key, source_of
from ade.model.turns import Event, Told, record
from ade.usecases.lead import Lead
from ade.usecases.order_parts import Parts
from ade.usecases.typing_rule import QUIET_S, Typist
from tests.fakes.clock import FakeClock
from tests.fakes.log import FakeLog
from tests.usecases.lead_rig import row

VARIABLE = "MADE_UP_SESSION_ID"
LEAD, PROGRAM = "lead0000", Program()


class Session:
    """One session: its row, its record, and its terminal in one."""

    def __init__(self, world: World, key: str, **more):
        self.world, self.row, self.events = world, row(key, **more), []
        self.unsent = self.stirred = self.swallows = False
        self.steers, self.works = 0, 1
        self.spoken, self.doing, self.freedom = True, None, ""
        self.say("before", "ready")                                          # one turn is over

    def say(self, prompt: str, words: str | None = None, hand: bool = True) -> None:
        """A prompt, and its answer when there is one."""
        self.events.append(Event(Told.PROMPT, prompt, hand=hand))
        self.set(state="working", status="busy", turn_over=None)
        if words is not None:
            self.answer(words)

    def answer(self, words: str) -> None:
        """The turn ends with these words; with none it was cut. One that says that it waits is listed as Claude Code
        lists it: at work, with a quiet process."""
        self.events += [Event(Told.WORDS, words), Event(Told.ENDED)] if words else [Event(Told.CUT)]
        waits = "I wait" in words
        self.set(state="working" if waits else "done", status="idle", waiting_for=None)

    def runs_on(self, words: str) -> None:
        """The turn ends with these words while a program that it started runs on, as Claude Code lists it."""
        self.answer(words)
        self.set(state="working", status="busy", turn_over=True)

    def goes_on(self, words: str | None = None) -> None:
        """A task of its own has ended: its CLI gives it a prompt, which nobody typed."""
        self.say("<task-notification>the tests", words, hand=False)

    def set(self, **more) -> None:
        """Its row is another."""
        self.row = replace(self.row, **more)

    def type_line(self, keys: str) -> None:
        """What the rule types: kept, and taken as its CLI does."""
        text = keys.removeprefix("\x1b[200~").removesuffix(" \x1b[201~\r")
        quiet = self.world.keys.get(self.row.key)
        if self.row.status != "idle" and self.row.turn_over is None or self.row.waiting_for or self.unsent or self.stirred or \
                quiet is not None and self.world.clock.monotonic() - quiet < QUIET_S or self.row not in self.world.shown_rows():
            self.world.broken.append((self.row.key, text))
        self.world.typed.append((self.row.key, text))
        if not self.swallows:
            self.say(text)


class World:
    """The sessions, by their keys: the first is the one to lead."""

    def __init__(self, *keys: str, file=None, session=Session, enter_s=0.0):
        self.clock, self.typed, self.broken, self.keys, self.pushed = FakeClock(), [], [], {}, {}
        self.listeners, self.unlisted, self.setting = [], False, "on"        # what the person's setting says
        self.of_all = {key: session(self, key) for key in (LEAD, *keys)}
        self.can = {source: Capabilities(HELD, told=True, leads=True) for source in ("", "second")}
        typist = Typist(self, self, None, self.clock, FakeLog(), self.last_key, lambda _key: (80, 24), enter_s=enter_s)
        self.lead = Lead(Parts(self, self, typist, self.clock, FakeLog(), lambda: PROGRAM, lambda: None),
                         SimpleNamespace(put=self.pushed.__setitem__), file, lambda: self.setting)

    @property
    def allowed(self) -> bool:
        """Whether one that the person picks may lead."""
        return self.setting != "off"

    @allowed.setter
    def allowed(self, on: bool) -> None:
        self.setting = "on" if on else "off"

    def __getitem__(self, key: str) -> Session:
        return self.of_all[key]

    # ---- the sources ----
    def of(self, key: str):
        async def view(own):
            one = self[full(own.key)]
            if one.row.pid is None:                                          # asleep: it is there again, at rest
                one.set(pid=7, status="idle")
            return one

        def full(own: str) -> str:
            return full_key(source_of(key), own)
        source = Source(source_of(key), "made-up", "Made-up CLI", None, self.can[source_of(key)], variable=VARIABLE)
        turns = SimpleNamespace(read=lambda own, mark=None: self.read(full(own.key), mark), untold=self.never)
        return SimpleNamespace(source=source, turns=turns, view=view)

    async def read(self, key: str, mark):
        await asyncio.sleep(0)
        if key not in self.of_all:
            return None
        since = 0 if mark is BEGINNING else mark
        its = self[key]
        events = [one._replace(fresh=since is not None and at >= since) for at, one in enumerate(its.events)]
        return replace(record(events, len(its.events)), unasked=its.freedom == "all")

    async def never(self, _row) -> bool:
        return False

    # ---- the sessions ----
    def shown_rows(self):
        return tuple(one.row for one in self.of_all.values())

    rows = shown_rows

    def on_read(self, listener) -> None:
        self.listeners.append(listener)

    def record_of(self, _key: str) -> None:
        return None                                                          # every session is the app's own

    def unread(self, _key: str) -> bool:
        return self.unlisted

    async def poll_once(self, _key: str = "") -> None:
        await asyncio.sleep(0)

    def last_key(self, key: str, _any: bool):
        return self.keys.get(key)

    # ---- time ----
    async def go(self, seconds: float = 0.0) -> None:
        """Time passes, the rows are read, and what that started runs to its end."""
        await self.clock.advance(seconds)
        for listener in self.listeners:
            await listener(None)
        await self.settle()

    async def settle(self) -> None:
        """What was started runs to its end."""
        for _ in range(400):
            await asyncio.sleep(0)

    async def led(self, **ids) -> SimpleNamespace:
        """The first session leads, by the person's press: a caller with its id."""
        await self.lead.lead_on(self[LEAD].row)
        await self.go()
        return SimpleNamespace(ids={VARIABLE: f"c-{LEAD}", **ids})

    @property
    def state(self):
        """What the page has."""
        return self.pushed.get("lead")
