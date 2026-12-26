"""A session goes on with another account of its CLI, with its whole conversation: a person's own act, from the account's
name at the top right, and never the app's by itself.

The steps, one move at a time: the other account can be used and the conversation is found on the disk → its own CLI stops
the session → the other account's CLI starts one that goes on with the whole of it (`Capabilities.carry`: how is each
CLI's own) → that one is seen in its list and can be opened again → in one step with nothing awaited it takes the place,
the name, the pin and the group of the first one, and the selection when that was selected, and the first one is hidden
as a person's «Hide» does: it comes back from History, whole. While it lasts the first row says that it moves and refuses
every act, and the one that comes is not shown (`usecases/moves`): there is one row of the conversation at any moment,
and one session of it alive.

**A step that fails takes everything back** (`usecases/carry_back`): what was started there is stopped, the first session
is started again when it ran, and one plain line says why. The move under way is written down before anything is done
(`adapters/carry_file`), so that an app that ends in the middle of it finishes it at the next start, or takes it back.

**A session that came and had no prompt since** has no conversation of its own on the disk: once its process has ended,
its CLI opens it empty. So it is opened, restarted and woken as it was begun: by the line of a move, from the file it
came with, which its entry in the record names (`Entry.origin`). The new copy takes its place, as in any move.

A folder that the other account has not trusted yet is asked about by its CLI itself, in the pane; the move goes on by
itself once a person has answered. No login is read or written, and no file of a CLI is opened, copied or written here.
"""
from __future__ import annotations

import asyncio                                                               # a move goes on when its page is gone
from contextlib import asynccontextmanager                                   # nothing moves while one is deleted
from dataclasses import replace                                              # one more word of a move
from typing import AsyncIterator, Callable                                                  # what gives a wait up

from ade.model import record as rules                                        # what a hide does to an entry
from ade.model.acted import said                                             # what a line printed
from ade.model.carry import Look, Under, at_work, conversation, left_for, look_of, moved_in
from ade.model.command_line import CliError                                  # a line that cannot run
from ade.model.groups import followed                                        # one session in another's place
from ade.model.record import Origin                                          # what a session came with
from ade.model.session import Row, to_stop                                   # a session
from ade.model.session_name import shown_name                                # as the list calls it
from ade.model.source import DELETE, conversation_of, full_key, own_row, source_of
from ade.model.view import follow_kept, follow_row                           # the same conversation, another row
from ade.model.went import as_left                                           # one that came, and had no turn since
from ade.usecases.carry_anew import Anew                                     # one that had no prompt since it came
from ade.usecases.carry_back import NotCome, TakingBack                      # a move that does not end
from ade.usecases.carry_card import GoingCard                            # what is said meanwhile
from ade.usecases.carry_checks import AT_WORK, AtWork, Checks                # what is asked before
from ade.usecases.carry_follow import Following                              # where it runs, whatever starts it
from ade.usecases.carry_same import Same                                     # one that goes on as itself
from ade.usecases.carry_start import Starting                                # the session that goes on there
from ade.usecases.carry_steps import AGAIN, READS, Around, NotMoved, Steps, words_of

ONE_AT_A_TIME = "another session is changing its account just now: try again when it is there"
LEADS_NO_MORE = "It goes on under another id there, so it leads the others no more: give it the control again."
DELETED = "it is being deleted just now"
NOT_ENDED = "it did not end here"


