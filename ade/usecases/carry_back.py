"""A move to another account that did not come to its end (`usecases/carry`): taken back, ended after a restart of the
app, or watched for until it is known what became of it.

One conversation is alive once. So once its line was given to the other account's CLI, the first session is started
again only when that one's list was read, more than once and after the line had ended, without the one that was to come.
One that is there after all takes the place. While the list cannot be read nobody knows: the row says that it moves, for
two minutes; then the first session sleeps where it was and is started by nobody but its person, and the one that may
have come is looked for until the list can be read.
"""
from __future__ import annotations

from dataclasses import replace                                              # one move without its CLI's words
from typing import Awaitable, Callable                                       # the steps of a move that goes on

from ade.model import record as rules                                        # an entry's state; a row made the app's own
from ade.model.acted import said                                             # what a line printed
from ade.model.carry import Under, conversation                              # one move
from ade.model.command_line import CliError                                  # a CLI that cannot run
from ade.model.driving import PtyKind                                        # what the pane holds
from ade.model.session import Row, to_stop                                   # a session
from ade.model.session_name import shown_name                                # what it is called
from ade.model.source import DELETE, RESTART, STOP, full_key, own_row        # the acts
from ade.usecases import pane_held                                           # a session whose terminal the app keeps
from ade.usecases.carry_same import Same                                     # one that goes on as itself
from ade.usecases.carry_steps import AGAIN, READS, STARTS_S, NotMoved, Steps, words_of

CLEAR = 2                                                                    # reads without it that say: nothing came
LATE_EVERY_S = 5.0                                                           # between two looks for one that may come
AS_IT_WAS = "Not moved: {why}. It is here as it was{then}."
AT_REST = "Not moved: {why}. It is here, and could not be started again: {also}. A click on it opens it."
UNKNOWN_THERE = "Not moved: the other account does not answer. It sleeps here: a click wakes it, and then you can try again."
TWO_NOW = "{name} also came to {label} meanwhile: each of the two goes on by itself."


class Unknown:
    """The other account's list could not be read: nobody knows whether the session came."""


Look = Row | Unknown | None                                                  # it came; nobody knows; nothing came


class NotCome(NotMoved):
    """A line that was given to the other CLI and brought nothing that can be used; what a look then said."""

    def __init__(self, why: str, look: Look, then: str = AGAIN):
        """In words, with the look."""
        super().__init__(why, then)
        self.look = look


