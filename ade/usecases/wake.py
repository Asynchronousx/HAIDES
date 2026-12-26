"""A session of another terminal brought here («Press twice»): ended there by a hang-up,
continued here in the background under the same `sessionId`. And a session that was open when the app or the machine
stopped, woken («Everything back, asleep»): a person's click or ↵ on its row, drawn from
the app's record, runs the bring's steps 3 and 4 with the wake's card and words (`WAKE`): a fresh read,
nothing run when its conversation is listed in a row of either kind (a listed entry is never resumed; the
selection follows it), else the resume by its conversation's id, then its entry awaited. A conversation with no
transcript while a listed one's is found (nothing was ever sent in it) is never resumed, nor a bring's process hung
up: its card says there is nothing to continue (`model.pane.never_sent`). The conversation a bring or a
wake resumes is the app's own already (its entry, found again by its `sessionId`); a copy the resume lists under
another conversation is marked own.

What it sends: one hang-up to the listed `pid` (`adapters.process_end`, nothing stronger), then the resume line through
`Lifecycle.resume`. It never selects: once the conversation's background row is listed, the selection follows it by
the list's own rule (`model.session.followed_key`, applied in `Sessions._read`), which leaves a person's own selection
alone, and the attach rule attaches it. Its cards (`bringing`, `not_brought`) are put only while the selection is still
that row's key and the pane shows no pty, both checked with no await before the put. A list that could not be read
proves nothing: never «gone», never «not listed». It deletes nothing and stops nothing; a copy stays listed.
"""
from __future__ import annotations

import asyncio                                                               # the retry's task; the waits
from dataclasses import dataclass                                            # a kept conversation; a way
from typing import Callable                                                  # a way's cards

from ade.adapters.clock import Clock                                         # the waits, on the clock
from ade.adapters.process_end import ProcessEnd                              # the hang-up
from ade.model import pane                                                   # the cards of a bring
from ade.model.begun import begun_here                                       # who started it
from ade.model.command_line import CliResult                                 # the resume's answer
from ade.model.path_form import same                                         # whether two folders are one
from ade.model.session import Row                                            # a session
from ade.model.session_name import kept_name, shown_name                     # what a session is called, and stays
from ade.model.source import conversation_of, full_key, source_of            # a conversation, across the sources
from ade.model.state import CardState, TrustOffer                            # a card; the trust act's
from ade.model.went import opened_again                                      # that it waits for its next prompt
from ade.usecases import own                                                 # a resume's copy: the app's own
from ade.usecases.lifecycle import NEW_ENTRY_READS, NEW_ENTRY_WAIT_S, Lifecycle  # a start's wait; the resume
from ade.usecases.sessions import Sessions                                   # the list, read afresh
from ade.usecases.terminal import Terminal                                   # the pane's card
from ade.usecases.terminal_types import PaneHub                              # the view of the window it is woken in
from ade.usecases.view import ViewHub                                        # the selection

END_WAIT_S, END_READ_S = 10.0, 0.5                                           # step 2: read every half second, 10 s in all
UNREAD = "the list could not be read: nothing was done"                      # step 1 on a list that failed
RUNNING = "a bring is running: wait for its end"                             # one bring, wake or retry at a time


class NotBrought(RuntimeError):
    """A bring that failed after its checks: its card (`model.pane`), and its lines as the command's refused answer."""

    def __init__(self, card: CardState):
        """`card` is the pane's card of the failure."""
        super().__init__(" ".join(card["lines"]))                            # the app's words, one line
        self.card = card                                                     # put when the pane may take it


@dataclass(frozen=True)
class Way:
    """What steps 3 and 4 say and look for: a bring's, or a wake's."""
    card: str                                                                # the card while they run
    unknown: Callable[[str | None], CardState]                               # no read could be read
    failed: Callable[[str | None], CardState]                                # the resume did not list it
    copied: Callable[[str], CardState]                                       # a copy was started, by the CLI named
    still_there: Callable[[], CardState]                                     # its key is listed (again)
    either: bool                                                             # its conversation in rows of either kind


BRING = Way(pane.BRINGING, pane.unknown_continued, pane.not_continued, pane.copied, pane.still_there, False)
WAKE = Way(pane.WAKING, pane.wake_unknown, pane.wake_failed, pane.wake_copied, pane.listed_now, True)


