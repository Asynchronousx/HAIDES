"""The one place that types something of HAIDES's own into a session: an order, a line for the session that leads. No
other code does (`tests/guard/rules_py.SITES`).

A line is typed only into a session that is at rest. Its row says so (`model/rest`), read again at that moment; its
CLI's own record says that its last turn is over with nothing asked (`model/turns`); nothing the person typed there waits
to be sent, no menu of the CLI's may stand open, and five seconds have passed since their last key. Between the last
look and the line, which is one write with its Enter, nothing is awaited: no question can open in between and take the
Enter for its answer. In every other case nothing is typed, and the caller is told why.

A session whose terminal HAIDES keeps gets it there. One that is shown by a line of its CLI gets it in a terminal that
nobody sees (`usecases/unseen`): a pane on it may show something else by now. Where the CLI lets one terminal alone show
a session, each such look pushes the person's pane out for a moment: so none is opened where words of theirs stand for
certain, and after a look in vain the next one is twice as far off, until they press a key there.

On Windows the Enter is a write of its own (`ENTER_S`), and goes only where nothing has changed since the text but what
the text itself changes (`_SEEN`). One that is held back leaves the text there, and the log says why.
"""
from __future__ import annotations

import asyncio                                                               # one line at a time for each session
from dataclasses import replace                                              # a record that is none yet
from enum import Enum                                                        # what became of it
from typing import Callable, NamedTuple                                      # the panes' last key; what is told
from weakref import WeakValueDictionary                                      # a lock lasts while somebody has it

from ade.adapters.clock import Clock                                         # the instants
from ade.adapters.log import Log                                             # events, never the text
from ade.adapters.pty_bridge import PtyClosed                                # it ended a moment ago
from ade.adapters.source_port import BEGINNING, SessionSource                # a whole record is new; whose session
from ade.model.held.typed import signed                                      # a line that may open a menu
from ade.model.orders import keys_of                                         # the text as one write
from ade.model.rest import UNBEGUN, Rest, begins, rest_of, runs_on           # what a row says
from ade.model.row import Row                                                # a session
from ade.model.source import HELD, own_row                                   # how it is shown
from ade.model.terminal.program_status import DONE, ERROR, IDLE, WORKING     # what its program says
from ade.model.turns import Record                                           # what its record says
from ade.usecases.broken_turns import BrokenTurns                            # what a stop left open
from ade.usecases.held_view import HeldView                                  # a terminal
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.sources import Sources                                     # the CLIs
from ade.usecases.unseen import NotOpened, Unseen                            # a terminal nobody sees

QUIET_S = 5.0                                                                # since the person's last key there
LOOK_AGAIN_S, LOOK_LAST_S = 30.0, 600.0                                      # where a look costs a terminal: the next
                                                                             # one after a first in vain, and at most
ENTER_S, LETTERS_A_S = 0.5, 10_000                                           # on Windows, from the text to its Enter, and
#                                          longer for a long one
_END = "\x1b[F"                                                              # the key End, before that Enter, in a kept
#                                          terminal: Codex has each letter as a key there, about 2,000 a second, and takes an
#                                          Enter up to 120 ms after the last one for a line's end in a paste, however late it
#                                          was written; a key that is no letter ends the paste at once
#                                          (https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/tui/src/bottom_pane/chat_composer.rs#L3985-L4001)
GONE = "it is not in the list any more"
UNREAD = "the list of sessions could not be read"
CANNOT = "HAIDES cannot read what its CLI answers"
UNSENT = "words that were not sent stand there"
TYPING = "the person typed there a moment ago"
MENU = "a menu, or an earlier prompt, may stand there since the person's last key"
WAKES = "it wakes up"
RECORD = "its CLI's record does not say yet that its turn is over"
UNTOLD = "its last turn may have ended with a question that its CLI does not tell"
MOVED = "it began something at that moment"
_SEEN = ((DONE, IDLE), (ERROR, IDLE))                                        # what our own text changes: at the first key
#                                          or paste Codex takes its result for seen, and says that it rests
#                                          (https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/tui/src/app.rs#L1031-L1036)


class Done(str, Enum):
    """What became of a line."""
    TYPED = "typed"
    WAITS = "waits"                                                          # not now: it may be tried again
    REFUSED = "refused"                                                      # never, as the session is