class TakingBack:
    """What becomes of a move that did not end."""

    def __init__(self, steps: Steps, ended: Callable[[Under], Awaitable[None]],
                 settled: Callable[[Under, Row], Awaitable[Row]], renew: Callable[[Row], None],
                 alone: Callable[[], Awaitable[Callable[[], None]]], same: Same):
        """`ended` and `settled` are the move's own steps, `renew` opens a session that came and had no prompt since,
        `alone` waits until no move is under way and answers what gives that up; `same`: one that goes on as itself."""
        self._same = same
        self._s, self._ended, self._settled, self._renew, self._alone = steps, ended, settled, renew, alone

    async def looked(self, under: Under, clear: int = CLEAR) -> Look:
        """Whether the session came, once its line has ended: it is listed, or `clear` reads were made without it, or
        for two minutes there was no such read."""
        if not under.sent:                                                   # the line was never given
            return None
        key = full_key(under.to, "")
        for _ in range(STARTS_S):
            try:
                await self._s.a.sessions.poll_once(key)
                if (new := self._s.new(under)) is not None:
                    return new
                if self._s.a.sessions.problem(key) is None and not self._s.a.sessions.unread(key):
                    clear -= 1                                               # a read, and it is not there
            except LookupError:                                              # that account has left the app
                return None
            if clear <= 0:                                                   # its CLI named one that is nowhere: the facts
                return self._s.new(replace(under, said="")) if under.same else None
            await self._s.sleep()
        return Unknown()

    async def back(self, under: Under, why: str, look: Look, then: str = "") -> str:
        """The first session as it was, started again if it ran, and nothing left of the other; what is said of it, and `then`
        what its person does next."""
        s = self._s
        also = await self._undone(under, look) if isinstance(look, Row) else None
        await self._seen(under.key)                                          # whether it runs has to be seen
        row, asleep = s.listed(under.key), isinstance(look, Unknown)
        started = also is None and not asleep and under.ran                  # never beside one that may live there
        fresh = started and row is not None and row.pid is None and self._unprompted(row)  # its CLI has nothing of it
        if started and row is not None and row.pid is None and not fresh:
            also = await self._restarted(row)
        s.unmark(under)
        await s.forget(under if asleep else None)
        try:
            await s.a.sessions.poll_once(under.key)
        except LookupError:                                                  # its account is gone
            pass
        s.a.sessions.order_again()
        await s.pane(under.key, explicit=started and also is None and not fresh)
        s.a.log.event("carry", session=under.key, outcome="not known" if asleep else "taken back")
        if fresh:                                                            # by the line it came with, from the file
            self._renew(row)
        why = why.rstrip(".")
        return UNKNOWN_THERE if asleep else AS_IT_WAS.format(why=why, then=then and f"; {then}") if also is None else \
            AT_REST.format(why=why, also=also.rstrip("."))

    async def recovered(self, under: Under) -> None:
        """A move that the last run did not end, once the first list was read: the one that came is there and takes its
        place, or the first one is as it was."""
        s, look = self._s, None
        try:
            for _ in range(STARTS_S):                                        # an account's first read may take a while
                if not s.a.sessions.unread(under.key):
                    break
                await s.sleep()
            look = await self.looked(under, READS)                           # its CLI may be starting it still
            if isinstance(look, Row) and look.pid is None and self._same.runs_here(under):  # it was taken back already
                look = None
            entry = s.a.sessions.record_of(under.key).entry(conversation(under))
            if under.new is not None and (entry is None or entry.state == rules.HIDDEN):  # all but the last word
                s.unmark(under)
                await s.forget()
                return s.a.sessions.order_again()
            if under.same and under.sent and look is None:                   # a copy may stand there instead
                await self._same.copy_ended(under)
            if not isinstance(look, Row) or entry is None:                   # it did not come, or nobody knows
                await self.back(under, "", look)
                return
            await self._ended(under)
            if under.same and not await self._same.whole(under):
                raise NotMoved("the two accounts do not hold the same conversation any more")
            await self._settled(under, look)
        except Exception:                                                    # nobody waits for the words
            await self.back(s.kept.under or under, "", look)

    async def watched(self, under: Under) -> None:
        """One that nobody knew of, looked for until the other list was read."""
        clear = CLEAR
        while clear > 0:
            await self._s.sleep(LATE_EVERY_S)
            try:
                if await self._late(under) is not None and await self._taken_over(under):
                    return
                key = full_key(under.to, "")
                clear -= self._s.a.sessions.problem(key) is None and not self._s.a.sessions.unread(key)
            except LookupError:                                              # that account has left the app
                break
        await self._s.found(under)

    # ---- small ones -----------------------------------------------------------------------------------------------

    async def _taken_over(self, under: Under) -> bool:
        """One came: judged once no other move is under way, if it is still nobody's then."""
        free = await self._alone()
        try:
            new = await self._late(under)
            if new is not None:
                await self._judged(under, new)
            return new is not None
        finally:
            free()

    async def _late(self, under: Under) -> Row | None:
        """The one that came late; never one that has a place in the app already."""
        key = full_key(under.to, "")
        await self._s.a.sessions.poll_once(key)
        new, record = self._s.new(under), self._s.record(key)
        return None if new is None or record is None or own_row(new).session_id in record.moves.starts else new

    async def _judged(self, under: Under, new: Row) -> None:
        """What becomes of one that came late: it takes the place of the first, which sleeps; when its person has woken
        that one meanwhile both stay, and it is said; when they have put it away, or moved it on, this one ends."""
        s = self._s
        await s.a.sessions.poll_once(under.key)
        here = s.record(under.key)
        entry = None if here is None else here.entry(conversation(under))
        await s.found(under)
        if entry is None or entry.state == rules.HIDDEN:
            await self._undone(under, new)
        elif self._woken(under.key):
            there = s.record(new.key)
            there.change(lambda record: rules.marked(record, [own_row(new)], s.a.clock.now()))
            await there.save()
            await s.a.sessions.poll_once(new.key)
            s.a.terminal.note(TWO_NOW.format(name=shown_name(s.row(under.key) or new),
                                             label=s.a.sources.of(new.key).source.label))
        else:
            await self._over(under, new)

    async def _over(self, under: Under, new: Row) -> None:
        """The row goes over to the one that came."""
        s = self._s
        s.mark(under)                                                        # nobody wakes it from here on
        try:
            await s.write(under)
            await s.pane(under.key, explicit=False)
            await self._ended(under)
            await self._settled(under, new)
        except Exception as error:                                           # nobody waits for the words
            await self.back(under, words_of(error), new)

    def _woken(self, key: str) -> bool:
        """Whether the session lives, or a pane or a window is starting it."""
        s, row = self._s, self._s.listed(key)
        pane = s.a.hub.view.selected == key and s.a.terminal.kind is PtyKind.ATTACH
        out = s.a.apart is not None and s.a.apart.is_out(key)
        return pane or out or (row is not None and to_stop(row))

    async def _seen(self, key: str) -> None:
        """The list of `key`, read, or tried often enough."""
        for _ in range(READS):
            if self._s.record(key) is None or self._s.a.sessions.problem(key) is None:
                return
            await self._s.again(key)

    async def _undone(self, under: Under, new: Row) -> str | None:
        """What was started there ends; None, or why it could not."""
        if under.same:                                                       # its row rests there: never a second one
            return await self._same.undone(under, new)
        a = self._s.a
        try:
            verb = STOP if a.lifecycle.source(new.key).can.elsewhere else DELETE  # one the app alone lists goes
            result = await a.sources.act(verb, new)
            await a.sessions.poll_once(new.key)
            return None if result.code == 0 else said(result)
        except (CliError, LookupError, OSError, ValueError) as error:
            return words_of(error)

    def _unprompted(self, row: Row) -> bool:
        """Whether it came from another account and may have had no prompt since."""
        entry = self._s.a.sessions.record_of(row.key).entry(own_row(row).session_id)
        return entry is not None and entry.origin is not None

    async def _restarted(self, row: Row) -> str | None:
        """The first session started again, as its CLI does it; None, or why it could not."""
        a = self._s.a
        try:
            if a.lifecycle.offers(row, RESTART):
                result = await a.lifecycle.restart(row)
                return None if result.code == 0 else said(result)
            _, card = await pane_held.opened_or_card(a.sources.of(row.key), row)  # its terminal, opened again
            return None if card is None else " ".join(card["lines"])
        except (CliError, LookupError, OSError, ValueError) as error:
            return words_of(error)