@dataclass(frozen=True)
class Kept:
    """A conversation not continued here yet: tried again by ↵ or a click on its card."""
    key: str                                                                 # the row's key, selected
    session_id: str                                                          # the conversation
    cwd: str                                                                 # its folder, as listed
    way: Way = BRING                                                         # a bring's, or a wake's
    label: str | None = None                                                 # what it is called: `--name`

    @property
    def conversation(self) -> str:
        """Its name across the sources (`model.source.conversation_of`): it says which CLI and account hold it."""
        return full_key(source_of(self.key), self.session_id)                # as its row's


class Wake:
    """One bring, wake or retry at a time; the conversation kept until another row is selected."""

    def __init__(self, sessions: Sessions, lifecycle: Lifecycle, terminal: Terminal, hub: ViewHub,
                 ender: ProcessEnd, clock: Clock):
        """Nothing running, nothing kept."""
        self._sessions, self._lifecycle, self._terminal = sessions, lifecycle, terminal  # fellow use cases
        self._hub, self._ender, self._clock = hub, ender, clock              # the view; the hang-up; the waits
        self._kept: Kept | None = None                                       # a conversation to try again
        self._running = False                                                # a bring or a retry under way
        self._busy: str | None = None                                        # its conversation (for `hide`)
        self._tasks: set[asyncio.Task] = set()                               # retries, kept until they end
        self._seats: dict[str, tuple[PaneHub, Terminal]] = {}                # a row's key → the window it is woken in
        self._apart: Callable[[str], bool] = lambda key: False               # whether a window of its own has a row
        self._renews: Callable[[Row], bool] = lambda row: False              # whether waking one begins it anew
        self._renew: Callable[[Row], None] = lambda row: None                # and what does that

    def use_renewal(self, renews: Callable[[Row], bool], renew: Callable[[Row], None]) -> None:
        """Ask `renews` whether a session came from another account and had no prompt since (`usecases/carry`): `renew`
        then begins it anew, for its CLI has nothing of it to resume."""
        self._renews, self._renew = renews, renew

    def use_apart(self, given: Callable[[str], bool]) -> None:
        """Ask `given` whether a session is in a window of its own: it is woken there (`open_in`), never here."""
        self._apart = given

    def busy(self) -> str | None:
        """The conversation a bring, a wake or a retry is under way for (`model.source.conversation_of`), or None
        (`hide` refuses its row, `restore` waits for its end)."""
        return self._busy if self._running else None                         # only while one runs

    async def bring(self, row: Row) -> None:
        """Bring the interactive row `row` here (the command `bring`, a person's only): (1) the list read afresh, the
        row still the same one; (2) `bringing`, one hang-up to the listed pid, the list read until it no longer shows
        it; (3) a fresh read, then the resume line unless the conversation is listed here already; (4) the list read
        until its background row shows. Raises `RuntimeError` or `ValueError` in the app's words when refused (nothing
        sent) and `NotBrought` when a step failed (its card put by the pane's rule); a second bring meanwhile is
        refused."""
        if self._running:                                                    # one at a time
            raise RuntimeError(RUNNING)                                      # nothing sent
        self._running, self._busy = True, conversation_of(row)               # from now on; whose
        try:
            fresh = await self._same(row)                                    # step 1: refused, or the read's row
            if await self._unwritten(fresh.key, fresh.session_id):           # nothing was ever sent in it
                self._kept = None                                            # nothing to try again
                raise NotBrought(pane.never_sent(False))                # nothing sent: no hang-up, no resume
            label = self._label(fresh) or kept_name(fresh)                   # its name, while its row is drawn
            self._kept = None                                                # a new bring replaces a kept one
            await self._end_there(fresh, label)                              # step 2
            await self._continue_here(Kept(fresh.key, fresh.session_id, fresh.cwd, BRING, label))  # steps 3 and 4
        except NotBrought as failure:                                        # a step failed
            self._put(row.key, failure.card)                                 # said in the pane, when it may be
            raise                                                            # and answered
        finally:
            self._running = False                                            # the next one may run

    def wake(self, row: Row) -> None:
        """A person's click or ↵ on a row of the app's record: steps 3 and 4 with the wake's card and
        words (`WAKE`), in a task of their own, the call answered at once. The pane says `waking` while they run (by
        the pane's rule); once the conversation's row is listed the selection follows it by the list's own rule and
        the attach rule attaches it at the next poll: nothing is attached here. Refused before anything
        starts: a row that is not a recorded one (`ValueError`), a bring or a wake under way (`RuntimeError`)."""
        if row.moving:                                                       # it goes on with another account just now
            raise RuntimeError(own.MOVES.format(name=shown_name(row)))
        if not row.recorded or not row.session_id:                           # only a lost session is resumed by id
            raise ValueError(f"{shown_name(row)} is not asleep here: nothing was done")
        if self._apart(row.key):                                             # its own window starts it
            return                                                           # nothing here
        if self._running:                                                    # one at a time, checked now
            raise RuntimeError(RUNNING)                                      # nothing started
        if self._renews(row):                                                # nothing to resume: from what it came with
            return self._renew(row)                                          # it says how that ends
        self._running, self._kept, self._busy = True, None, conversation_of(row)  # a new wake replaces a kept one
        self._start(Kept(row.key, row.session_id, row.cwd, WAKE, kept_name(row)))  # steps 3 and 4, not awaited

    async def open_in(self, row: Row, view: PaneHub, terminal: Terminal) -> None:
        """`wake` for a session in a window of its own: its cards are put in that window's `terminal`, over `view`. It
        waits for its turn, so that two windows opened at once start one after the other: each would take the other's
        new row for a copy of its own. Nothing is kept to try again: that window starts it anew when asked."""
        if self._renews(row):                                                # nothing to resume: from what it came with
            return self._renew(row)
        terminal.put_card(pane.card(pane.WAKING))                            # said while it waits too
        while self._running:                                                 # another bring or wake
            await self._sleep(END_READ_S)
        if view.view.selected != row.key:                                    # back in the main window meanwhile
            return
        self._running, self._busy = True, conversation_of(row)               # from now on; whose
        self._seats[row.key] = (view, terminal)                              # where its cards go
        try:
            await self._again(Kept(row.key, row.session_id, row.cwd, WAKE, kept_name(row)))  # steps 3 and 4
        finally:
            del self._seats[row.key]                                         # the main window's from now on
            if self._kept is not None and self._kept.key == row.key:         # not this one's to try again
                self._kept = None

    def retry(self, key: str) -> bool:
        """`select key …` from a page (↵ or a click on the card `not_brought` or `not_woken` that opens): steps 3 and 4
        again, in a task of their own, the call answered at once. False when no conversation is kept for `key`,
        another row was selected since, or (a wake's) its key is listed again (it is then forgotten, and the select
        goes on as today's); `RuntimeError` while a bring, a wake or a retry runs (nothing started)."""
        kept = self._kept                                                    # the conversation, if any
        if kept is None or kept.key != key:                                  # not this key's
            return False                                                     # the caller answers as today
        listed = kept.way.either and any(r.key == key for r in self._sessions.rows())  # a wake's row listed again
        if self._hub.view.selected != key or listed:                         # another row was selected since
            self._kept = None                                                # forgotten
            return False                                                     # the caller answers as today
        if self._running:                                                    # one at a time
            raise RuntimeError(RUNNING)                                      # nothing started
        self._running, self._busy = True, kept.conversation                  # from now on; whose
        self._start(kept)                                                    # steps 3 and 4, not awaited
        return True                                                          # started

    def _label(self, row: Row) -> str | None:
        """The app's label of `row`'s conversation, as its drawn row carries it, or None."""
        return next((r.label for r in self._sessions.shown_rows()
                     if r.label and conversation_of(r) == conversation_of(row)), None)  # `row` is as listed: no label

    def _start(self, kept: Kept) -> None:
        """Steps 3 and 4 for `kept` in a task of their own, kept until it ends."""
        task = asyncio.get_running_loop().create_task(self._again(kept))    # not awaited
        self._tasks.add(task)                                                # kept: not collected mid-way
        task.add_done_callback(self._tasks.discard)                          # forgotten once ended

    async def _again(self, kept: Kept) -> None:
        """Steps 3 and 4 for a kept conversation; a failure is said on the card (no command waits for it)."""
        try:
            await self._continue_here(kept)                                  # the resume, then its entry
        except NotBrought as failure:                                        # failed again
            self._put(kept.key, failure.card)                                # said in the pane, when it may be
        except (ValueError, RuntimeError) as refused:                        # `Lifecycle.resume` would not run it
            self._put(kept.key, kept.way.failed(str(refused)))               # its words, never «Waking it…» for ever
        finally:
            self._running = False                                            # the next one may run

    async def _same(self, row: Row) -> Row:
        """Step 1: the list read afresh; the row with `row`'s key, still interactive, with the same `sessionId` and a
        pid, as that read lists it. Anything else is refused, nothing sent."""
        if await self._read(row.key) is None:                                # a fresh read, which proves nothing
            raise RuntimeError(UNREAD)                                       # refused
        fresh = next((r for r in self._sessions.rows() if r.key == row.key), None)  # as listed now
        name = shown_name(row)                                               # as the list names it
        if fresh is None:                                                    # gone
            raise ValueError(f"{name} is not listed now: nothing was done")
        if fresh.kind != "interactive":                                      # a background row
            raise ValueError(f"{name} is not open in another terminal: nothing was done")
        if not fresh.session_id or fresh.session_id != row.session_id:       # no id to resume by, or another one
            raise ValueError(f"{name} has no conversation id to continue it by here: nothing was done"
                             if not fresh.session_id else f"{name} is another conversation now: nothing was done")
        if fresh.pid is None:                                                # no process to end
            raise ValueError(f"{name} lists no process: nothing was done")
        return fresh                                                         # its pid and folder are this read's

    async def _end_there(self, row: Row, label: str | None) -> None:
        """Step 2: `bringing`, one hang-up to the row's pid, then the list read until a read that could be read no
        longer shows it. `NotBrought` when the hang-up raised, the row is still listed at the bound, or no read could
        be read (then the conversation is kept: a retry reads first)."""
        self._put(row.key, pane.card(pane.BRINGING))                         # said while it ends
        try:
            await self._ender.hang_up(row.pid, row.key)                      # the one signal
        except (OSError, ValueError) as error:                               # refused before, or by the system
            raise NotBrought(pane.not_ended(_words(error), nothing_sent=True)) from None
        gone, unread = await self._gone(row.key)                             # the list, on the clock
        if gone is None:                                                     # no read could be read
            self._kept = Kept(row.key, row.session_id, row.cwd, BRING, label)  # ↵ reads before it runs anything
            raise NotBrought(pane.unknown_ended(unread))                     # said, with the read's message
        if not gone:                                                         # still listed at the bound
            raise NotBrought(pane.not_ended())                               # the control again

    async def _gone(self, key: str) -> tuple[bool | None, str | None]:
        """Read the list every `END_READ_S` for `END_WAIT_S`: True at the first read that could be read and no longer
        lists `key`; False when every readable read listed it; None when no read could be read (with its message)."""
        start, readable, message = self._clock.monotonic(), False, None      # the bound's start
        while True:                                                          # bounded below
            rows = await self._read(key)                                     # the list now
            if rows is not None:                                             # read
                readable = True                                              # one read counts
                if not any(r.key == key for r in rows):                      # no longer listed
                    return True, None                                        # it ended there
            else:                                                            # proves nothing
                message = self._sessions.problem(key)["message"]             # kept for the words
            if self._clock.monotonic() - start >= END_WAIT_S:                # the bound
                return (False if readable else None), message                # still there, or not known
            await self._sleep(END_READ_S)                                    # then again

    async def _continue_here(self, kept: Kept) -> None:
        """Steps 3 and 4 in `kept.way`'s words: a fresh read; nothing run when the conversation is listed here already
        (the selection follows it; for a wake, in a row of either kind) or its key is listed again; else the resume
        line, then its entry awaited."""
        way = kept.way                                                       # a bring's, or a wake's
        self._put(kept.key, pane.card(way.card))                             # said while it continues
        before = await self._read(kept.key)                                  # step 3's fresh read
        if before is None:                                                   # it proves nothing
            self._kept = kept                                                # ↵ tries again
            raise NotBrought(way.unknown(self._sessions.problem(kept.key)["message"]))
        if way.either and any(r.session_id == kept.session_id for r in before):  # a wake's conversation, listed
            self._kept = None                                                # followed by the list's rule
            return                                                           # nothing run
        if any(r.key == kept.key for r in before):                           # its key listed again
            self._kept = None                                                # nothing to try again
            raise NotBrought(way.still_there())                              # nothing run
        if _here(before, kept.session_id):                                   # `/bg` there, or a late entry
            self._kept = None                                                # followed by the list's rule
            return                                                           # nothing run
        if await self._unwritten(kept.key, kept.session_id):                 # nothing was ever sent in it
            self._kept = None                                                # nothing to try again
            raise NotBrought(pane.never_sent(way is WAKE))              # no resume line is run
        record = self._sessions.record_of(kept.key)                          # its source's
        if record is not None:
            record.change(lambda held: opened_again(held, kept.session_id))  # nobody is asked by its first words here
        result = await self._lifecycle.resume(kept.session_id, kept.cwd, kept.label, kept.key)  # its folder, its name
        if record is not None and result.code == 0:
            record.change(lambda held: begun_here(held, kept.session_id))    # HAIDES started it: with its own `PATH`
        await self._listed(kept, {r.key for r in before}, result)            # step 4

    async def _listed(self, kept: Kept, known: set[str], result: CliResult) -> None:
        """Step 4: the list read until the conversation's background row shows (bounded as a start's wait; once after
        a resume that failed). A new background row of another conversation in the folder is a copy."""
        unread, readable = None, False                                       # the last failed read; any read at all
        for attempt in range(NEW_ENTRY_READS):                               # bounded
            if attempt:                                                      # not before the first read
                await self._sleep(NEW_ENTRY_WAIT_S)                          # listed a moment later, maybe
            rows = await self._read(kept.key)                                # the list now
            if rows is None:                                                 # proves nothing
                unread = self._sessions.problem(kept.key)["message"]         # kept for the words
                continue                                                     # never «not listed»
            readable = True                                                  # one read counts
            if _here(rows, kept.session_id):                                 # brought: the selection follows it
                self._kept = None                                            # nothing to try again
                return                                                       # done
            copies = [r for r in rows if r.kind == "background" and same(r.cwd, kept.cwd, self._hub.host)
                      and r.key not in known]                                # new in its folder: a copy
            if copies:                                                       # a copy: the app started it
                self._kept = None                                            # nothing to try again
                await own.mark(self._sessions, copies)                       # own, drawn
                raise NotBrought(kept.way.copied(self._lifecycle.source(kept.key).label))  # left listed as any other
            if result.code != 0:                                             # the resume said it failed
                break                                                        # once is enough
        self._kept = kept                                                    # ↵ tries again
        if not readable:                                                     # no read could be read
            raise NotBrought(kept.way.unknown(unread))                       # said, with the read's message
        if self._lifecycle.untrusted(result, kept.key):                      # refused for its folder
            raise NotBrought(pane.not_trusted(kept.way is WAKE, _said(result),  # the act offered on the card
                                              TrustOffer(session_id=kept.conversation, folder=kept.cwd)))
        raise NotBrought(kept.way.failed(_said(result)))                     # Claude Code's own words, if any

    async def _unwritten(self, key: str, session_id: str) -> bool:
        """Whether nothing was ever sent in the conversation of the row `key` (`Recorder.unwritten`, vouched by the
        transcript of a conversation its source's last read lists); False with no record: nothing can be proved, the
        resume runs as before."""
        record = self._sessions.record_of(key)                               # its source's holds the reader
        listed = [r.session_id for r in self._sessions.rows_of(key) if r.session_id]  # the last read's conversations
        return record is not None and await record.unwritten(session_id, listed)  # or proves nothing

    async def _read(self, key: str) -> tuple[Row, ...] | None:
        """The list the row `key` is of, read now: its source's rows, or None when it could not be read."""
        await self._sessions.poll_once(key)                                  # a fresh read
        return None if self._sessions.problem(key) is not None else self._sessions.rows_of(key)

    def _put(self, key: str, card: CardState) -> None:
        """Put `card` only while the selection is still `key` and the pane shows no pty, both read now, with no await
        before the put: a person who moved to another row keeps their pane."""
        hub, terminal = self._seats.get(key, (self._hub, self._terminal))    # its own window's, or the main one's
        if hub.view.selected == key and terminal.kind is None:               # still that row, no pty
            terminal.put_card(card)                                          # said

    async def _sleep(self, seconds: float) -> None:
        """Wait on the clock (a test advances it)."""
        done = asyncio.get_running_loop().create_future()                    # resolved by the timer
        self._clock.call_later(seconds, lambda: done.done() or done.set_result(None))  # once
        await done                                                           # until then


def _here(rows, session_id: str) -> bool:
    """True when a background row of the conversation is listed."""
    return any(r.kind == "background" and r.session_id == session_id for r in rows)  # brought, or moved by `/bg`


def _words(error: Exception) -> str:
    """An error's words: the system's for an `OSError`, the adapter's for a refusal."""
    return (error.strerror if isinstance(error, OSError) and error.strerror else str(error)) or type(error).__name__


def _said(result: CliResult) -> str | None:
    """What Claude Code printed, as written (its error first), or None when it printed nothing."""
    return (result.stderr.strip() or result.stdout.strip()) or None          # its own words only
