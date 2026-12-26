"""One session leads the others: which one, since when, and what the page is told of it (`state.lead`).

A person gives it the control, in the window alone (`lead_on`), while their setting `control` allows it; where it says
`any`, a session takes it with its first command that needs it (`wanted`; the conditions are `usecases/lead_takes`'s). From
then on a caller with exactly that session's id has it (`is_lead`, asked by the command table; the rule is
`model/control`'s). Nothing is typed to begin it: the answer to its first command begins with the page of what it can do
(`first_page`). Its orders are `usecases/order_desk`'s, one desk for each leading.

It ends when the person says so, when its session gives it back, with the setting, with its session (deleted, hidden, stopped, or cleared: another
conversation), and with the app; one that took it by itself also once another one asks while nothing of it is open. The
one that had it reads why (`usecases/lead_over`). The sessions at work go on. A small file remembers that one was on, so that the
next start says once that it stopped; nothing is taken up again.
"""
from __future__ import annotations

import asyncio                                                               # what goes on behind an answer
from dataclasses import dataclass                                            # a leading
from typing import Callable, Mapping, Protocol                               # a caller's ids

from ade.adapters.lead_file import LeadFile                                  # that one was on
from ade.model.control import ALLOW, by_itself, ended, is_session, may_lead  # who has the control, and until when
from ade.model.lead_end import Left, Why                                     # why it is over; what is left
from ade.model.lead_need import ACCOUNT                                      # one of the questions
from ade.model.lead_page import LEADS, Listed, first_words, lead_page, not_yet  # what the lead reads; what its person says
from ade.model.lead_state import lead_state                                  # what the page reads
from ade.model.may import IN_FRONT, LOOKS, RIGHT, needs, only_asks, takes    # what a command shows, or ends
from ade.model.own_program import Program, command                           # how `haides` is run
from ade.model.row import Row                                                # a session
from ade.model.session import state_words                                    # the list's words
from ade.model.session_name import shown_name                                # a session's name
from ade.model.source import HELD                                            # whose id is the CLI's
from ade.model.state import LeadState                                        # what is pushed
from ade.usecases.content_border import ContentBorder                        # another account's words
from ade.usecases.lead_gate import named_one, not_now, under_hands           # what commands wait for
from ade.usecases.lead_over import Ending, Former                            # what those that led read
from ade.usecases.lead_takes import CANNOT, cannot, NOT_ASKED, persons_turn, taken, who_asks  # taking it by itself
from ade.usecases.lead_waits import word                                     # why an order waits, for the page
from ade.usecases.order_desk import OrderDesk                                # its orders
from ade.usecases.order_parts import Parts                                   # what every desk works with
from ade.usecases.view import ViewHub                                        # the pushed state

NO_LEAD = "no session leads the others now"
STANDS = "it leads already"


class Calls(Protocol):
    """Who calls, as the command table has it."""
    ids: Mapping[str, str]                                                   # what its CLI, and any around it, says it is


@dataclass
class _Leading:
    """One leading."""
    desk: OrderDesk
    since: float                                                             # the wall clock, as shown
    own: str                                                                 # its conversation, by its CLI's id
    variable: str                                                            # where its CLI tells that id
    told: bool = False                                                       # it has read what it can do
    itself: bool = False                                                     # it took it, no person picked it


