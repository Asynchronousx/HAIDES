"""The orders of the session that leads: each waits, is typed once under the typing rule (`usecases/typing_rule`), is
followed in its CLI's own record until it is answered, and the lead is told with one line that holds numbers alone.

One desk for one leading; it is gone with it. Nothing here runs by itself: it looks after a read of the rows while there
is something to follow (`busy`), and at the instant that something waits for. A read is not held up by it: a look is a
task of its own, one at a time.
"""
from __future__ import annotations

import asyncio                                                               # one look at a time
from dataclasses import replace                                              # what is known of an order
from typing import Awaitable                                                 # a look

from ade.adapters.source_port import BEGINNING                               # a whole record is new
from ade.model.control import wakeable                                      # started again by a command alone
from ade.model.lead_need import NO_PROMPTS, Need                             # what the person is asked
from ade.model.orders import (FURTHER, OPEN, OUT, TOLD, UNREADABLE, Order, State, go_on_line, moved, news_line, no_line,
                              order_text, too_many, unheard_words)                       # an order's rules
from ade.model.rest import STOPPED, rest_of                                  # what a row says
from ade.model.row import Row                                                # a session
from ade.model.session import quiet_at_work, waits_on_own                    # between two steps, or waiting
from ade.model.source import HELD, own_row, source_of                        # as its source knows it; its account
from ade.model.turns import Record, plain                                    # what a CLI's record says
from ade.usecases.lead_asks import Asks, same                                # the questions
from ade.usecases.lead_line import TAKEN_S, LeadLine                         # whether the lead heard; until a line counts
from ade.usecases.lead_waits import BEHIND, FAILED, NO, SOON                 # why an order waits
from ade.usecases.order_parts import Parts, Sent                             # its collaborators; a typed order
from ade.usecases.typing_rule import GONE, UNREAD, Done                      # the one place that types

SETTLES_S = 30.0                                                             # at rest with its turn still open there
OVER = "the leading ended"
FAULT = "HAIDES failed at it, and does not try again"
WAKE = "`haides restart {key}` starts it again: then give the order once more"
HALTED = "it is stopped"


