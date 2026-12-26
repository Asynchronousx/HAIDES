"""A conversation goes on with another account as ITSELF (`usecases/carry`): the steps that differ from a copy's, for
the CLIs whose accounts can share one text (`adapters/source_port.SameConversation`).

Nothing is stopped before it is known that the other account may have it: no process in it anywhere, and no second
version of it there. Then its process ends, for good, and only then the text gets its name there (a name over an open
file would part the two) and the session goes on, under the same id. A session that rests there already is woken as
its CLI kept it; when that is not how the conversation stands now, its row is taken away first and it begins there as
it stands, but never a row that holds something of a person's: then it is woken, and one line says what is different.
"""
from __future__ import annotations

from dataclasses import replace                                              # one value of how it stands

from ade.adapters.source_port import SameConversation, SessionSource, same_of  # an account
from ade.model.acted import said                                             # what a line printed
from ade.model.carry import Under, came, conversation, left_for              # one move
from ade.model.command_line import CliError, CommandLine                     # a line
from ade.model.record import marked                                          # a row that rests there
from ade.model.same_conversation import (NOT_KNOWN, OTHERS, TWO, Stood, agree, alive, copied, doubted,
                                         names_one, otherwise)               # the rules
from ade.model.session import Row, to_stop                                   # a session
from ade.model.source import DELETE, STOP, full_key, own_row, source_of      # the acts; whose it is
from ade.usecases.carry_steps import READS, NotMoved, Steps, words_of        # the small reads

SETTLE_S = 1.2                                                               # after its process is gone: its CLI still
#                                                                              says «already running» for up to a second
LOOK_S = 0.25                                                                # between two looks for its end
NOT_ENDED = "it did not end here"
SECOND = "it is open in a second terminal with {label} too: close that one, then try again"
COPIED = "{label} began a copy of it instead; the copy was ended"
COPY_LEFT = "{label} began a copy of it instead, which could not be ended ({why}): it is in that account's list"
PARTED = "{label} did not take the conversation up"


class OnlyCopy(NotMoved):
    """It cannot go on there as itself with all it was started with; a copy can."""


