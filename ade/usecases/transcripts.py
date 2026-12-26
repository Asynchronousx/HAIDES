"""Artifacts, subagents, touched paths and permission mode of a session, read again as its conversation grows.

What a conversation says comes from the history of the source the row runs on (`SessionSource.conversations`). The last
answer is given back with the next question, so that only what was added since is read; how a history is written down,
and in what pieces it is read off the loop, is its source's. A CLI whose history cannot be read says nothing here: no
page, no subagent, no path, no cover. A row is given whole: its `session_id` is taken again at every call (the follow
rule).

What a conversation said so far is kept as the facts the rules need (`model.conversation.Said`: a prompt was seen, the
paths edited, the pages published, the last permission mode, the folders it ran in), never as its lines: they can be
large. They are kept while the list holds the session, listed or drawn, and go with it (`keep_only`): one that comes
back is read again from its start. The one exception is the cover: a selected row with no process shows its
conversation's last lines, put as `panels.cover` by `follow`, emptied by `let_go` and once the row runs; never
logged. A line that could not be read is kept as the conversation's `Problem`, never skipped in silence. One read at
a time per conversation and per subagent, never one for the backend: the selected row's small conversation never
waits behind another row's large one.
"""
from __future__ import annotations

import asyncio                                                               # one read at a time for each
from dataclasses import dataclass, field                                     # what one said, and its lock
from typing import Sequence                                                  # rows

from ade.adapters.clock import Clock                                         # the wall clock of a subagent's mark
from ade.adapters.log import Log                                             # events
from ade.adapters.source_port import ConversationSource                      # where a history is read
from ade.model.conversation import Artifact, Said, Subagent, answered, turn_over  # what was said; rules
from ade.model.session import Row                                            # a session
from ade.model.source import split_key                                       # whose a row is
from ade.model.state import ArtifactState, Problem, StripState               # what the page receives
from ade.model.subagent import Item, StripEntry, strip_entry, strip_order, works_elsewhere  # the strip, a view
from ade.usecases.in_time import ended_within                                # a wait with a bound
from ade.usecases.sources import Sources                                     # the source of each row
from ade.usecases.view import ViewHub                                        # where the panels are pushed

SOON_S = 0.15                                                                # how long a fact of a row is waited for
_Place = tuple[str, str, str | None]                                         # a source, a conversation, a helper


class NotYet(OSError):
    """A record that takes long is still being read: what it says is not known, as when it cannot be read."""


@dataclass
class _Kept:
    """What one conversation, or one subagent, said so far and the lock of its reads, one object: a read still under way
    when it is let go of ends on its own, and shares nothing with the same one read again from its start."""
    said: Said | None = None                                                 # the last answer; None: nothing read yet
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)                 # one read at a time: no piece twice
    slow: bool = False                                                       # a read under way takes long