class OrderDesk:
    """The orders of one leading."""

    def __init__(self, lead: str, parts: Parts):
        """No order yet. `lead`: the key of the session that leads."""
        self.lead, self._parts = lead, parts
        self.asks = Asks(parts.stopped, self._row)                           # what the person is asked
        self.held = ""                                                       # why the last line for the lead was not typed
        self.over = False                                                    # nothing is typed any more
        self._orders: dict[int, Order] = {}                                  # by number
        self._sent: dict[int, Sent] = {}
        self._line = LeadLine()                                              # what was typed into the lead
        self._news: set[int] = set()                                         # over, and the lead was not told
        self._again: dict[str, tuple[float, tuple]] = {}                     # → no look before then, while its row is the same
        self._whys: dict[str, str] = {}                                      # → why the last order for it waits
        self._starting = 0                                                   # starts under way: they are open already
        self._lock, self._task, self._timer = asyncio.Lock(), None, None

    # ---- what the lead asks -----------------------------------------------------------------------------------------
    async def give(self, key: str, text: str) -> Order:
        """One more order for `key`, typed now if it can be: what became of it. `ValueError` for a text that is none, and
        while too many are open."""
        typed = order_text(text)
        self._there()
        self._room()
        self._parts.stopped.back(key)                                        # it is in the list: hidden once, and shown again
        behind = any(one.to == key and one.state in OPEN for one in self._orders.values())
        number = self._new(Order(len(self._orders) + 1, key, typed, why=BEHIND if behind else ""))
        await self.look()
        self._news.discard(number)                                           # its answer says it
        if self.over and self._orders[number].state in (State.WAITS, State.DROPPED):  # it ended meanwhile
            self._there()
        return replace(self._orders[number], why=OVER) if self.over else self._orders[number]

    def moved_to(self, lead: str) -> None:
        """The session that leads has another key."""
        self.lead = lead
        self._line.moved()

    def told_moved(self, key: str, to: str) -> None:
        """The session `key` goes on with another account, where its row is `to`: its orders go along. What was typed is
        followed in the record it was typed into, which both accounts have, or which holds all there is of it."""
        self.asks.moved(key, to)
        for number, order in self._orders.items():
            if order.to == key:
                self._orders[number] = replace(order, to=to)
                if number in self._sent:
                    self._sent[number].seen, self._sent[number].rests = (), None  # looked at anew
        self._again.pop(key, None)
        self.soon()

    def _room(self) -> None:
        """`ValueError` while as many orders are open as there may be."""
        if (why := too_many(self.out() + self._starting)) is not None:
            raise ValueError(why)

    def _there(self) -> None:
        """`ValueError` once the leading is over: nothing is promised any more."""
        if self.over:
            raise ValueError(f"{OVER}: nothing was typed")

    def leads_on(self) -> None:
        """`ValueError` once the leading is over, for a start that is under way: nothing begins after that."""
        if self.over:
            raise ValueError(f"{OVER}: nothing was started")

    def starting(self, text: str) -> str:
        """The first prompt of a session that the lead starts, or `ValueError`: no text, or too many are open."""
        typed = order_text(text)
        self._there()
        self._room()
        self._starting += 1                                                  # until `started` or `not_started`
        return typed

    def starts_unasked(self, source: str) -> bool:
        """Whether a session that was started here on the account `source` works without asking for permission: the next
        one there will too."""
        return any(self._sent[one.number].mark is BEGINNING and source_of(one.to) == source
                   and self.asks.works_unasked(one.to) for one in self._orders.values() if one.number in self._sent)

    def not_started(self) -> None:
        """That start came to nothing."""
        self._starting -= 1

    def started(self, key: str, text: str) -> Order:
        """The session `key` was started with `text`: its first prompt is an order, and nobody follows it when the
        leading has ended meanwhile."""
        self._starting -= 1
        number = self._new(moved(Order(len(self._orders) + 1, key, text), State.TYPED))
        if self.over:
            self._orders[number] = moved(self._orders[number], State.ENDED, OVER)
        self._sent[number] = Sent(BEGINNING, self._parts.clock.monotonic())
        self._after()
        return self._orders[number]

    def read(self, number: int) -> None:
        """The lead has the answer to an order."""
        if self._orders[number].state is State.ANSWERED:
            self._orders[number] = moved(self._orders[number], State.READ)
            self._news.discard(number)
            self._line.anew(number)                                          # it knows, whatever it has heard
            self._parts.changed()

    # ---- what the person says -----------------------------------------------------------------------------------------
    def yes(self, key: str, kind: str) -> None:
        """The person allows what is asked of the session `key`, by the kind they were shown: what waited for it goes on.
        `ValueError` when another question is open by then, or none: nobody has read that one."""
        self.asks.yes(Need(kind, key))
        self._again.clear()
        self._parts.changed()
        self.soon()

    def no(self, key: str, kind: str) -> None:
        """The person does not allow it: every order that waits for that yes is refused, and the lead is told."""
        need = Need(kind, key)
        self.asks.no(need)
        for order in [one for one in self._orders.values() if one.state is State.WAITS]:
            row = self._row(order.to)
            asked = None if row is None else self.asks.of(row, self.lead)
            if asked is not None and same(asked, need):
                self._over(order, State.REFUSED, NO)
        self._parts.changed()
        self.soon()

    async def end(self) -> None:
        """The leading is over: what was not typed is dropped, once the look under way has ended. What was typed goes
        on in its session, and nobody follows it here."""
        self.over = True                                                     # nothing is typed from this moment on
        if self._timer is not None:
            self._timer.cancel()
        async with self._lock:
            for number, order in self._orders.items():
                if order.state is State.WAITS:
                    self._orders[number] = moved(order, State.DROPPED, OVER)
                elif order.state in OUT:
                    self._orders[number] = moved(order, State.ENDED, OVER)

    # ---- what is told ------------------------------------------------------------------------------------------------
    @property
    def busy(self) -> bool:
        """Whether there is something to follow, or an answered session is another than when it was last looked at."""
        return self._owed() or any(self._answered_last(one) and self._stirs(one) for one in self._orders.values())

    @property
    def engaged(self) -> bool:
        """Whether the lead has something open: an order without an answer, a start under way, a question to the person,
        or a line that it has not heard."""
        return bool(self.out() or self._starting or self._news or self.asks.need or self.asks.owed or self._line.owed)

    def _owed(self) -> bool:
        """Whether an order is out or waits, or the lead has something to hear."""
        return bool(self._news or self.asks.owed or self._line.owed) or any(
            one.state is State.WAITS or self._followed(one) for one in self._orders.values())

    def orders(self) -> tuple[Order, ...]:
        """All of them, the first first."""
        return tuple(self._orders.values())

    def last(self, key: str) -> Order | None:
        """The last order that the session `key` was given: one that reached it, or one that waits."""
        return next((one for one in reversed(self._orders.values()) if one.to == key), None)

    def mark(self, number: int) -> object:
        """Where the record ended before that order; None for one that was not typed."""
        return self._sent[number].mark if number in self._sent else None

    def unheard(self) -> str:
        """What the lead has not heard, though it was typed there twice; "" for nothing."""
        return unheard_words([self._orders[one] for one in self._line.unheard if one in self._orders],
                             any(one not in self._orders for one in self._line.unheard))

    def out(self) -> int:
        """How many are at work, or wait."""
        return sum(one.state in OPEN for one in self._orders.values())

    # ---- the looks ----------------------------------------------------------------------------------------------------
    def soon(self) -> None:
        """Look in a moment, in a task of its own; nothing when one is on its way."""
        if self.over or self._task is not None and not self._task.done():
            return
        self._task = asyncio.get_running_loop().create_task(self.look())

    async def look(self) -> None:
        """Follow what was typed, type what can be, tell the lead."""
        async with self._lock:
            if self.over:
                return
            await self._follow()
            self.asks.again()
            for key in dict.fromkeys(one.to for one in self._orders.values() if one.state is State.WAITS):
                await self._safely(self._first(key), key)
            await self._safely(self._tell(), self.lead)
        self._after()

    async def _follow(self) -> None:
        """What became of each order that is in its session. A fault of one leaves the others as they are."""
        for order in [one for one in self._orders.values() if self._followed(one) and self._due(one.to)]:
            await self._safely(self._became(order), order.to)
        for order in [one for one in self._orders.values() if self._answered_last(one) and self._stirs(one)]:
            await self._safely(self._went_on(order), order.to)

    def _followed(self, order: Order) -> bool:
        """Whether something may still come of it: one that was not taken in time may be taken late."""
        there = order.state is State.NOT_TAKEN and self._row(order.to) is not None
        return order.state in OUT or there

    def _answered_last(self, order: Order) -> bool:
        """Whether it is answered and the last that its session was given: that one may go on by itself."""
        return order.state in (State.ANSWERED, State.READ) and self._row(order.to) is not None and not any(
            one.to == order.to and one.number > order.number and one.number in self._sent for one in self._orders.values())

    def _stirs(self, order: Order) -> bool:
        """Whether its session may have said more since the last look."""
        sent = self._sent[order.number]
        return sent.seen != self._seen(order.to) or self._parts.clock.monotonic() - sent.read >= TAKEN_S

    async def _went_on(self, order: Order) -> None:
        """Tell the lead of each turn that the session began by itself after its answer, once it is over: a task of its
        own that has ended. No order is counted for it."""
        sent, row = self._sent[order.number], self._row(order.to)
        sent.seen, sent.read = self._seen(order.to), self._parts.clock.monotonic()
        record = await self._parts.sources.of(order.to).turns.read(own_row(row), sent.mark)
        turns = 0 if record is None else len(record.more(order.text))
        if turns > sent.more:
            sent.more = turns
            if order.number not in self._news:                               # else it hears of the answer still
                self._over(order, State.ANSWERED, FURTHER)

    async def _safely(self, work: Awaitable[None], key: str) -> None:
        """Do `work` about the session `key`; whatever goes wrong there is said in the log and stops nothing else."""
        try:
            await work
        except Exception as error:                                           # noqa: BLE001 — of one session alone
            self._parts.log.event("order.fault", session=key, error=type(error).__name__)  # its kind, no text
            self._later(key, SETTLES_S)

    async def _became(self, order: Order) -> None:
        """What became of one order."""
        sent, row, now = self._sent[order.number], self._row(order.to), self._parts.clock.monotonic()
        if row is None:
            if not self._parts.unread(order.to):                             # deleted, hidden, its account gone
                return self._over(order, State.ENDED, GONE)
            sent.at = now                                                    # nobody knows: no time passes
            return None
        if row.waiting_for is not None:                                      # it asks its person: it can take nothing
            sent.at = now
        seen, same = (row.state, row.status, row.pid, row.waiting_for), now - sent.read < TAKEN_S
        if seen == sent.seen and (order.state is State.WORKING and row.status == "busy" and row.state != "done"
                                  and not waits_on_own(row)
                                  or order.state is State.NOT_TAKEN and same):
            return None                                                      # it goes on: nothing to read
        sent.seen, sent.read = seen, now
        record = await self._parts.sources.of(order.to).turns.read(own_row(row), sent.mark)
        if record is not None and record.unasked:                            # so do later starts on its account
            self.asks.knows_unasked(order.to)
        turn = None if record is None or self._anothers(order, record) else record.given(order.text)
        if turn is None:
            return self._unfound(order, sent, row, record is not None)
        late = [one for one in self._orders.values() if one.state is State.NOT_TAKEN and one.to == order.to]
        if late == [order]:
            self._parts.typist.taken(order.to)                               # nothing of ours stands there unsent
        if not turn.open:
            sent.more = len(record.more(order.text))                         # said with the answer
            return self._over(order, State.ANSWERED if turn.words.strip() and not turn.cut else State.ENDED, "")
        if order.state is not State.WORKING:
            self._orders[order.number] = moved(order, State.WORKING)
            self._news.discard(order.number)                                 # «not taken» is true no more
        if rest_of(row).now and row.pid is not None and await self._parts.typist.broken.over(row):  # it was stopped in it
            return self._over(self._orders[order.number], State.ENDED, "")
        return self._settled(self._orders[order.number], sent, row, "")

    def _anothers(self, order: Order, record: Record) -> bool:
        """Whether the prompt that stands there is that of a later order: the same words given again after this one was
        not taken. One prompt answers one order."""
        later = sum(one.to == order.to and one.number > order.number and one.number in self._sent
                    and one.state is not State.NOT_TAKEN and plain(order.text) in plain(one.text)
                    for one in self._orders.values()) if order.state is State.NOT_TAKEN else 0
        return 0 < record.times(order.text) <= later

    def _unfound(self, order: Order, sent: Sent, row: Row, readable: bool) -> None:
        """Its turn is not in the record: not taken in time, or the record cannot be read, or not that far back."""
        rest = rest_of(row)
        silent = rest.ever and not rest.now and row.status != "busy"         # it neither works nor rests
        if order.state is State.TYPED and (readable or silent):
            if self._parts.clock.monotonic() - sent.at >= TAKEN_S:           # never typed again by itself
                self._over(order, State.NOT_TAKEN, "")
                self._parts.typist.stands(order.to)
        elif order.state in OUT:
            self._settled(order, sent, row, UNREADABLE)

    def _settled(self, order: Order, sent: Sent, row: Row, why: str) -> None:
        """A turn that is not known to have ended while the session rests, or is gone: nothing more is told of it."""
        rest, now = rest_of(row), self._parts.clock.monotonic()
        waits = (quiet_at_work(row) or waits_on_own(row)) and not why        # between two steps of a turn that is open
        if waits or not rest.now and rest.ever:                              # at work, or it asks
            sent.rests = None
        elif sent.rests is None:
            sent.rests = now
        elif now - sent.rests >= SETTLES_S:
            self._over(order, State.ENDED, why)

    async def _first(self, key: str) -> None:
        """The first order that waits for `key`, and the one after it when that one is refused."""
        while any(one.to == key and one.state is State.WAITS for one in self._orders.values()):
            known = self.out()
            await self._next(key)
            if self.out() == known:                                          # it is typed, or waits on
                return

    async def _next(self, key: str) -> None:
        """Type the first order that waits for `key`, when it can be."""
        order = next(one for one in self._orders.values() if one.to == key and one.state is State.WAITS)
        row = self._row(key)
        if any(one.to == key and one.state in OUT for one in self._orders.values()):  # one at a time
            return self._waits(order, BEHIND)
        if row is None:                                                      # gone, or the list could not be read
            unread = self._parts.unread(key)
            return self._waits(order, UNREAD) if unread else self._over(order, State.REFUSED, GONE)
        rest = rest_of(row)
        if not rest.ever and row.state != "error":                           # it does not run, and no line can wake it
            why = HALTED if rest.why == STOPPED and not self._parts.stopped.asks(row) else rest.why  # by the lead itself
            return self._over(order, State.REFUSED, f"{why}. {WAKE.format(key=key)}" if wakeable(row) else why)
        if (need := self.asks.of(row, self.lead)) is not None:
            return self._waits(order, self.asks.ask(need))
        if not self._due(key):
            return self._waits(order, order.why or self._whys.get(key, SOON))

        def wanted(record: Record) -> str | None:
            """The last word before it is typed: why not."""
            if self.over:
                return OVER
            if self._held(key):                                              # stopped at this moment
                return STOPPED
            if self._failed(key, record):
                return FAILED
            return self.asks.ask(Need(NO_PROMPTS, key)) if record.unasked and self.asks.unasked(key) else None
        try:
            said = await self._parts.typist.type(key, order.text, wanted)
        except Exception:                                                    # it may stand there: never typed again
            self._over(order, State.REFUSED, FAULT)
            raise
        if said.done is Done.TYPED:
            self._orders[order.number] = moved(order, State.TYPED)
            self._sent[order.number] = Sent(said.mark, self._parts.clock.monotonic())
            self._again.pop(key, None)                                       # it is followed from now on
        elif said.done is Done.REFUSED:
            self._over(order, State.REFUSED, said.why)
        else:
            self._waits(order, said.why)
            self._later(key, said.again)

    def _held(self, key: str) -> bool:
        """Whether a line typed into `key` would wake what the person stopped."""
        row = self._row(key)
        return row is not None and self._parts.stopped.holds(row)

    def _failed(self, key: str, record: Record) -> bool:
        """Whether the last turn ended by a failure that only the record tells: it was cut short, and the person's last key
        there was the Enter that began it, not one that stops it. Claude Code's own list says it."""
        cut = record.last is not None and record.last.cut
        return cut and self._parts.hands is not None and self._parts.hands.entered_last(key) \
            and self._parts.sources.of(key).source.can.open == HELD

    async def _tell(self) -> None:
        """One line for the lead of all that is new, once the one before it was heard."""
        again = await self._line.look(self._row(self.lead), self._lead_record, self._parts.clock.monotonic())
        self._news |= {one for one in again if one in self._orders}
        self.asks.go_on[:0] = [one for one in again if isinstance(one, str)]
        self.asks.said_no[:0] = [one[1] for one in again if isinstance(one, tuple)]
        if self._line.out is not None:
            return
        news = [self._orders[number] for number in sorted(self._news) if self._orders[number].state in TOLD]
        if not (news or self.asks.go_on or self.asks.said_no):
            self.held = ""
            return
        if not self._due(self.lead):
            return
        program = self._parts.program_of(self._row(self.lead))               # a person reads the line as well
        line = news_line(news, program) if news else go_on_line(self.asks.go_on, program) if self.asks.go_on \
            else no_line(self.asks.said_no)
        said = await self._parts.typist.type(self.lead, line, lambda _record: OVER if self.over else
                                             STOPPED if self._held(self.lead) else None)
        self.held = "" if said.done is Done.TYPED else said.why
        if said.done is Done.TYPED:
            items = [one.number for one in news] or self.asks.go_on or [("no", one) for one in self.asks.said_no]
            self._line.typed(line, said.mark, items, self._parts.clock.monotonic())
            if news:
                self._news -= {*items}
            elif self.asks.go_on:
                self.asks.go_on = []
            else:
                self.asks.said_no = []
        else:
            self._later(self.lead, said.again)

    async def _lead_record(self, mark: object) -> Record | None:
        """What the lead's own record says after `mark`."""
        row = self._row(self.lead)
        return None if row is None else await self._parts.sources.of(self.lead).turns.read(own_row(row), mark)

    # ---- inside -------------------------------------------------------------------------------------------------------
    def _row(self, key: str) -> Row | None:
        """The session as last read."""
        return next((one for one in self._parts.sessions.shown_rows() if one.key == key), None)

    def _new(self, order: Order) -> int:
        """One more order."""
        self._orders[order.number] = order
        self._parts.log.event("order.new", count=order.number, session=order.to)  # never its words
        return order.number

    def _waits(self, order: Order, why: str) -> None:
        """It waits on, and why."""
        self._whys[order.to] = why
        self._orders[order.number] = replace(order, why=why)

    def _over(self, order: Order, state: State, why: str) -> None:
        """Nothing more comes of it: the lead is told."""
        self._orders[order.number] = moved(order, state, why)
        self._news.add(order.number)
        self._line.anew(order.number)
        self._parts.log.event("order.over", count=order.number, state=state.value)

    def _due(self, key: str) -> bool:
        """Whether another look at `key` makes sense: its instant has come, or its row is another."""
        at, seen = self._again.get(key, (0.0, ()))
        return self._parts.clock.monotonic() >= at or seen != (self._seen(key), self._pressed(key))

    def _later(self, key: str, seconds: float) -> None:
        """No other look at `key` for so long, unless its row changes or the person presses a key there."""
        self._again[key] = (self._parts.clock.monotonic() + seconds, (self._seen(key), self._pressed(key)))

    def _pressed(self, key: str) -> float | None:
        """When the person last pressed a key there."""
        return None if self._parts.hands is None else self._parts.hands.last(key)

    def _seen(self, key: str) -> tuple:
        """What a look at `key` depends on."""
        row = self._row(key)
        return () if row is None else (row.state, row.status, row.pid, row.waiting_for)

    def _after(self) -> None:
        """A look has ended: the state is told, and the next one set where an instant is waited for."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        now = self._parts.clock.monotonic()
        instants = [at for at, _ in self._again.values() if at > now]
        instants += [self._sent[one.number].at + TAKEN_S for one in self._orders.values() if one.state is State.TYPED]
        instants += [self._sent[one.number].rests + SETTLES_S for one in self._orders.values()
                     if one.state in OUT and self._sent[one.number].rests is not None]
        instants += [self._line.out.at + TAKEN_S] if self._line.out is not None else []
        ahead = [at for at in instants if at > now]
        if ahead and self.busy and not self.over:
            self._timer = self._parts.clock.call_later(min(ahead) - now, self.soon)
        self._parts.changed()