class Same:
    """Those steps, for the one move under way."""

    def __init__(self, steps: Steps):
        """Nothing is asked."""
        self._s, self._a = steps, steps.a                                    # the small reads; the app's parts
        self._stood: dict[str, Stood] = {}                                   # a conversation → as it stood before the stop

    def can(self, key: str, to: str) -> bool:
        """Whether both accounts can share one text."""
        return None not in (self._of(key), self._of(to))

    async def fits(self, row: Row, to: str, file: str) -> None:
        """`NotMoved` before anything is stopped: it runs in a second place, or the other account has another
        version."""
        if alive(row.session_id, self._a.sessions.rows_of(row.key), row.key) is not None:  # a terminal has it too
            raise NotMoved(SECOND.format(label=self._label(row.key)), "")
        await self._alone(row.key, row.session_id)
        try:
            await self._of(to).fits(file)
        except (OSError, ValueError) as error:
            raise self._two(row.key, to, error) from error
        now = self._stood[row.session_id] = await self._now(row, file)       # while its CLI knows it
        if (rests := self._rests(to, row.session_id)) is not None:           # nothing can be given to that one
            await self._holds(to, now, rests, await self._of(to).stood(own_row(rests)))

    async def alone(self, row: Row) -> None:
        """`NotMoved` where it runs in a second place: a copy is not begun of one that is written on either."""
        await self._alone(row.key, row.session_id)
        await self._now(row, "")

    async def _now(self, row: Row, file: str) -> Stood:
        """What it was started with and stands in; `NotMoved` where that is not known: nothing of it is lost unsaid."""
        now = await self._of(row.key).stood(own_row(row), file or None)
        if now.more is None:                                                 # its CLI's file of it cannot be read
            raise NotMoved(NOT_KNOWN.format(label=self._label(row.key)))
        return now

    async def _holds(self, to: str, now: Stood, rests: Row, kept: Stood) -> tuple[str, ...]:
        """What the row that rests there would do without, in words, where it cannot be taken away; `OnlyCopy` where the
        session could do more there than here: no option can be given to that row."""
        if not kept.keeps:                                                   # it goes, and all is given again
            return ()
        if kept.more is None:                                                # who knows what it could do
            raise NotMoved(NOT_KNOWN.format(label=self._label(to)))
        wider, fewer = self._of(to).unlike(now, kept)
        if wider:
            raise OnlyCopy(OTHERS.format(label=self._label(to), what=", ".join(wider)), "")
        return fewer

    def _rests(self, to: str, talk: str) -> Row | None:
        """The row of the conversation that rests in the account it goes to."""
        return next((one for one in self._a.sessions.rows_of(to) if one.session_id == talk
                     and one.kind == "background" and one.pid is None), None)

    async def ended(self, under: Under) -> None:
        """Its session, stopped by its own CLI: its process seen to be gone, and a moment more. `NotMoved` otherwise."""
        row = self._s.listed(under.key)
        if row is None:                                                      # its CLI knows of none
            return
        pids = {row.pid} - {None}
        result = await self._a.lifecycle.stop(row)
        for _ in range(int(READS / LOOK_S)):
            row = self._s.listed(under.key)
            pids |= {None if row is None else row.pid} - {None}              # one that was starting a moment ago
            read = self._a.sessions.problem(under.key) is None               # seen, not guessed
            if read and (row is None or not to_stop(row)) and not any(map(self._a.lives, pids)):
                break
            if result.code != 0 and row is not None and to_stop(row):        # refused: it runs on
                raise NotMoved(said(result))
            await self._again(under.key, LOOK_S)
        else:
            raise NotMoved(NOT_ENDED)
        await self._again(under.key, SETTLE_S)
        row = self._s.listed(under.key)
        if row is not None and to_stop(row):                                 # somebody woke it meanwhile
            raise NotMoved(NOT_ENDED)
        self._a.lifecycle.stops.ended(under.key)                             # no pane is bringing it up any more

    async def line(self, under: Under) -> tuple[CommandLine, str]:
        """The text has its name there; what is run to go on with it, and what is said of it afterwards."""
        key, talk = full_key(under.to, ""), conversation(under)
        here, there = self._of(under.key), self._of(key)
        await self._alone(under.key, talk)                                   # read a moment ago, and again now
        file = await here.file(talk)                                         # a `/cd` moves it
        if file is None:
            raise NotMoved("its conversation is not on the disk any more", "start a new session to go on")
        row = self._s.listed(under.key)
        now = await here.stood(own_row(row) if row is not None else self._as_left(under), file)
        now = replace(now, folder=under.folder)                              # where it worked: a list may forget it
        if now.more is None:                                                 # its CLI let go of it
            now = replace(now, more=self._stood.get(talk, now).more)         # as it was read before the stop
        if now.more is None:
            raise NotMoved(NOT_KNOWN.format(label=self._label(under.key)))
        await self._take(under, file)
        rests, note = self._rests(key, talk), doubted(now)
        if rests is not None:
            kept = await there.stood(own_row(rests))
            if agree(now, kept):
                return there.wake_line(own_row(rests)), note
            fewer = await self._holds(key, now, rests, kept)
            if kept.keeps or not await self._gone(rests):                    # a person's files, or its CLI kept it
                fewer = fewer or await self._holds(key, now, rests, replace(kept, keeps=True))
                return there.wake_line(own_row(rests)), otherwise(now, kept, self._label(key), fewer) or note
            await self._take(under, file)                                    # its CLI may have taken the name along
        return there.first_line(self._a.lifecycle.goes_on_as(under), now), note

    async def copy_line(self, under: Under) -> CommandLine:
        """What goes on with a copy, as the one it is made of stands: nothing it was started with is lost."""
        row, here = self._s.listed(under.key), self._of(under.key)
        now = await here.stood(own_row(row) if row is not None else self._as_left(under), under.file)
        if now.more is None:                                                 # not known
            raise NotMoved(NOT_KNOWN.format(label=self._label(under.key)))
        resume = replace(self._a.lifecycle.goes_on_as(under), folder=under.folder)
        return self._of(full_key(under.to, "")).copy_line(resume, under.file, now)

    def runs_here(self, under: Under) -> bool:
        """Whether one that goes on as itself has a process where it was left: nothing took its place then."""
        return under.same and alive(conversation(under), self._a.sessions.rows_of(under.key)) is not None

    async def copy_ended(self, under: Under) -> str | None:
        """Once the line has run: why what came is not it, with the copy that came instead ended; None: nothing says so
        yet. An app that ended before it wrote the answer down knows a copy as any (`model.carry.came`)."""
        key = full_key(under.to, "")
        rows = self._a.sessions.rows_of(key)
        copy = copied(conversation(under), under.said, under.known, rows)
        if copy is None and not names_one(under.said, [one.id for one in rows]):  # it names none
            copy = came(replace(under, same=False, said=""),                 # never the row it rests in there
                        [row for row in rows if row.session_id != conversation(under)], self._a.hub.host)
        if copy is None:
            return None
        label, why = self._label(key), await self._ended_there(copy)
        return COPIED.format(label=label) if why is None else COPY_LEFT.format(label=label, why=why)

    async def whole(self, under: Under) -> bool:
        """Whether both accounts have the one text still."""
        try:
            return await self._of(full_key(under.to, "")).whole(conversation(under))
        except (OSError, ValueError):
            return False

    async def undone(self, under: Under, new: Row) -> str | None:
        """The session there ends, and its row rests; None, or why it could not. What was said in it comes along."""
        key, talk = full_key(under.to, ""), conversation(under)
        there, now, rests = self._a.sessions.record_of(key), self._a.clock.now(), own_row(new)
        there.change(lambda record: left_for(marked(record, [rests], now), talk, source_of(under.key), now, True))
        await there.save()                                                   # its row is there, and is drawn here
        why = await self._stopped(new)
        if why is not None:                                                  # it runs there: the row follows it soon
            return why
        try:
            file = await self._of(key).file(talk)
            if file is not None:                                             # where no link can be made it is longer
                await self._of(under.key).take(file, under.folder)
        except (OSError, ValueError) as error:                               # the text here stays as it is
            self._a.log.event("carry", session=under.key, outcome="not brought back", error=words_of(error))
        return None

    async def helped(self, under: Under) -> None:
        """What its helpers wrote goes along, in the background; a failure is said in the log alone."""
        try:
            count = await self._of(full_key(under.to, "")).helped(conversation(under))
            self._a.log.event("carry", session=under.key, outcome="helpers", count=count)
        except (OSError, ValueError, LookupError) as error:
            self._a.log.event("carry", session=under.key, outcome="helpers not taken", error=words_of(error))

    # ---- small ones -------------------------------------------------------------------------------------------------

    def _of(self, key: str) -> SameConversation | None:
        """The account's, or None."""
        return same_of(self._a.sources.of(key))

    def _label(self, key: str) -> str:
        """As its person calls it."""
        return self._a.sources.of(key).source.label

    def _two(self, key: str, to: str, error: Exception) -> NotMoved:
        """The one line of a text that cannot go on there."""
        if isinstance(error, OSError):                                       # the disk's own words
            return NotMoved(words_of(error))
        return NotMoved(TWO.format(here=self._label(key), there=self._label(to)), "")

    def _as_left(self, under: Under) -> Row:
        """The session as the move knew it, once its CLI lists it no more."""
        return Row(key=under.key, kind="background", cwd=under.folder, started_at=under.at, id=None,
                   session_id=conversation(under), name=None, pid=None, state="done", status=None, waiting_for=None,
                   raw={})

    async def _alone(self, key: str, talk: str) -> None:
        """`NotMoved` unless no other account has a process in it."""
        try:
            await self._a.lifecycle.one_alive.refuse(key, talk)
        except ValueError as why:
            raise NotMoved(str(why), "") from why

    async def _take(self, under: Under, file: str) -> None:
        """One text, two names, or `NotMoved` with nothing changed."""
        try:
            await self._of(full_key(under.to, "")).take(file, under.place or under.folder)
        except (OSError, ValueError) as error:
            raise self._two(under.key, full_key(under.to, ""), error) from error

    async def _gone(self, row: Row) -> bool:
        """The row that rests there is taken away by its CLI: its conversation stays."""
        try:
            result = await self._a.sources.act(DELETE, row)
            await self._a.sessions.poll_once(row.key)
            return result.code == 0 and self._s.listed(row.key) is None
        except (CliError, LookupError, OSError, ValueError):
            return False

    async def _stopped(self, row: Row) -> str | None:
        """Its process ended, seen to be gone; None, or why not."""
        try:
            result = await self._a.sources.act(STOP, row)
            for _ in range(int(READS / LOOK_S)):
                await self._again(row.key, LOOK_S)
                now = self._s.listed(row.key)
                if self._a.sessions.problem(row.key) is None and (now is None or now.pid is None) and \
                        not (row.pid is not None and self._a.lives(row.pid)):
                    await self._s.sleep(SETTLE_S)
                    self._a.lifecycle.stops.ended(row.key)
                    return None
            return said(result) if result.code != 0 else NOT_ENDED
        except (CliError, LookupError, OSError, ValueError) as error:
            return words_of(error)

    async def _ended_there(self, copy: Row) -> str | None:
        """The copy ends and goes; None, or why it could not."""
        why = await self._stopped(copy)
        return why if why is not None else None if await self._gone(copy) else "it is still listed"

    async def _again(self, key: str, seconds: float) -> None:
        """A moment, then the list once more."""
        await self._s.sleep(seconds)
        await self._a.sessions.poll_once(key)