class Carrying:
    """One move at a time, to its end whatever its page does."""

    def __init__(self, around: Around):
        """Nothing under way; `load` reads what the last run left."""
        self._a, self._s = around, Steps(around)                             # the parts; the move under way
        self._running = False                                                # one is being asked for, or done
        self._asked: tuple[str, asyncio.Task] | None = None                  # the row it was asked for, from the press on
        self._goes: set[str] = set()                                         # the rows that are being deleted
        self._tasks: set[asyncio.Task] = set()                               # kept until they end
        self._same = Same(self._s)                                           # what differs where it goes on as itself
        self.going = GoingCard(around.sources, self._s.shows, around.clock)  # what the terminal's place says meanwhile
        self._c = Checks(self._s, self._same)                                # what is asked before anything is done
        self._n = Anew(self._s, self._c, self._keep, self._alone, self._does)  # one that is begun again from its file
        self._b = TakingBack(self._s, self._ended, self._settled, self._n.renew, self._alone, self._same)
        self._t = Starting(self._s, self._b, self._same)                     # the one that goes on
        self._f = Following(self._s, self._same, lambda under, new, look: self._switch(under, new, look, None),
                            self._alone, self._keep, lambda row, to: self.carry(row, to, False))
        self.renews, self.renew, self.again = self._n.renews, self._n.renew, self._n.again  # as whoever opens one asks

    def uses(self, source: str) -> bool:
        """Whether a move under way leaves the account `source`, or goes to it: it stays in the app until then."""
        under = self._s.kept.under
        return under is not None and source in (source_of(under.key), under.to)

    def leaves(self, row: Row) -> bool:
        """Whether `row`'s session is on its way now, however old `row` is: what every pane asks before it attaches."""
        record = self._a.sessions.record_of(row.key)                         # its account's
        return row.moving or (record is not None and row.session_id in record.moves.leaving)

    async def load(self) -> None:
        """What the last run kept, before the first list is drawn: a move it did not end is under way still."""
        self._s.kept = kept = await self._a.store.read()
        for late in kept.late:
            self._s.looks_for(late)
        under = kept.under
        if under is not None and None in (self._s.record(under.key), self._s.record(full_key(under.to, ""))):
            self._s.kept = replace(kept, under=None)                         # an account that was forgotten since
        elif under is not None:
            self._running = True                                             # nobody begins another before that
            self._s.mark(under, drawn=False)                                 # one row of it from the first list on

    def begin(self) -> None:
        """End that move, or take it back, in the background; look on for those that nobody knew of, and from now on at
        where each one runs."""
        self._a.sessions.on_read(self._f.read)                               # after every read of a list
        self._a.sessions.on_moved(self._f.moved)                             # at each leaving
        for late in self._s.kept.late:
            self._keep(self._b.watched(late))                                # `load` has hidden what comes
        if self._s.kept.under is not None:
            self._keep(self._recovered(self._s.kept.under))

    async def carry(self, row: Row, to: str, stop: bool) -> Row:
        """`row` goes on with the account `to` (a source's key); the row that stands in its place then. `stop`: a person
        has said that what is under way in it may be cut short. `NotMoved` in words otherwise; the session is then here
        as it was. It goes on to its end when who asked is gone."""
        while self._running and self._f.looking:                             # no move: a look at who runs, soon over
            await self._s.sleep(0.1)
        if row.key in self._goes:                                            # the two presses met
            raise NotMoved(DELETED, "")
        if self._running:                                                    # two windows, two presses
            raise NotMoved(ONE_AT_A_TIME)
        self._running = True                                                 # from here on, with nothing awaited before
        self._asked = row.key, self._keep(self._moved(row, to, stop))
        return await asyncio.shield(self._asked[1])

    @asynccontextmanager
    async def deleting(self, key: str) -> AsyncIterator[str]:
        """For who deletes the row `key`: once a move of it that was asked for a moment ago is over, the row that has its
        place then; and it begins no move until the end. A delete in the midst of one would take the row away that the
        session has just left."""
        while self._asked is not None and self._asked[0] == key and not self._asked[1].done():
            asked = self._asked[1]
            await asyncio.wait({asked})                                      # its end, whichever it is
            key = key if asked.cancelled() or asked.exception() is not None else asked.result().key
        self._goes.add(key)
        try:
            yield key
        finally:
            self._goes.discard(key)

    # ---- a move -----------------------------------------------------------------------------------------------------

    def _keep(self, work) -> asyncio.Task:
        """A task of the move's own."""
        task = asyncio.get_running_loop().create_task(work)                  # not its caller's to end
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def _alone(self) -> Callable[[], None]:
        """Once no move is under way, none begins until the answer is called."""
        while self._running:
            await self._s.sleep()
        self._running = True

        def free() -> None:
            """The next one may begin."""
            self._running = False
        return free

    async def _recovered(self, under: Under) -> None:
        """The move of the last run, to its end."""
        try:
            await self._b.recovered(under)
            self._looks_on()
        finally:
            self._running = False

    async def _moved(self, row: Row, to: str, stop: bool) -> Row:
        """The move that a person asked for."""
        try:
            self.going.begins(row.key, to)                                   # from the press on
            return await self._does(await self._c.checked(row, to, stop), stop)  # nothing is done before that
        finally:
            await self._said(row.key)
            self._running = False

    async def _said(self, key: str) -> None:
        """Nothing is said of a move any more; one that was taken back may have no terminal again: its place says so."""
        if self.going.over():
            await self._s.pane(key, explicit=False)

    async def _does(self, under: Under, stop: bool) -> Row:
        """The steps, and whatever ends them. Nobody else moves anything meanwhile."""
        await self._s.write(under)                                           # or a disk that refuses, in words
        try:
            self._s.mark(under)                                              # it moves, as every page sees
            if self._a.apart is not None:
                self._a.apart.goes(under.key)                                # a window of its own stays where it is
            await self._s.pane(under.key, explicit=False)                    # its terminal is let go
            await self._looked_at(under, stop)
            await self._ended(under)
            return await self._settled(*await self._t.started(under))
        except Exception as error:                                           # whatever it was, it is taken back
            now = self._s.kept.under or under
            self.going.back(under.key)
            words = await self._b.back(now, words_of(error), error.look if isinstance(error, NotCome) else
                                       await self._b.looked(now), getattr(error, "then", AGAIN))
            if self._a.apart is not None:
                await self._a.apart.went(under.key, None)                    # a window of its own has it as it was
            self._looks_on()
            raise error if isinstance(error, AtWork) else NotMoved(words) from error

    def _looks_on(self) -> None:
        """One that nobody knows of was left just now: it is looked for."""
        if self._s.kept.late:
            self._keep(self._b.watched(self._s.kept.late[-1]))

    # ---- the steps ------------------------------------------------------------------------------------------------

    async def _looked_at(self, under: Under, stop: bool) -> None:
        """One look more, right before the stop: a turn may have begun by itself since the first."""
        await self._a.sessions.poll_once(under.key)
        while (row := self._s.listed(under.key)) is not None and self._a.lifecycle.stops.waking(row):
            await self._s.again(under.key)                                   # a click wakes it: its process comes yet
        entry = self._a.sessions.record_of(under.key).entry(conversation(under))
        if row is not None and at_work(as_left(row, entry)) and not stop:    # one that only came is at rest
            raise AtWork(AT_WORK.format(name=shown_name(row)))

    async def _ended(self, under: Under) -> None:
        """The first session, stopped by its own CLI and seen to have ended: never two alive. The stop is asked for
        whatever the list says: a pane, or a start a moment ago, may be waking it."""
        if under.same:                                                       # two processes would write in one text
            return await self._same.ended(under)
        row = self._s.listed(under.key)
        if row is None:                                                      # its CLI knows of none
            return
        result = await self._a.lifecycle.stop(row)
        clear = 0
        for _ in range(READS):
            row = self._s.listed(under.key)
            if self._a.sessions.problem(under.key) is None:                  # seen, not guessed
                clear = clear + 1 if row is None or not to_stop(row) else 0
            if clear >= 2:                                                   # twice: one may have been starting
                return
            if result.code != 0 and row is not None and to_stop(row):        # refused: it runs on
                raise NotMoved(said(result))
            await self._s.again(under.key)
        raise NotMoved(NOT_ENDED)

    async def _settled(self, under: Under, new: Row) -> Row:
        """The one that came takes the place of the first, on the disk too."""
        a, record = self._a, self._a.sessions.record_of(under.key)
        look = under.look or look_of(record.entry(conversation(under)), self._s.row(under.key) or new)
        under = replace(under, new=new.key, look=look)
        await self._s.write(under)                                           # from here on a start ends it
        whole = under.same or await self._c.written(new)                     # it needs nothing of the first one
        origin = None if whole else Origin(under.first or under.conversation, under.file)
        selected, old = a.hub.view.selected == under.key, self._s.listed(under.key)  # still
        self.going.came(new.key)                                             # its terminal opens under the same card
        if a.apart is not None:                                              # its window waits for that row
            a.apart.goes(under.key, new.key)
        self._switch(under, new, look, origin)
        if selected:
            a.sessions.follow_soon()                                         # its panels
        await a.sessions.record_of(new.key).save()                           # the new one first: never none
        await record.save()
        await a.sessions.groups.save()
        await self._s.forget()
        if under.to == source_of(under.key) and old is not None and not a.sources.of(new.key).source.can.elsewhere:
            await self._dropped(old)                                         # the empty one, which the app alone lists
        await a.sessions.poll_of((under.key, new.key))
        drawn = self._s.row(new.key)                                         # from the record: its CLI lists it later
        shown = new if drawn is None or drawn.recorded else drawn
        if a.apart is not None:                                              # the window it stands in, if any
            await a.apart.went(under.key, shown)
        if selected and a.hub.view.selected == new.key:                      # nobody went on to another one
            await a.terminal.attach(shown, explicit=True)
        a.log.event("carry", session=new.key, outcome="moved")
        if under.note:                                                       # taken up as that account kept it, or a copy
            a.terminal.keep_note(new.key, under.note)
        if under.same:
            self._after(under, new)
        return self._s.row(new.key) or new

    def _after(self, under: Under, new: Row) -> None:
        """What is left to do of one that goes on as itself: what is different is said, its helpers' files follow, and
        it is looked at again."""
        self._a.terminal.drop_note(under.key)
        self._keep(self._same.helped(under))
        self._f.came(under, new)

    def _switch(self, under: Under, new: Row, look: Look, origin: Origin | None) -> None:
        """One row for the other, with nothing awaited: no list is ever drawn with both, or with neither."""
        a, left, name = self._a, conversation(under), conversation_of(new)
        here, there = a.sessions.record_of(under.key), a.sessions.record_of(new.key)
        now, listed = a.clock.now(), self._s.listed(under.key) is not None
        tree = here.wants_tree(left)                                         # it works in a worktree of its own
        there.moves.starts[own_row(new).session_id] = look.first             # where it stands from now on
        there.change(lambda record: moved_in(record, new, look, now, tree, origin, under.same))
        here.change(lambda record: rules.forgotten(record, left) if here is there else  # begun anew: that one is empty
                    left_for(record, left, under.to, now, listed) if under.same else
                    rules.hidden_by_person(record, left, now, listed))
        a.sessions.groups.change(followed(a.sessions.groups.all(), {under.conversation: name}))
        for shells in a.shells:                                              # what runs in them runs on
            shells.follow(under.conversation, name)
        self._s.unmark(under)
        if a.hub.view.selected == under.key:                                 # its tab, its file: as they are
            a.hub.apply(lambda view: replace(follow_row(view, new.key), subagent=None))
        else:                                                                # as they were left, for the next look at it
            a.hub.apply(lambda view: follow_kept(view, under.key, new.key))
        if not a.leads(under.key, new.key, own_row(new).session_id):         # it led, and a copy does not
            a.terminal.keep_note(new.key, LEADS_NO_MORE)
        a.sessions.adopted(new)                                              # its state now is no news
        a.sessions.order_again()                                             # drawn

    async def _dropped(self, old: Row) -> None:
        """The empty one goes; one that its CLI keeps is only listed longer."""
        try:
            await self._a.sources.act(DELETE, old)
        except (CliError, LookupError, OSError, ValueError) as error:
            self._a.log.event("carry", session=old.key, outcome="listed still", error=words_of(error))