class Transcripts:
    """What the conversations of a row say. Keeps, for each one and each subagent, the last answer."""

    def __init__(self, sources: Sources, hub: ViewHub, log: Log, clock: Clock | None = None):
        """Nothing is read until a row is asked about. `clock` gives `now` to a subagent's mark (`clock.now()`:
        the launcher gives it); with None the mark does not ask when the subagent last wrote."""
        self._sources, self._hub, self._log = sources, hub, log              # the histories; the tree; events
        self._clock = clock                                                  # the wall clock, or None
        self._kept: dict[_Place, _Kept] = {}                                 # what each one said so far
        self._carried: dict[str, list[str]] = {}                             # row key → the conversations it carried
        self._epoch = 0                                                      # moved with the selection: late reads drop
        self._covered = False                                                # `panels.cover` holds lines
        self._page: asyncio.Future | None = None                             # at a start: done once a page is there
        self._reads: set[asyncio.Task] = set()                               # reads under way, kept until they end
        self._panels: set[asyncio.Task] = set()                              # who waits for the selected row's panels

    def after_page(self, page: asyncio.Future) -> None:
        """At a start: what only the panels show is read once `page` is done, for parsing a long record takes turns from
        the page that loads. A fact that a row's words need (`has_prompt`, `turns`) is read at once all the same."""
        self._page = page                                                    # done by a page, or by a bound

    def carry(self, rows: Sequence[Row]) -> None:
        """Remember each row's conversation (its `session_id` changes on `/clear` and `/branch`): `touched_paths`
        is the union over every conversation a row carried since the backend first saw it. Called at
        every poll; reads nothing."""
        for row in rows:                                                     # every listed session
            ids = self._carried.setdefault(row.key, [])                      # what it carried so far
            if row.session_id and row.session_id not in ids:                 # a new conversation
                ids.append(row.session_id)                                   # kept, in order

    def keep_only(self, source: str, rows: Sequence[Row]) -> None:
        """Let go of what every other session of `source` said: `rows` are all it has now, listed and drawn; nothing is
        known of another source's. The conversations a row carried stay, a few ids each: nothing else would say them
        again, should it come back."""
        ids = {i for row in rows for i in (*self._carried.get(row.key, ()), row.session_id)}  # their conversations
        self._kept = {place: kept for place, kept in self._kept.items()
                      if place[0] != source or place[1] in ids}              # theirs, with their subagents'

    async def has_prompt(self, row: Row) -> bool | None:
        """Whether a person sent something in the row's conversation; False when nothing is written yet; None when it
        cannot be read, or not yet (`NotYet`: the row then reads «needs you», never calm by mistake). A row with no
        `session_id` cannot be looked up, nor one whose CLI's history cannot be read: None."""
        if not row.session_id or self._history(row) is None:                 # nothing could be looked at
            return None                                                      # not known
        try:
            said = await self._read(row, row.session_id, soon=True)          # what it said so far
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            self._unreadable(row, error)                                     # in the log
            return None                                                      # never calm by mistake
        if said is None:                                                     # a session with no prompt writes nothing
            return False                                                     # none yet
        return True if said.prompt else (None if said.problem else False)    # a bad line: not known

    async def turn_over(self, row: Row) -> bool | None:
        """Whether the last turn of a row listed at work with a quiet process ended by itself
        (`model.conversation.turn_over`), by the read `has_prompt` makes; None when it is not known, or not yet."""
        try:
            said = await self._read(row, row.session_id, soon=True)          # what it said so far
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            self._unreadable(row, error)                                     # in the log
            return None                                                      # never a guess
        return None if said is None else turn_over(said.last, row.started_at)  # by its last turn

    async def turn_closed(self, row: Row) -> bool | None:
        """Whether the last turn of a row listed at work with a busy process is over, by the end of its CLI's own record
        (`TurnSource.closed`); None when a turn is under way, or it is not known, or its CLI does not tell."""
        turns = self._sources.of(row.key).turns                              # None: its record is not read
        return None if turns is None else await turns.closed(row)

    async def answered(self, row: Row) -> bool | None:
        """Whether something was answered in the row's conversation since its process began, by the read `has_prompt`
        makes; None when it cannot be known. While a long one is still being read: nothing that is known of, so that one
        just opened here again asks for nobody meanwhile (`model.went`); the read that ends says it."""
        if not row.session_id or self._history(row) is None:                 # nothing could be looked at
            return None
        try:
            said = await self._read(row, row.session_id, soon=True)          # what it said so far
        except NotYet:                                                       # a long one
            return False                                                     # asked again at the next read
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            self._unreadable(row, error)                                     # in the log
            return None                                                      # never a guess
        if said is None:                                                     # nothing is written yet
            return False
        over = answered(said.answer, row.started_at)
        return over if over or not said.problem else None                    # it may be the line that nobody could read

    async def turns(self, row: Row) -> int | None:
        """How many times either side spoke in the row's conversation, the mark of «seen»: the same read `has_prompt`
        makes. None when the row names no conversation, nothing is written yet, or it cannot be read (logged) or not
        yet: a row is never marked against a guess."""
        try:
            said = await self._read(row, row.session_id, soon=True)          # what it said so far
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            self._unreadable(row, error)                                     # in the log
            return None                                                      # never a guess
        return None if said is None else said.turns                          # nothing to mark, or the count

    def tells_files(self, row: Row) -> bool:
        """Whether the row's CLI names the files that it touches."""
        return self._sources.of(row.key).source.can.touched                  # as its source says

    async def touched_paths(self, row: Row, checkout: str) -> frozenset[str] | None:
        """The touched paths: the files that file tools wrote in every conversation the row has carried since the backend
        first saw it (its `session_id` changes on `/clear` and `/branch`), and those of its subagents except one that
        `model.subagent.works_elsewhere` than `checkout`. None for a CLI that does not name the files it touches
        (`Capabilities.touched`): not known, which is not «none»."""
        if not self.tells_files(row):                                        # it says nothing of them
            return None                                                      # no change can be called the session's
        found: dict[str, None] = {}                                          # every path, once
        for said, sub in await self._carried_said(row):                      # each conversation, then its subagents
            if not sub or not _elsewhere(said, checkout, self._hub.host):    # this checkout's edits
                found.update(dict.fromkeys(said.edited))                     # joined
        return frozenset(found)                                              # the union

    def wrote(self, row: Row) -> int:
        """How many files those file tools wrote, as the row's conversations and subagents were read last: nothing is read
        here."""
        return sum(len(said.edited) for said, _sub in self._known(row))      # each one, and its subagents'

    async def worked(self, row: Row) -> tuple[str, ...]:
        """The paths the row worked on (a file read, written or edited whose result came back without an error), over
        every conversation it carried, each followed by its subagents' (wherever they ran: lying outside is the point),
        each path once, in order of first success. While a long record is being read, those known so far: every poll
        asks again."""
        found: dict[str, None] = {}                                          # every path, once
        try:
            told = await self._carried_said(row, soon=True)                  # each conversation, then its subagents
        except NotYet:                                                       # one takes long
            told = self._known(row)                                          # as read last
        for said, _sub in told:                                              # in that order
            found.update(dict.fromkeys(said.worked))                         # first success keeps its place
        return tuple(found)                                                  # in order

    async def artifacts(self, row: Row) -> tuple[Artifact, ...]:
        """The pages published in the row's conversation (a subagent's pages are not listed)."""
        said = await self._read(row, row.session_id)                         # what it said so far
        return () if said is None else said.pages                            # as the source names them

    async def subagents(self, row: Row) -> tuple[StripEntry, ...]:
        """One `model.subagent.strip_entry` for each subagent of the row's conversation, `session_alive` being the row's
        `pid` and `now` the clock's, and `elsewhere` from `works_elsewhere` (judged against the row's own folder: the
        checkout is `usecases.changes`', which reads this module, so the folder stands in for it here); in
        `model.subagent.strip_order`."""
        now = self._clock.now() if self._clock is not None else None         # the wall clock, once for all
        helpers, host = await self._helpers(row, row.session_id), self._hub.host  # each with what it said; whose paths
        return strip_order((strip_entry(sub, row.pid is not None, now, _elsewhere(said, row.cwd, host)),
                            sub.written_at) for sub, said in helpers)        # running by id, then newest first

    async def subagent_items(self, row: Row, agent: str) -> tuple[Item, ...]:
        """What one subagent was asked, said and did, for its read-only view. An agent the session does not have raises
        `LookupError` naming it."""
        history, session = self._history(row), row.session_id                # where, and which
        subs = await history.subagents(session) if history is not None and session else ()  # its subagents
        sub = next((s for s in subs if s.agent == agent), None)              # the one asked for
        if sub is None:                                                      # not one of them
            raise LookupError(f"{row.key} has no subagent {agent!r}")        # named
        return await history.items(session, sub)                             # the readable pieces

    async def permission_mode(self, row: Row) -> str | None:
        """The last permission mode the row's conversation names."""
        said = await self._read(row, row.session_id)                         # what it said so far
        return None if said is None else said.mode                           # the last mode seen

    def problem(self, row: Row) -> Problem | None:
        """The first line of the row's conversations read so far that could not be read, as a `Problem` of kind
        `transcript` (for a panel's notes); None when every line did. Reads nothing."""
        source, ids = split_key(row.key)[0], {*self._carried.get(row.key, []), row.session_id}  # carried, and now
        said = [kept.said for (whose, conversation, _sub), kept in self._kept.items()
                if whose == source and conversation in ids and kept.said is not None]  # its own, as read so far
        return next((one.problem for one in said if one.problem is not None), None)  # the first kept

    def let_go(self) -> None:
        """The selection is moving: push both panels empty at once, as `follow(None)` does.
        Synchronous, no read: a `refresh` or a `follow` still under way for the old row pushes nothing afterwards
        (the epoch moved). What the files said so far is kept: it is every row's, read by offset."""
        self._overtake()                                                     # nobody waits for the old row's record
        self._hub.put("panels.artifacts", [])                                # no page of the old row
        self._hub.put("panels.strip", [])                                    # no subagent of it
        self._put_cover([])                                                  # no cover of it

    async def follow(self, row: Row | None) -> None:
        """The selected row changed, or its `name`, `cwd` or `session_id` did: re-root the readers on
        its transcript and `hub.put` the artifacts and the strip (`panels.artifacts`, `panels.strip`); with None,
        empty both. A `refresh` begun before it, for the old row, pushes nothing afterwards. A row with no process
        gets its cover (`panels.cover`), any other none."""
        self._overtake()                                                     # earlier refreshes are overtaken
        if row is not None:                                                  # a session is selected
            self.carry([row])                                                # its conversation, remembered
        await self._cover(row)                                               # its last lines, when it sleeps
        await self.refresh(row)                                              # read and push

    async def refresh(self, row: Row | None) -> None:
        """Read what the selected row's files added since the last read and push the two panels (called at every
        poll, so the strip and the artifacts follow a running session). A file that cannot be read is logged and
        leaves both panels as they were. Overtaken during its read by a `let_go` or a `follow`, it is
        back at once and pushes and logs nothing: the panels belong to another row by then, and the read goes on for
        whoever asks next. While one waits for a long record, the next poll's asks nothing."""
        epoch = self._epoch                                                  # checked after the read
        if row is None or (row.pid is not None and self._covered):           # nothing selected, or it runs now
            self._put_cover([])                                              # no cover
        if row is None:                                                      # nothing selected
            self._hub.put("panels.artifacts", [])                            # no page
            self._hub.put("panels.strip", [])                                # no subagent
            return                                                           # done
        if self._panels:                                                     # one waits for this row already
            return                                                           # it pushes what it finds
        waits = asyncio.get_running_loop().create_task(self._both(row))      # let go of by the next selection
        self._panels.add(waits)                                              # until then
        try:
            await asyncio.wait({waits})                                      # read, or let go of
            if waits.cancelled():                                            # the selection moved
                return                                                       # the panels are another row's
            pages, subs = waits.result()                                     # both, or the error
        except (OSError, ValueError) as error:                               # unreadable: said in the log
            if epoch == self._epoch:                                         # still the selected row's read
                self._unreadable(row, error)                                 # said once a read
            return                                                           # the panels stay as they were
        finally:
            waits.cancel()                                                   # nothing waits on once this is over
            self._panels.discard(waits)                                      # the next poll may ask
        if epoch != self._epoch:                                             # overtaken during the read
            return                                                           # nothing of the old row is pushed
        self._hub.put("panels.artifacts", [ArtifactState(title=a.title, url=a.url) for a in pages])
        self._hub.put("panels.strip", [StripState(agent=s.agent, type=s.type, description=s.description,
                                                  mark=s.mark.value, elsewhere=s.elsewhere) for s in subs])

    async def _both(self, row: Row) -> tuple[tuple[Artifact, ...], tuple[StripEntry, ...]]:
        """The two panels of the selected row, from the files."""
        if self._page is not None:                                           # a start
            await asyncio.wait({self._page})                                 # the page first
        return await self.artifacts(row), await self.subagents(row)          # one after the other

    def _overtake(self) -> None:
        """The selection moves: every call begun before is overtaken, and whoever waits for the old row's record waits
        no more, so that a long one never holds up the next row's panels. The read itself goes on, and is kept."""
        self._epoch += 1                                                     # late answers push nothing
        for waits in self._panels:                                           # one at most
            waits.cancel()                                                   # it is back at once
        self._panels = set()                                                 # the next row's may begin

    async def _cover(self, row: Row | None) -> None:
        """The cover of a selected row with no process (a listed one that is not running, or one drawn from the app's
        record): its conversation's last lines; none for a running row, a row with no conversation or nothing written
        yet, or one that cannot be read (logged, without a word of it). Overtaken by a `let_go` or another `follow`
        during its read, it puts nothing."""
        epoch, text = self._epoch, []                                        # checked after the read; none yet
        history = self._history(row) if row is not None and row.pid is None else None  # it sleeps
        if history is not None and row.session_id:                           # there is something to look at
            try:
                text = await history.cover(row.session_id)                   # its end, bounded, read off the loop
            except (OSError, ValueError) as error:                           # unreadable, or a wrong config dir
                self._log.event("transcript.unreadable", session=row.key, error=type(error).__name__)  # no words of it
        if epoch == self._epoch:                                             # still the selected row's
            self._put_cover(text)                                            # drawn above its card

    def _put_cover(self, text: list[str]) -> None:
        """Put `panels.cover`: a sleeping session's last lines."""
        self._covered = bool(text)                                           # whether it holds lines
        self._hub.put("panels.cover", text)                                  # as `js/card` draws it

    def _history(self, row: Row) -> ConversationSource | None:
        """The history the row's conversations are in; None for a CLI whose history cannot be read."""
        return self._sources.of(row.key).conversations                       # its source's

    def _unreadable(self, row: Row, error: Exception) -> None:
        """A read that could not be made, in the log; one that is still being made is no fault."""
        if isinstance(error, NotYet):                                        # a long record
            return                                                           # known in a while
        self._log.event("transcript.unreadable", session=row.key, error=f"{type(error).__name__}: {error}")  # said

    def _known(self, row: Row) -> list[tuple[Said, bool]]:
        """What the row's conversations and subagents said, as read last: nothing is read here (True for a
        subagent's)."""
        source, ids = split_key(row.key)[0], {*self._carried.get(row.key, ()), row.session_id}  # its conversations
        return [(kept.said, place[2] is not None) for place, kept in self._kept.items()
                if place[0] == source and place[1] in ids and kept.said is not None]  # read at least once

    async def _carried_said(self, row: Row, soon: bool = False) -> list[tuple[Said, bool]]:
        """What each conversation the row carried said, oldest first, each followed by its subagents' (by agent id;
        True for a subagent's). `soon`: as in `_read`."""
        if self._page is not None and not self._page.done():                 # a start, and no page yet
            if soon:                                                         # the caller does not wait
                raise NotYet("the page comes first")                         # it asks again
            await asyncio.wait({self._page})                                 # the page first
        self.carry([row])                                                    # the conversation it carries now
        out: list[tuple[Said, bool]] = []                                    # in order
        for conversation in self._carried.get(row.key, []):                  # each one, oldest first
            said = await self._read(row, conversation, soon=soon)            # the session's own
            if said is not None:                                             # something is written
                theirs = await self._helpers(row, conversation, soon)        # its subagents, by id
                out += [(said, False), *((s, True) for _sub, s in theirs)]  # and theirs
        return out                                                           # the facts, in order

    async def _helpers(self, row: Row, conversation: str | None, soon: bool = False) -> list[tuple[Subagent, Said]]:
        """The subagents of a conversation of the row, by id, each with what it said; none when the row names none."""
        history = self._history(row)                                         # where it is read
        subs = await history.subagents(conversation) if history is not None and conversation else ()  # as listed now
        read = [(sub, await self._read(row, conversation, sub, soon)) for sub in subs]  # one after the other
        return [(sub, said) for sub, said in read if said is not None]       # by id

    async def _read(self, row: Row, conversation: str | None, sub: Subagent | None = None,
                    soon: bool = False) -> Said | None:
        """What a conversation of the row, or one of its subagents, said up to now, gone on from the last answer; None
        when the row names none, nothing is written yet, or its CLI's history cannot be read. The answer is the
        conversation's whoever asked, so a caller overtaken meanwhile (its epoch moved) loses nothing it would have to
        read again: the read is a task of its own and ends whoever waits. With `soon`, a read that takes longer than
        `SOON_S`, or stands behind one that does, is a `NotYet` for the caller, who goes on without it."""
        history = self._history(row)                                         # where it is read
        if history is None or not conversation:                              # nowhere, or nothing to look for
            return None                                                      # nothing said
        place = (split_key(row.key)[0], conversation, None if sub is None else sub.agent)  # never another account's
        kept = self._kept.setdefault(place, _Kept())                         # what it said so far, and its lock
        if soon and kept.slow:                                               # a long read is under way
            raise NotYet(f"{conversation} is still being read")              # nobody stands behind it
        task = asyncio.get_running_loop().create_task(self._read_on(kept, history, conversation, sub))
        self._reads.add(task)                                                # kept: not collected mid-way
        task.add_done_callback(self._ended)                                  # forgotten once it ended
        if soon and self._clock is not None and not await ended_within(self._clock, task, SOON_S):
            kept.slow = True                                                 # until it ends
            raise NotYet(f"{conversation} is still being read")              # the caller goes on
        await asyncio.wait({task})                                           # a caller let go of ends no read
        return task.result()                                                 # what it said so far, or the error

    async def _read_on(self, kept: _Kept, history: ConversationSource, conversation: str,
                       sub: Subagent | None) -> Said | None:
        """One read of `conversation`, or of its subagent, gone on from what `kept` holds, and kept there."""
        async with kept.lock:                                                # one read at a time for this one
            try:
                said = await history.read(conversation, kept.said, sub)      # what was added
            finally:
                kept.slow = False                                            # whoever asks next may wait again
            if said is not None:                                             # something is written
                kept.said = said                                             # for the next read
        return said                                                          # what it said so far

    def _ended(self, task: asyncio.Task) -> None:
        """A read ended: let go of. Its error is the caller's; one that nobody waited for is met by the next read."""
        self._reads.discard(task)                                            # not under way
        if not task.cancelled():                                             # the backend's end cancels it
            task.exception()                                                 # looked at: no warning of the loop's


def _elsewhere(said: Said, checkout: str, host: str) -> bool:
    """Whether what was said was said in another checkout (`model.subagent.works_elsewhere`; `host`: whose paths)."""
    return works_elsewhere([{"cwd": folder} for folder in said.folders], checkout, host)  # the folders it ran in