class Lead:
    """One per backend; `Leading` of the command table."""

    def __init__(self, parts: Parts, hub: ViewHub, file: LeadFile | None, setting: Callable[[], str]):
        """Nobody leads. `setting`: the person's `control`, asked at the press and at every call. `parts.changed` is set here: the state is pushed after every look."""
        self._parts, self._hub, self._file, self._setting = parts, hub, file, setting
        self._now: _Leading | None = None
        self._before: LeadState | None = None                                # one that the last end of the app stopped
        self._former = Former()                                              # those that lead no more
        self._read_by: dict[str, None] = {}                                  # conversations that read the page, and did not lead
        self._tasks: set[asyncio.Task] = set()
        self._pressing = asyncio.Lock()                                      # held from a press until it is settled
        self.stopped = parts.stopped                                         # what a person stopped: the table marks it
        self.border = ContentBorder(parts.sessions, parts.sources, hub,      # who is shown what stands in a session
                                    lambda: self._now is not None and self._now.desk.asks.allowed(ACCOUNT))
        parts.changed = self._push
        parts.sessions.on_read(self._read)                                   # a held session's change is a read as well

    # ---- the person's ------------------------------------------------------------------------------------------------
    async def lead_on(self, row: Row) -> Ending | None:
        """`row` leads from now on, and whoever did does no more: the end of that one. `ValueError` with why not: nothing
        has changed then. Nothing is typed into any session."""
        async with self._pressing:                                           # one press at a time
            if self._now is not None and self._now.itself and self._now.desk.lead == row.key and self._holds():
                self._now.itself = False                                     # it had just taken it: now it is picked
                return None
            own = self._may(row)
            self.stopped.wakes(row.key)                                      # the person's own word
            return await self._begins(row, own, Why.ANOTHER)

    async def _begins(self, row: Row, own: str, why: Why, itself: bool = False) -> Ending | None:
        """`row`, whose conversation is `own`, leads: at once, before anything is waited for. `why`: what the one before it
        reads; its end, if one led."""
        before = self._end(why)                                              # one leads at a time
        self.stopped.back(row.key)
        self._before = None
        now = self._now = _Leading(OrderDesk(row.key, self._parts), self._parts.clock.now(), own,
                                   self._variable(row.key), own in self._read_by, itself)
        self._former.leads(own, row.key)
        self._parts.log.event("lead.takes" if itself else "lead.on", session=row.key)  # never its id
        self._push()
        if self._file is not None:
            await self._file.write(row.key, now.since)
        return before

    def _may(self, row: Row) -> str:
        """The id by which the calls of `row` are known; `ValueError` when it cannot be given the control now."""
        if not may_lead(self._setting()):
            raise ValueError(ALLOW)
        source = self._parts.sources.of(row.key).source
        if not source.can.leads or not source.variable:
            raise ValueError(CANNOT.format(label=source.label))
        if self._now is not None and self._now.desk.lead == row.key:
            raise ValueError(STANDS)
        own = self._called(row)
        if (why := cannot(row, self._parts, own)) is not None:
            raise ValueError(f"{shown_name(row)}: {why}")
        return own

    async def forbid(self, setting: str = "off") -> Ending | None:
        """The person's setting is on its way to `setting`: with none that may lead nobody does any more, and nothing is
        said of one that did; with one that they pick, one that took it by itself does no more."""
        if not may_lead(setting):
            return await self._over(Why.SETTING) if self._now is not None or self._before is not None else None
        if self._now is not None and self._now.itself and not by_itself(setting):
            return await self._over(Why.SETTING)
        return None

    async def lead_off(self) -> Ending | None:
        """The person's word: nobody leads any more; a line that says that one stopped goes too."""
        return await self._over(Why.PERSON)

    async def _over(self, why: Why) -> Ending | None:
        """Nobody leads any more, and `why`."""
        if self._now is None and self._before is None:
            raise ValueError(NO_LEAD)
        self._before = None
        ending = self._end(why)                                              # at once, whatever the disk does
        self._push()
        async with self._pressing:                                           # after a press that still writes the file
            if self._file is not None and self._now is None:
                await self._file.forget()
        return ending

    @property
    def led(self) -> bool:
        """Whether a session leads now."""
        return self._now is not None

    def names(self, left: Left) -> tuple[str, ...]:
        """What the sessions that go on are called."""
        return tuple(shown_name(row) if (row := self._row(key)) is not None else key for key in left.finish)

    def yes(self, key: str, kind: str) -> None:
        """The person allows what is asked of `key`, by its kind."""
        self._there().desk.yes(key, kind)

    def no(self, key: str, kind: str) -> None:
        """The person does not."""
        self._there().desk.no(key, kind)

    # ---- the table's ---------------------------------------------------------------------------------------------------
    def is_lead(self, caller: Calls) -> bool:
        """Whether the caller is the session that has the control, while the person allows it to have it."""
        now = self._now
        return now is not None and self._holds() and is_session(caller.ids, now.variable, now.own)

    def tells(self, name: str, args: Mapping[str, object]) -> bool:
        """Whether this command of a session's only asks how leading is done, where any session may lead."""
        return by_itself(self._setting()) and only_asks(name, args)

    async def wanted(self, name: str, args: Mapping[str, object], caller: Calls) -> str | None:
        """A session that does not lead calls `name`. Where any session may lead, a command that needs it takes it: the
        caller leads from here on. Else why not, in words for that session; None: what is true of every session, or
        nothing of it needs the lead."""
        if name not in RIGHT or self.tells(name, args):
            return None
        why = await self._takes(caller) if by_itself(self._setting()) and needs(name, args) else None
        if self.is_lead(caller) or name in LOOKS:                            # it leads now; or it is a look all the same
            return None
        why = self._former.words(caller.ids, caller.key) or why              # one that led reads what became of that
        return why and f"{name}: {why}"

    async def _takes(self, caller: Calls) -> str | None:
        """The caller leads, or why not. Asked and given in one step: of two at one moment one has it."""
        async with self._pressing:
            row = who_asks(caller, self._parts, self._called)
            if self.is_lead(caller) or not isinstance(row, Row):             # its other command was quicker; or nobody
                return row if isinstance(row, str) else None
            if not await persons_turn(row, self._parts):
                return NOT_ASKED
            row, own = self._row(row.key), self._called(row)                 # as it is after that wait
            if row is None or not by_itself(self._setting()):                # gone, or the person has just said no
                return None
            why = cannot(row, self._parts, own) or self._taken()
            if why is None:                                                  # nothing is waited for between the two
                await self._begins(row, own, Why.PASSED, itself=True)
            return why

    def _taken(self) -> str | None:
        """Why the one that leads keeps it; None: nobody does, or it can pass on."""
        now = self._now
        return None if now is None else taken(self._row(now.desk.lead), now.desk, now.itself)

    def first_page(self, caller: Calls) -> str | None:
        """What comes before the answer to the first command of the session in control, whichever that is; None for
        every later one, and for anybody else."""
        new = self._now is not None and not self._now.told                    # nearly never
        return self.page() if new and self.is_lead(caller) else None

    def is_itself(self, named: str) -> bool:
        """Whether a command names the lead so."""
        row = None if self._now is None else named_one(self._parts.sessions, named)
        return row is not None and row.key == self._now.desk.lead

    def row_of(self, name: str, args: Mapping[str, object]) -> Row | None:
        """The session that a command is about: the one it names, or the one in front for those that show what is there."""
        named = str(args.get("session") or args.get("session_id") or "")
        if not named and name in IN_FRONT:
            named = self._hub.view.selected or ""
        return named_one(self._parts.sessions, named)

    def busy_hands(self, name: str, args: Mapping[str, object], quiet: bool) -> str | None:
        """Why a command from outside does not take a session away now, or None: the person works in it. `quiet`: they
        pressed a key in the window a moment ago."""
        row = self.row_of(name, args) if takes(name) else None
        return None if row is None else under_hands(name, row, self._parts, quiet and row.key == self._hub.view.selected)

    def not_now(self, name: str, args: Mapping[str, object]) -> str | None:
        """Why the lead's command `name` is not done now, or None: the person typed there a moment ago, or is asked
        first (`usecases/lead_gate`)."""
        why = not_now(name, args, self.row_of(name, args), self._there().desk, self._parts)
        if why is not None:                                                  # a question may be new
            self._push()
        return why

    # ---- the lead's ----------------------------------------------------------------------------------------------------
    async def gives_back(self) -> Ending | None:
        """The session that leads does no more, by its own word. The setting stays as it is."""
        return await self._over(Why.ITSELF)

    @property
    def desk(self) -> OrderDesk:
        """The orders; `ValueError` when nobody leads."""
        return self._there().desk

    def program(self) -> Program:
        """How `haides` is run."""
        return self._parts.program()

    def words(self, row: Row) -> str:
        """The first words for the session in front, which leads. `ValueError` for another."""
        if self._there().desk.lead != row.key:
            raise ValueError(f"{shown_name(row)} does not lead the others")
        typed = self._parts.hands is not None and self._parts.hands.waiting(row.key)
        return first_words(command(self._parts.program_of(row)), typed)

    def page(self) -> str:
        """What `haides lead` prints for the one that leads. It has been read from here on."""
        self._there().told = True
        return self._page_for(self.desk.lead, LEADS)

    def page_of(self, caller: Calls) -> str:
        """The same for whoever asks, where any session may lead: its first line says how it stands. That conversation has
        read it then, and does not get it again with its first order."""
        if self.is_lead(caller):
            return self.page()
        row = who_asks(caller, self._parts, self._called)
        own = self._called(row) if isinstance(row, Row) else None
        if own:
            self._read_by[own] = None
        leader = self._row(self._now.desk.lead) if self._now is not None and self._taken() else None
        return self._page_for(row.key if own else "", not_yet(None if leader is None else shown_name(leader)))

    def _page_for(self, reader: str, first: str) -> str:
        """The page, with every session but the `reader`."""
        others = [Listed(row.key, shown_name(row), state_words(row).text or "at rest", row.cwd, source.label,
                         source.can.told) for row in self._parts.sessions.shown_rows() if row.key != reader
                  for source in (self._parts.sources.of(row.key).source,)]
        return lead_page(others, self.program(), first)

    # ---- the app's ---------------------------------------------------------------------------------------------------
    async def load(self) -> None:
        """At the start: say once that the last run ended a leading."""
        kept = None if self._file is None else await self._file.take()
        if self._file is not None:
            self.stopped.use_kept(await self._file.stopped(), lambda keys: self._keep(self._file.keep_stopped(keys)))
        if kept is not None:
            self._former.closed = kept[0]                                    # it reads why, though nobody leads
            self._before = LeadState(session=kept[0], since=kept[1], orders=0, given=[], needs=None, stopped=True,
                                     held="", unheard="")
        self._push()

    def left(self, key: str) -> None:
        """The person has hidden or deleted `key` here: its orders end at once, and so does its leading, whatever the
        list says."""
        self.stopped.leaves(key)
        if self._now is not None:
            self._keep(self._read(None))

    def follows(self, key: str, to: str, own: str | None) -> bool:
        """The person has moved the session `key` to another account, where its row is `to` and `own` its
        conversation, as its CLI has it. The same conversation leads on, with its orders; False: it led, and what came
        is another one, so the control is over."""
        now = self._now
        self.stopped.moved(key, to)
        self._parts.typist.broken.moved(to)
        if now is None:                                                      # nearly always
            return True
        if now.desk.lead != key:                                             # one that may have orders of the lead's
            now.desk.told_moved(key, to)
            return True
        goes_on = own == now.own
        if goes_on:
            now.desk.moved_to(to)
        else:
            self._end(Why.OVER)
            if own:
                self._former.over(own, self._variable(to), Why.OTHER_TALK, self._parts.clock.now())
        self._parts.log.event("lead.moved" if goes_on else "lead.ended", session=to if goes_on else key)
        self._push()
        if self._file is not None:
            self._keep(self._file.write(to, now.since) if goes_on else self._file.forget())
        return goes_on

    def out(self) -> tuple[Row, int] | None:
        """The lead and how many of its orders are out, for the question before the app closes; None: nothing is."""
        row = None if self._now is None else self._row(self._now.desk.lead)
        return (row, self._now.desk.out()) if row is not None and self._now.desk.out() else None

    async def close(self) -> None:
        """The app ends: nothing is typed any more. The file stays, for the next start."""
        self._end(Why.CLOSED)
        await asyncio.gather(*self._tasks, return_exceptions=True)

    # ---- inside -------------------------------------------------------------------------------------------------------
    async def _read(self, _selected: object) -> None:
        """The rows were read: the leading ends with its session, or its orders are looked after."""
        self.stopped.seen(self._parts.sessions.rows())
        self._parts.typist.broken.seen(self._parts.sessions.rows())
        if self._now is None:                                                # nearly always
            return
        now, row = self._now, self._row(self._now.desk.lead)
        key, called = now.desk.lead, None if row is None else self._called(row)
        if not self._holds() or ended(row, self._parts.unread(key), row is not None and self.stopped.holds(row),
                                        called, now.own):
            self._parts.log.event("lead.ended", session=key)
            self._end(self._why(key, row))
            if called is not None and called != now.own:                     # `/clear`: another conversation in its place
                self._former.over(called, now.variable, Why.OTHER_TALK, self._parts.clock.now())
            self._push()
            if self._file is not None:
                await self._file.forget()
        elif now.desk.busy:
            now.desk.soon()

    def _called(self, row: Row) -> str | None:
        """What its CLI calls the conversation of a row, as far as it is known."""
        held = self._parts.sources.of(row.key).source.can.open == HELD
        said = row.raw.get("id") if held else row.session_id
        return said if isinstance(said, str) and said else None

    def _holds(self) -> bool:
        """Whether the person's setting lets the one that leads go on: one that took it by itself under `any` alone."""
        setting = self._setting()
        return may_lead(setting) and (by_itself(setting) or self._now is None or not self._now.itself)

    def _why(self, key: str, row: Row | None) -> Why:
        """Why a leading that ended with its session, or with the setting, is over."""
        if not self._holds():
            return Why.SETTING
        by_hand = self.stopped.is_gone(key) if row is None else self.stopped.holds(row)  # hidden, deleted, stopped
        return Why.PERSON if by_hand else Why.OVER

    def _variable(self, key: str) -> str:
        """Where the CLI of a session tells its id to what it runs."""
        return self._parts.sources.of(key).source.variable

    def _end(self, why: Why) -> Ending | None:
        """Whoever leads does no more, from this moment on, and reads `why`."""
        now = self._now
        if now is None:
            return None
        self._former.over(now.own, now.variable, why, self._parts.clock.now())
        self._now = None
        now.desk.over = True                                                 # nothing is typed from here on
        return Ending(now.desk, self._keep(now.desk.end()))

    def _keep(self, work) -> asyncio.Task:
        """Do `work` behind the answer."""
        task = asyncio.get_running_loop().create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    def _row(self, key: str) -> Row | None:
        """The session as last read."""
        return next((one for one in self._parts.sessions.shown_rows() if one.key == key), None)

    def _there(self) -> _Leading:
        """The leading there is."""
        if self._now is None:
            raise ValueError(NO_LEAD)
        return self._now

    def _push(self) -> None:
        """Tell the page."""
        now = self._now
        if now is None:
            return self._hub.put("lead", self._before)
        desk, rows = now.desk, {row.key: row for row in self._parts.sessions.shown_rows()}
        self._hub.put("lead", lead_state(desk.lead, now.since, desk.orders(), desk.asks.need, rows,
                                         desk.held, word, desk.unheard()))