class Outcome(NamedTuple):
    """What became of it, and what the caller needs from then on."""
    done: Done
    why: str = ""                                                            # why not
    mark: object = None                                                      # where the record ended before it was typed
    again: float = 0.0                                                       # seconds before another look makes sense


class _Not(Exception):
    """Nothing is typed: the outcome says why."""

    def __init__(self, done: Done, why: str, again: float = 0.0):
        super().__init__(why)
        self.outcome = Outcome(done, why, again=again)


def _says(view: HeldView) -> str | None:
    """The state that its program tells now, without its title, which may come later."""
    return None if view.doing is None else view.doing.state


def _steered(lines: int, found: Record) -> bool:
    """Whether each of the lines that a person entered over its last turn, and that may have opened a menu, stands in
    the record as given to it then: none of those Enters took a menu's line and left its words unsent."""
    given = found.last.prompts[1:] if found.last is not None else ()         # the first one began the turn
    return 0 < lines <= sum(one.hand and not one.ours and signed(one.text) for one in given)


class Typist:
    """One per backend."""

    def __init__(self, sources: Sources, sessions: Sessions, unseen: Unseen, clock: Clock, log: Log,
                 last_key: Callable[[str, bool], float | None], size: Callable[[str], tuple[int, int]],
                 stands: Callable[[str], bool] = lambda _key: False, enter_s: float = 0.0):
        """Nothing is typed by itself. `last_key`: the instant of the person's last key in the panes, on a session by
        its key, or on any of its source; `size`: of the pane that shows a session, for a terminal of
        another size would leave that pane drawn at it; `stands`: whether words of theirs stand in it for certain;
        `enter_s`: from a text to its Enter, 0 for one write."""
        self._sources, self._sessions, self._unseen, self._clock, self._log = sources, sessions, unseen, clock, log
        self._last_key, self._size, self._stands, self._enter_s = last_key, size, stands, enter_s
        self._pauses: dict[str, tuple[float | None, float]] = {}             # → the last key at a look in vain, the next pause
        self.broken = BrokenTurns(sources, log)                              # turns that ended with their program
        self._entered: dict[str, tuple[int, object]] = {}                    # → its work, and the record at an Enter over it
        self._tasks: set[asyncio.Task] = set()
        self._stood: dict[str, float] = {}                                   # → when a line of ours was seen not to be taken
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()  # one for each session

    async def type(self, key: str, text: str, wanted: Callable[[Record], str | None]) -> Outcome:
        """Type `text` into the session `key` and send it, or say why not. `wanted` is asked before its
        terminal is opened and last of all, with what its record says: why the line is not wanted any more, or not yet;
        None: it is. Never two at once in one session."""
        async with self._locks.setdefault(key, asyncio.Lock()):
            try:
                row = self._rested(key)                                      # the cheap looks first
                source = self._sources.of(key)
                if source.turns is None or not source.source.can.told:
                    raise _Not(Done.REFUSED, CANNOT)
                self._still(key, source)
                found = await self._recorded(source, row)
                self._wanted(wanted, found)                                  # to open a terminal wakes who sleeps
                mark = await (self._held if source.source.can.open == HELD else self._shown)(source, row, text, wanted)
            except _Not as no:
                return no.outcome
            except LookupError:                                              # its account left meanwhile
                return Outcome(Done.REFUSED, GONE)
        self._pauses.pop(key, None)
        return Outcome(Done.TYPED, mark=mark)

    def stands(self, key: str) -> None:
        """A line of ours was not taken: it may stand there unsent, and nothing more is typed until the person has been
        there."""
        self._stood[key] = self._clock.monotonic()

    def taken(self, key: str) -> None:
        """That line was taken after all: nothing of ours stands there."""
        self._stood.pop(key, None)

    def entered(self, key: str) -> None:
        """The person pressed Enter in a pane on `key`: where the record ends now is kept when that may have opened a menu
        over its work."""
        task = asyncio.get_running_loop().create_task(self._note(key))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _note(self, key: str) -> None:
        """The first such Enter of a turn counts: every line of that kind after it stands behind this mark."""
        try:
            row, source = self._row(key), self._sources.of(key)
            if source.turns is None or source.source.can.open != HELD:
                return
            view: HeldView = await source.view(own_row(row))
            works = view.works                                               # this turn of its program's
            if view.steers <= 0 or self._entered.get(key, (0, None))[0] == works:
                return
            found = await source.turns.read(own_row(row))
        except (_Not, LookupError, OSError, ValueError):                     # it is gone: nothing is typed there
            return
        if found is not None and found.last is not None and found.last.open and view.works == works:
            self._entered[key] = (works, found.mark)                         # what began the turn stands before it

    async def _since(self, source: SessionSource, row: Row, view: HeldView) -> int:
        """How many lines of a person's that may have opened a menu stand in the record behind that Enter."""
        works, mark = self._entered.get(row.key, (0, None))
        if not view.stirred or view.works != works or mark is None:
            return 0
        found = await source.turns.read(own_row(row), mark)
        return 0 if found is None else sum(map(signed, found.persons()))

    # ---- the looks --------------------------------------------------------------------------------------------------
    def _row(self, key: str) -> Row:
        """The session as last read, of those the person sees."""
        row = next((one for one in self._sessions.shown_rows() if one.key == key), None)
        if row is None and self._sessions.unread(key):                       # one read that came to nothing
            raise _Not(Done.WAITS, UNREAD, 1.0)
        if row is None:                                                      # hidden, deleted, its account gone
            raise _Not(Done.REFUSED, GONE)
        return row

    def _rested(self, key: str) -> Row:
        """The same, at rest."""
        row = self._row(key)
        rest: Rest = rest_of(row)
        if not rest.now:
            raise _Not(Done.WAITS if rest.ever else Done.REFUSED, rest.why)
        return row

    def _still(self, key: str, source: SessionSource) -> None:
        """Five seconds since the person's last key: in this session's pane, or, where a pane may have been led to
        another session of the CLI's own, in any of its source's."""
        last = self._last_key(key, source.source.can.open != HELD)
        left = 0.0 if last is None else last + QUIET_S - self._clock.monotonic()
        if left > 0:
            raise _Not(Done.WAITS, TYPING, left)

    async def _recorded(self, source: SessionSource, row: Row) -> Record:
        """What its CLI's record says: that its last turn is over with nothing asked."""
        own = own_row(row)
        found = await source.turns.read(own)
        if begins(row) and (found is None or found.last is None):            # a line of ours is its first prompt
            if not source.turns.asks_plainly():
                raise _Not(Done.WAITS, UNBEGUN, LOOK_AGAIN_S)
            found = replace(found or Record(unasked=source.source.can.asks_nobody), mark=BEGINNING)
            if await source.turns.untold(own):
                raise _Not(Done.WAITS, UNTOLD, LOOK_AGAIN_S)
            return found
        over = found is not None and found.last is not None and (
            not found.last.open or await self.broken.over(row))              # its program was ended in the middle of it
        if not over:                                                         # none, none yet, or it goes on
            raise _Not(Done.WAITS, RECORD, 1.0)
        if not found.plain or await source.turns.untold(own):
            raise _Not(Done.WAITS, UNTOLD, LOOK_AGAIN_S)
        return found

    @staticmethod
    def _wanted(wanted: Callable[[Record], str | None], found: Record) -> None:
        """Whether the line is still wanted."""
        if (why := wanted(found)) is not None:
            raise _Not(Done.WAITS, why)

    # ---- the two terminals --------------------------------------------------------------------------------------------
    async def _held(self, source: SessionSource, row: Row, text: str, wanted) -> object:
        """In the terminal that is kept for it, opened when there is none. The new record's mark."""
        try:
            view: HeldView = await source.view(own_row(row))
        except (OSError, ValueError) as error:                               # no program, no way back
            raise _Not(Done.REFUSED, f"its terminal cannot be opened: {error}") from None
        if not view.spoken:                                                  # it was opened now
            raise _Not(Done.WAITS, WAKES, 2.0)

        works, since = view.works, await self._since(source, row, view)

        def clear(found: Record) -> None:
            """Nothing of the person's stands there."""
            if view.unsent or (self._last_key(row.key, False) or 0.0) < self._stood.get(row.key, 0.0):
                raise _Not(Done.WAITS, UNSENT)
            sent = view.works == works and 0 < view.steers <= since or _steered(view.steers, found)
            if view.stirred and not sent:
                raise _Not(Done.WAITS, MENU)
        return await self._type(source, row.key, view, text, clear, wanted)

    async def _shown(self, source: SessionSource, row: Row, text: str, wanted) -> object:
        """In a terminal of its own that nobody sees."""
        last = self._last_key(row.key, False)
        if self._stands(row.key) and last is not None and self._clock.monotonic() - last < LOOK_LAST_S:
            raise _Not(Done.WAITS, UNSENT, LOOK_AGAIN_S)                     # later they may have been sent elsewhere
        try:
            async with self._unseen.on(source, own_row(row), self._size(row.key), source.turns.unsent) as (view, screen):
                def clear(_found: Record | None = None) -> None:
                    """Its input line is there, and empty."""
                    waits = source.turns.unsent(screen())
                    if waits is not False:
                        raise _Not(Done.WAITS, UNSENT if waits else MENU, self._in_vain(row.key))
                clear()                                                      # before anything is asked for it
                return await self._type(source, row.key, view, text, clear, wanted)
        except NotOpened as error:
            raise _Not(Done.WAITS, str(error), self._in_vain(row.key)) from None

    def _in_vain(self, key: str) -> float:
        """The seconds until another look at the terminal of `key`: twice as many as after the one before, unless the
        person has pressed a key there since."""
        last = self._last_key(key, False)
        was, pause = self._pauses.get(key, (last, LOOK_AGAIN_S))
        pause = pause if was == last else LOOK_AGAIN_S
        self._pauses[key] = last, min(pause * 2, LOOK_LAST_S)
        return pause

    async def _type(self, source: SessionSource, key: str, view: HeldView, text: str, clear: Callable[[Record], None],
                    wanted) -> object:
        """The last looks and the write."""
        keys, before = keys_of(text), view.doing                             # what its program says now
        found = await self._looks(source, key)
        # From here to the write nothing is awaited.
        row = self._rested(key)
        self._still(key, source)
        clear(found)
        works = view.doing is not None and view.doing.state == WORKING
        if view.doing != before or works and not runs_on(row):               # «working» is said of a command that runs
            raise _Not(Done.WAITS, MOVED)                                    # on as well: «1 shell still running»
        self._wanted(wanted, found)
        try:
            self._write(view, keys[:-1] if self._enter_s else keys)
        except PtyClosed:
            raise _Not(Done.WAITS, WAKES, 2.0) from None
        held = await self._enter(source, key, view, len(keys)) if self._enter_s else None
        if held is None:
            self._log.event("line.typed", session=key, count=len(text))      # never its words
        else:                                                                # it stands there: told as not taken, later
            self._log.event("line.unsent", session=key, count=len(text), reason=held)
        return found.mark

    @staticmethod
    def _write(view: HeldView, keys: str) -> None:
        """The one place where something of HAIDES's own goes into a terminal: a line, and on Windows then its Enter."""
        view.type_line(keys)

    async def _looks(self, source: SessionSource, key: str) -> Record:
        """What the record of a session at rest says, and its state of this moment."""
        found = await self._recorded(source, self._rested(key))
        await self._sessions.poll_once(key)
        if runs_on(self._rested(key)):                                       # its list says «busy» of a new turn as well
            found = await self._recorded(source, self._rested(key))          # so its record is asked again, last
        return found

    async def _enter(self, source: SessionSource, key: str, view: HeldView, letters: int) -> str | None:
        """The Enter of a text that was typed without it, a moment later and after the same looks. Not where something
        may be asked by now, or the person has pressed a key: the text stands there, and why is told. In a terminal that
        is kept the key `_END` goes first, by itself and after the same looks: some programs read two keys as one."""
        others, passed = source.source.can.open != HELD, asyncio.Event()     # as `_still` asks for the last key
        last, was = self._last_key(key, others), _says(view)
        self._clock.call_later(self._enter_s + letters / LETTERS_A_S, passed.set)
        await passed.wait()
        try:
            for one in ("\r",) if others else (_END, "\r"):
                await self._looks(source, key)
                self._rested(key)
                if self._last_key(key, others) != last:
                    return TYPING
                if _says(view) != was and (was, _says(view)) not in _SEEN:
                    return MOVED
                self._write(view, one)
        except _Not as no:                                                   # it is at rest no more
            return no.outcome.why
        except (LookupError, PtyClosed):
            return GONE
        return None

