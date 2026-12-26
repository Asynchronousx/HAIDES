"""Where a conversation that went on between accounts really runs (`usecases/carry_same`). Any program can take one up
in the account that it left: a terminal, Claude Code's own list. Its one row then follows it there. When it runs in
both, each of the two lacks what the other is told: the row says so until one of them has ended. After every read, and
always from a second read of both lists: the first may be a moment old.

And whether the two accounts still have one text: looked at again once the terminal of the one that came has drawn, a
few seconds later, and each time the person leaves it. When they have not, its CLI wrote a file of its own there: it
goes back to the account that has the whole conversation, if nothing is under way in it, and a line says what happened
either way.

Where the two hold copies (two disks), the account that was left has an older one, and a program may take that up. The row
never goes over to a text that lacks a line it has shown: then there are two conversations, and two rows. The older one says
so in its name and beside its terminal; the other stays what it is.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # one conversation in two accounts
from typing import Awaitable, Callable                                       # the move's own steps

from ade.adapters.source_port import same_of                                 # what an account's text holds
from ade.model.begun import begun_outside                                    # who started it
from ade.model.carry import Look, Under, at_work, look_of                    # one move
from ade.model.same_conversation import BOTH, alive                          # who holds it; the words
from ade.model.record import LABEL_MAX, labelled                             # a row's name
from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # as the list calls it
from ade.model.source import conversation_of, full_key, source_of
from ade.model.went import comes_back                                        # one that is of two accounts again
from ade.usecases import history                                             # where a conversation is now
from ade.usecases.carry_card import named                                    # an account, in a few letters
from ade.usecases.carry_same import Same                                     # whether both have one text
from ade.usecases.carry_steps import Steps, words_of                         # the small reads

# after the arrival: by then its terminal has
LOOKS_AT = (3.0, 5.0)
#                                                                              drawn; an empty file came 4.4 s after one
PARTED = "{label} has another text of «{name}» now, and nothing more was changed: {why}"
EARLIER = "{name} · from an earlier point"
FROM_EARLIER = "«{name}» goes on here from an earlier point: what was said since then with {label} is not in it. That one " \
    "has its own row."
CAME_BACK = "{label} began a text of its own of «{name}»: it goes on here again, whole"


@dataclass(frozen=True)
class Twice:
    """A conversation that has a process in the account it left."""
    talk: str                                                                # as its CLI calls it
    drawn: str                                                               # its row, by its key
    left: str                                                                # the account it left, by a key of it


class Following:
    """That look, after every read of a list."""

    def __init__(self, steps: Steps, same: Same, switch: Callable[[Under, Row, Look], None],
                 alone: Callable[[], Awaitable[Callable[[], None]]], keep: Callable[[Awaitable], object],
                 again: Callable[[Row, str], Awaitable[Row]]):
        """`switch` puts one row in the place of the other, `alone` waits until no move is under way and answers what
        gives that up, `keep` keeps a task, `again` moves a session as a person does."""
        self._s, self._a, self._same = steps, steps.a, same
        self._switch, self._alone, self._keep, self._again = switch, alone, keep, again
        self.looking = False                                                 # one look at a time; a move waits for it
        self._both: dict[tuple[str, str], tuple[str, str]] = {}              # who runs twice, by the account of its row
        #                                                                      and its conversation: that row, the words
        self._came: dict[str, Under] = {}                                    # the rows that came in this run
        self._selected: str | None = None                                    # the one that is left next

    # ---- where it runs ----------------------------------------------------------------------------------------------

    async def read(self, _row: Row | None = None) -> None:
        """After a read of any list. Nothing is read here: whoever told it holds that list's lock."""
        if self._s.refused:                                                  # a full disk may have room again
            self._keep(self._s.written())
        found = self._twice()
        self._cleared(found)
        if not self.looking and not all(map(self._known, found)):
            self.looking = True
            self._keep(self._looked())

    def _known(self, one: Twice) -> bool:
        """Whether it is said already that it runs twice, and it does."""
        return (source_of(one.drawn), one.talk) in self._both \
            and alive(one.talk, self._a.sessions.rows_of(one.drawn)) is not None

    def _twice(self) -> tuple[Twice, ...]:
        """Those that run where they were left, as the last reads have it."""
        found = []
        for source, record in self._a.sessions.records():
            for entry in record.entries():
                if entry.went is None or alive(entry.session_id, self._a.sessions.rows_of(full_key(source, ""))) is None:
                    continue
                name = history.lives(self._a.sessions, full_key(source, entry.session_id))
                drawn = next((row for row in self._a.sessions.shown_rows() if conversation_of(row) == name), None)
                if drawn is not None and source_of(drawn.key) != source and not self._a.sessions.unread(drawn.key):
                    found.append(Twice(entry.session_id, drawn.key, full_key(source, "")))
        return tuple(found)

    async def _looked(self) -> None:
        """Both lists again, with no move under way; then the row stands where it runs."""
        free = await self._alone()
        try:
            for one in self._twice():
                await self._a.sessions.poll_of((one.drawn, one.left))
            for one in self._twice():                                        # as they are now
                if not any(map(self._a.sessions.problem, (one.drawn, one.left))):
                    await self._settled(one)
        except (LookupError, OSError, ValueError) as error:                  # an account left meanwhile, a disk: the
            self._a.log.event("carry", outcome="not looked at", error=words_of(error))  # next read asks again
        finally:
            free()
            self.looking = False

    async def _settled(self, one: Twice) -> None:
        """What becomes of one that runs where it was left."""
        a = self._a
        here = a.sessions.record_of(one.drawn)
        runs = alive(one.talk, a.sessions.rows_of(one.left))
        if not await self._holds(one):                                       # not one conversation any more
            return await self._two_rows(one)
        if alive(one.talk, a.sessions.rows_of(one.drawn)) is not None:       # two programs, one conversation
            label = named(a.sources.of(one.left).source)
            words = BOTH.format(label=label)
            if one.talk not in here.moves.both:                              # said once
                here.moves.both[one.talk] = label
                self._both[source_of(one.drawn), one.talk] = (one.drawn, words)
                a.terminal.keep_note(one.drawn, words, lasts=False)  # found anew at each start
                a.sessions.order_again()
            return
        await self._follows(one, runs)

    async def _holds(self, one: Twice) -> bool:
        """Whether the account that was left has every line that the row has shown. An error, where nobody knows, is the
        caller's: nothing is changed then."""
        file = await same_of(self._a.sources.of(one.drawn)).file(one.talk)
        return file is not None and await same_of(self._a.sources.of(one.left)).holds(file)

    async def _two_rows(self, one: Twice) -> None:
        """What runs where it was left is a conversation of its own from now on, with a row that says so."""
        a, there, drawn = self._a, self._a.sessions.record_of(one.left), self._s.row(one.drawn)
        name = one.talk if drawn is None else shown_name(drawn)
        label = EARLIER.format(name=name[:LABEL_MAX + len("{name}") - len(EARLIER)])
        there.change(lambda record: begun_outside(labelled(comes_back(record, one.talk), one.talk, label), one.talk))
        await there.save()
        a.sessions.order_again()
        words = FROM_EARLIER.format(name=name, label=a.sources.of(one.drawn).source.label)
        for row in a.sessions.rows_of(one.left):                             # also the one of a terminal that has it
            if row.session_id == one.talk:
                a.terminal.keep_note(row.key, words)

    async def _follows(self, one: Twice, runs: Row) -> None:
        """It runs there alone: its row, with its place, its name and all, is that one from now on."""
        a, record = self._a, self._a.sessions.record_of(one.drawn)
        old = self._s.row(one.drawn)
        entry = record.entry(one.talk)
        if old is None or entry is None:                                     # put away meanwhile
            return
        under = Under(one.drawn, conversation_of(old), source_of(one.left), runs.cwd, "", False, runs.started_at, None, (),
                      same=True)
        selected = a.hub.view.selected == one.drawn
        self._switch(under, runs, look_of(entry, old))
        a.sessions.record_of(runs.key).change(lambda now: begun_outside(now, one.talk))  # another program runs it
        for changed in (a.sessions.record_of(runs.key), record, a.sessions.groups):  # the one that is drawn first
            await changed.save()
        a.log.event("carry", session=runs.key, outcome="followed")
        if selected:
            a.sessions.follow_soon()
            await a.terminal.attach(self._s.row(runs.key) or runs, explicit=False)

    def _cleared(self, found: tuple[Twice, ...]) -> None:
        """What was said of two that run is said no more once one of them has ended."""
        runs = {(source_of(one.drawn), one.talk) for one in found}
        for source, talk in [both for both in self._both if both not in runs]:
            self._once(source, talk)
            self._a.sessions.order_again()

    def _once(self, source: str, talk: str) -> None:
        """It runs in one of them alone."""
        key, words = self._both.pop((source, talk), ("", ""))
        record = self._s.record(full_key(source, ""))
        if record is not None:                                               # its account may have left the app
            record.moves.both.pop(talk, None)
        self._a.terminal.drop_note(key, words)

    # ---- whether it is one text still ---------------------------------------------------------------------------------

    def came(self, under: Under, new: Row) -> None:
        """`new` came just now: it is looked at again."""
        self._came.pop(under.key, None)                                      # that one is left
        self._came[new.key] = under
        self._keep(self._looks_again(new.key))

    def moved(self, row: Row | None) -> None:
        """The person looks at another row: the one that is left is looked at once more."""
        left, self._selected = self._selected, None if row is None else row.key
        if left in self._came and left != self._selected:
            self._keep(self._whole(left))

    async def _looks_again(self, key: str) -> None:
        """Once its terminal has drawn, and a few seconds later."""
        for seconds in LOOKS_AT:
            await self._s.sleep(seconds)
            await self._whole(key)

    async def _whole(self, key: str) -> None:
        """Nothing while both accounts have one text; else back it goes, or it is said."""
        under, row = self._came.get(key), self._s.row(key)
        if under is None or row is None or row.moving or await self._same.whole(under):
            return
        if self._came.pop(key, None) is None:                                # somebody else found it
            return
        there, why = self._a.sources.of(key).source.label, "end it there before you go on with it"
        name = shown_name(row)
        if not at_work(row):
            try:
                back = await self._again(row, full_key(source_of(under.key), ""))
                return self._a.terminal.keep_note(back.key, CAME_BACK.format(label=there, name=name))
            except RuntimeError as error:                                    # `NotMoved`: nothing was changed
                why = words_of(error)
        self._a.terminal.keep_note(key, PARTED.format(label=there, name=name, why=why))
