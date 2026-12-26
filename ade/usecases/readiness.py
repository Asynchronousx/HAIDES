"""Whether the CLI this app runs can serve it, said where a person looks first (the first-run words). Without it a CLI
that is missing reads as the list's raw failure, an old one as whatever its commands printed, and one not signed in as
nothing clear; here each is one verdict of its source (`SessionSource.check`), with the one thing to do.

When: one read at the backend's start, in a task of its own, after the pane was given its first card (the first state
is never held back by it); while a verdict stands, one read every `READ_EVERY_S` by the app's clock, whatever the list
did, until it is fine; while it is fine, a read of the list that failed asks for one read, and so does a session of it
that just stopped without a word of what for (a login that went away reads so), at most once every `READ_EVERY_S` (the
start's read counted). A read under way ends with the backend.

Where, in two places that exist: the bar, through `Sessions`' seam (`pushed_problem`:
while a verdict stands, what is pushed as `rows_problem` is a problem of the CLI's own name with the verdict's line,
in place of the list's own; `Sessions.problem()` keeps the list's own, so nothing a person can do is refused because
of a verdict); and the pane's card while nothing is selected, through `Terminal`'s seam (`card`). A selected row keeps
its own card. When a verdict comes or goes, both are said at once; a poll and a page leaving keep them. Wherever the
account is named, one word goes with it (`lacks`): that a sign-in is missing, or its program. No dialog. What the CLI
printed stays in the adapter.

There is one of these for the default source, and one for each account a person added (`usecases/accounts`), by the same
rule: those are given no `Terminal`, and say theirs in the bar alone.

Said to nobody whom it does not concern: a person who added another CLI and has nothing of the default one in the list
(`_unused`) is told nothing of it, in the bar or in the pane; nor of an added account with nothing in the list. Its own
place says it, where an account is chosen. An account that its person uses with nobody signed in (`use_unsigned`) is
never judged signed out: a key of their own does, and its CLI's word for that is no fault. The
first screen, before anything was added, leads with what is there (`_there`): where the default CLI is not found and
others are, the card names those and adds one, and the bar says nothing.
"""
from __future__ import annotations

import asyncio                                                               # a read in a task of its own
from collections.abc import Awaitable, Callable, Sequence                    # the other CLIs, asked for when they count

from ade.adapters.clock import Clock, Timer                                  # the 30 s rule
from ade.adapters.log import Log                                             # one line per change, no output
from ade.adapters.source_port import SessionSource                           # the CLI that is checked
from ade.model import pane                                                   # the cards of no row
from ade.model.accounts import AddableState                                  # another CLI, found on this computer
from ade.model.driving import PtyKind                                        # the login's view
from ade.model.merge import LATE                                             # a CLI that is waited for
from ade.model.session import unexplained                                    # a session that stopped, no more is known
from ade.model.source import (DEFAULT, LOGIN, PROGRAM, READ_EVERY_S, UNREADABLE, UNTESTED, Check,  # what a check
                              Verdict, full_key)                             # answers; the name of a source's list
from ade.model.state import CardState, Problem                               # what the page receives
from ade.usecases.sessions import Sessions                                   # the list's own problem
from ade.usecases.terminal import Terminal                                   # the pane: its pty, its card
from ade.usecases.view import ViewHub                                        # the selection, the pushed tree


ANSWER_S, YET_S = 1.0, 1.7                                                   # how long the start waits for the first list;
                                                                             # when the window says that none came yet


class Readiness:
    """Asks a source whether its CLI can serve the app (`SessionSource.check`) and says a verdict in the bar and, while
    nothing is selected, in the pane's card."""

    def __init__(self, source: SessionSource, clock: Clock, hub: ViewHub, sessions: Sessions, terminal: Terminal | None,
                 log: Log):
        """No read yet, no verdict. The launcher gives this to `Sessions` (`use_judge`), `card` to `Terminal`, `polled`
        to `Sessions.on_read`, and calls `start` and `stop`. With no `terminal` a verdict has no card."""
        self._source, self._clock, self._log = source, clock, log            # the outside world
        self._key = full_key(source.source.id, "")                           # the name `Sessions` has for its list
        self._hub, self._sessions, self._terminal = hub, sessions, terminal  # fellow use cases
        self._verdict: Verdict | None = None                                 # what the window says now
        self._others: Callable[[], Awaitable[Sequence[AddableState]]] | None = None  # who looks for the other CLIs
        self._found: tuple[AddableState, ...] = ()                           # those there were, while this one is missing
        self._late, self._yet = False, None                                  # its first list is waited for; the timer
        self._starting = False                                               # a session waits for its CLI
        self._reading: asyncio.Task | None = None                            # that read, when the start went on without
        self._nothing = {pane.NONE, pane.OTHERS, pane.WAITS, pane.NO_LIST}  # the cards of nothing selected
        self._began: float | None = None                                     # when the last read began; None: never
        self._task: asyncio.Task | None = None                               # the read under way, or the last one
        self._timer: Timer | None = None                                     # the next read while a verdict stands
        self._version_said, self._stopped = False, False                     # the start's log line; the backend ended
        self._unsigned = False                                               # it is used with nobody signed in
        self._judged_once = False                                            # whether a check has ended
        self._stood: set[str] | None = None                                  # its sessions that stopped before the last
                                                                             # check, unexplained; None: not looked at yet

    def use_others(self, look: Callable[[], Awaitable[Sequence[AddableState]]]) -> None:
        """Take who looks for the other coding CLIs on this computer (`usecases/accounts`): asked only after a check that
        did not find this one."""
        self._others = look                                                  # before the first check

    def use_unsigned(self, on: bool) -> None:
        """The person's word on this account: it is used with nobody signed in (`on`), and a verdict that says so goes at
        once; or no longer, and the next check judges it again."""
        self._unsigned = on                                                  # a read under way ends by it too
        if on and self.lacks == LOGIN:                                       # what is said now is not so
            if self._timer is not None:                                      # the next read of the 30 s rule
                self._timer.cancel()                                         # nothing stands that it would follow
            self._judged(None, False)                                        # fine, in the bar and beside its name

    def start(self, reading: asyncio.Task | None = None) -> None:
        """At the backend's start, after the pane was given its first card: one read in a task of its own, unless a
        failed first read of the list already asked for one (that read counts for the 30 s rule). `reading`: the first
        read of the list, when the start went on without it after `ANSWER_S`; it ends with the backend."""
        self._reading = reading                                              # None: it ended, or is not the start's
        self._yet = self._clock.call_later(YET_S - (ANSWER_S if reading else 0.0), self._not_yet)  # said by then
        if self._due():                                                      # never read, or long enough ago
            self._read_soon()                                                # never awaited here

    async def now(self) -> None:
        """One read, waited for (the one under way, if there is one): an account was added, and its answer says this."""
        read = self._read_soon()                                             # its verdict is said as any other
        if read is not None:                                                 # the backend goes on
            await read                                                       # until it is judged

    def stop(self) -> None:
        """At the backend's stop, or once its account was forgotten: the read under way is cancelled and none comes
        after it."""
        self._stopped = True                                                 # no read from now on
        for pending in (self._timer, self._task, self._yet, self._reading):  # the next read; the one under way; the list
            if pending is not None:                                          # there is one
                pending.cancel()                                             # ended with the backend

    async def polled(self, row) -> None:
        """`Sessions.on_read`'s listener, after every poll: while no verdict stands, a read of the list that failed, or
        a session that stopped since the last read with no word of what for, asks for one read, at most once every
        `READ_EVERY_S`. It only schedules: nothing is awaited here, so that no poll (nor a start or a delete awaiting
        one) waits for the CLI."""
        self._put_card()                                                     # its list came or failed; another CLI came
        doubt = self._sessions.problem(self._key) is not None or self._stopped_since()  # its own list, as last read
        doubt = doubt or self._starting                                      # or a start that waits for it
        if self._verdict is None and doubt and self._due():                  # while fine
            self._stood = None                                               # those there now are asked about
            self._read_soon()                                                # in a task of its own

    def _not_yet(self) -> None:
        """`YET_S` passed since the start: a first list that has not come is said, until it comes or fails."""
        self._late = True                                                    # asked at each word from here on
        if self._waits:                                                      # nothing is known of it
            self._sessions.put_problem()                                     # in the bar
            self._put_card()                                                 # and in the pane, with nothing selected

    @property
    def _waits(self) -> bool:
        """Whether no read of its list has ended, longer after the start than a list takes."""
        return self._late and self._sessions.unread(self._key) and self._sessions.problem(self._key) is None

    def _stopped_since(self) -> bool:
        """Whether a session of its list stopped after the last check was asked for, with no word of what for."""
        if self._sessions.unread(self._key):                                 # what it lists is not known
            return False                                                     # nor whether one did
        stand = {row.key for row in self._sessions.rows_of(self._key) if unexplained(row)}  # those there now
        self._stood = stand if self._stood is None else self._stood & stand  # one that went on may stop again
        return stand != self._stood                                          # one more than before

    def view_ended(self, kind: PtyKind) -> None:
        """`Terminal.on_view_ended`'s listener: when the CLI's login ended in the pane, one read at once, whatever the
        30 s rule says, so that a sign-in just made clears the verdict now; any other view, nothing."""
        if kind is not PtyKind.LOGIN or self._stopped:                       # another view, or the backend ended
            return                                                           # nothing to read
        self.again()                                                         # whoever's it was

    def again(self) -> None:
        """One read at once, in a task of its own: somebody signed in or out, or what is said now has another name."""
        if self._timer is not None:                                          # the next read of the 30 s rule
            self._timer.cancel()                                             # replaced by this one
        self._read_soon()                                                    # now, in a task of its own

    @property
    def said(self) -> str | None:
        """Why the CLI cannot be used now, as the bar says it: the standing verdict's line; None: it can, or that is not
        known."""
        return None if self._verdict is None else self._verdict.line         # one line

    @property
    def settled(self) -> bool:
        """Whether the first steps are behind the person: the CLI was checked, and nothing is wrong with it, or it is one
        that nobody uses here."""
        return self._judged_once and (self._verdict is None or self._unused())  # nothing is left to say in the pane

    @property
    def lacks(self) -> str | None:
        """What the CLI cannot be used without now (`Verdict.lacks`); None: nothing, or that is not known."""
        return None if self._verdict is None else self._verdict.lacks        # `login`, `program`

    def _unused(self) -> bool:
        """Whether the person works here without this account: nothing of its own belongs in the list and, for the
        default one, another CLI or account was added."""
        added = self._source.source.id != DEFAULT                            # one beside the default one
        return self._nothing_listed() and (added or len(self._hub.state().get("sources") or ()) > 1)  # as pushed

    def _there(self) -> tuple[AddableState, ...]:
        """The CLIs the first screen leads with: those found on this computer while this one is not, before any was
        added and with nothing of its own in the list; else none."""
        return self._found if self._empty() and not self._unused() else ()   # as the last check found them

    def _empty(self) -> bool:
        """Whether this is the default CLI and nothing of its own belongs in the list."""
        return self._source.source.id == DEFAULT and self._nothing_listed()

    def _nothing_listed(self) -> bool:
        """Whether nothing of this account belongs in the list, asked of its record: a list that fails draws no row
        either."""
        record = self._sessions.record_of(self._key)                         # None: not read, so not known
        return record is not None and not record.in_use()

    def pushed_problem(self, problem: Problem | None) -> Problem | None:
        """What `Sessions` pushes as `rows_problem` (its seam): while a verdict stands, a problem whose kind is the
        CLI's own name, whose message is the verdict's line and whose raw is None, in place of the list's own problem;
        else the list's own problem, unchanged. Of a CLI nobody uses here, neither: also not the raw failure of its
        list before the first check has ended; nor where the first screen leads with others. A CLI that a start waits
        for (`LATE`) is somebody's concern whoever uses it; one that has not listed anything yet is said as that."""
        self._starting = problem is not None and problem["kind"] == LATE     # a reason to ask whether it works at all
        if self._starting and (self._verdict is None or self._unused()):     # a start of the person's stands behind it
            return problem
        if (self._verdict is not None or not self._judged_once) and (self._unused() or self._there()):  # it cannot
            return None                                                      # serve, or not known yet: nobody's concern
        if self._verdict is None:                                            # the CLI is fine, or not known
            return problem or self._yet_problem()                            # the list's own, as it was; or none came
        return Problem(kind=self._source.source.cli, message=self._verdict.line, raw=None)  # said in the bar

    def _yet_problem(self) -> Problem | None:
        """What the bar says of a list that has not come yet; None: it came, or it is not late."""
        return Problem(kind=pane.WAITS, message=f"no answer from {self._label} yet", raw=None) if self._waits else None

    @property
    def _label(self) -> str:
        """The name of its CLI or account, as a person reads it."""
        return self._source.source.account or self._source.source.label

    def card(self, kind: str, key: str | None = None) -> CardState:
        """What the pane is given in place of `model.pane.card` for its cards of no row (`Terminal`'s seam): with
        nothing selected (`none`), the verdict's card while one stands and concerns the person, or the one that leads
        with the CLIs there are, or why nothing is listed (`_unlisted`); anything else as `pane.card` gives it (whether
        the list was read is `Sessions.unread`'s to say, never the bar's: a verdict may stand in it)."""
        if self._verdict is not None and kind == pane.NONE and not self._unused():  # nothing selected, a verdict stands
            there = self._there()                                            # the CLIs to lead with
            return pane.others_card(self._verdict, there) if there else pane.verdict_card(self._verdict)  # its words
        why = self._unlisted() if kind == pane.NONE and self._verdict is None and not self._unused() else None
        return why or pane.card(kind, key=key)                               # why nothing is listed; else today's card

    def _unlisted(self) -> CardState | None:
        """Why the list of the default CLI is not there, for the pane: it has not come yet, or it failed though its check
        found nothing wrong (before that check a failure is not judged: the CLI may be missing). None: it was read."""
        problem = self._sessions.problem(self._key)                          # the last read's
        if self._waits:
            return pane.waits_card(self._label)
        if problem is None or not self._judged_once:                         # read; or not judged yet
            return None
        return pane.no_list_card(self._label, problem["message"])            # which command, and what it said

    def _due(self) -> bool:
        """Whether a read may begin now: never read, or the last began `READ_EVERY_S` ago; never after the stop."""
        return not self._stopped and (self._began is None or self._clock.monotonic() - self._began >= READ_EVERY_S)

    def _read_soon(self) -> asyncio.Task | None:
        """One read in a task of its own, unless one runs or the backend stopped. The task is returned, so that the
        clock's timer awaits it on a test's fake clock (the real clock runs it as the task it is)."""
        if self._stopped:                                                    # the backend ended
            return None                                                      # nothing begins
        if self._task is None or self._task.done():                          # no read under way
            self._began = self._clock.monotonic()                            # the 30 s rule counts from here
            self._task = asyncio.get_running_loop().create_task(self._read())  # beside whatever asked
        return self._task                                                    # the one under way

    async def _read(self) -> None:
        """One read (`SessionSource.check`: bounded, no pty; a CLI that fails is an answer), said when it changed."""
        read = await self._source.check()                                    # its version, its verdict
        said = read.verdict                                                  # what its CLI says of itself
        if self._unsigned and said is not None and said.lacks == LOGIN:      # the person said that this is as it is
            said = None                                                      # nothing is wrong
        found = await self._look(said)                                       # the others, where it is missing
        news, self._found = found != self._found, found                      # one more, or one less, than before
        self._judged_once = True                                             # what its list says counts from now on
        self._say_version(read)                                              # once, at the first read
        self._judged(said, news)                                             # None: fine, or not known

    async def _look(self, said: Verdict | None) -> tuple[AddableState, ...]:
        """The other CLIs on this computer, looked for only where this one was not found; nothing is run."""
        if said is None or said.lacks != PROGRAM or self._others is None:    # it is there, or nobody can look
            return ()                                                        # they do not count
        return tuple(await self._others())                                   # a look along the PATH for each

    def _say_version(self, read: Check) -> None:
        """At the first read that printed a line: one log line when it could not be read, or names a version newer than
        «tested up to»; nothing in the window. Never the line itself."""
        printed = read.version is not None or read.note is not None          # the CLI answered something
        if self._version_said or not printed:                                # said already; or nothing to say yet
            return                                                           # once
        self._version_said, kind = True, f"{self._source.source.cli}.version"  # from now on; the CLI's own event
        if read.note == UNREADABLE:                                          # a line of another shape
            self._log.event(kind, outcome=UNREADABLE)                        # no value of it
        elif read.note == UNTESTED:                                          # newer than this app was checked on
            self._log.event(kind, version=read.version, outcome=UNTESTED)    # which one

    def _judged(self, said: Verdict | None, news: bool) -> None:
        """Keep `said`; when it changed, or what stands beside it did (`news`), say it at once in the bar and, when the
        pane shows nothing selected, in the card; while it stands, the next read in `READ_EVERY_S`."""
        changed, self._verdict = said != self._verdict, said                 # the new verdict, or none
        if said is not None:                                                 # a card of nothing selected
            self._nothing.add(said.kind)                                     # replaced by what is said next
        if changed:                                                          # one line in the log
            kind = "none" if said is None else said.kind                     # never what the CLI printed
            whose = self._source.source                                      # its name in the log, but the default's
            self._log.event(f"{whose.cli}.verdict", state=kind, **whose.logged())  # the kind only
        if changed or news:                                                  # the window must follow
            self._sessions.put_problem()                                     # what a poll would push
        self._put_card()                                                     # the pane, when it shows nothing selected:
                                                                             # a list that failed counts once judged
        if said is not None and not self._stopped:                           # it stands
            self._timer = self._clock.call_later(READ_EVERY_S, self._read_soon)  # read again, whatever the list does

    def _put_card(self) -> None:
        """The card of nothing selected, put at once only when the pane shows it now and with other words: nothing
        selected, no pty, and the card shown is that of nothing selected or a verdict's (a launch that could not start
        keeps its words). None for an account that has no card."""
        if self._terminal is None:                                           # said in the bar alone
            return                                                           # the pane is the default source's
        shown_card, card = self._hub.state()["terminal"]["card"], self.card(pane.NONE)  # what it says; what it should
        if self._hub.view.selected is None and self._terminal.kind is None and shown_card is not None \
                and shown_card["kind"] in self._nothing and shown_card != card:  # the pane of nothing selected
            self._terminal.put_card(card)                                    # the verdict's, or `none` again


def first_run(source: SessionSource, clock: Clock, hub: ViewHub, sessions: Sessions, terminal: Terminal,
              log: Log) -> Readiness:
    """The first-run words of the default source, wired: a verdict in the bar and in the card of nothing selected, a
    check asked after a failed read and at once when the login's own pane ends."""
    readiness = Readiness(source, clock, hub, sessions, terminal, log)       # what a first run says
    sessions.use_judge(source.source.id, readiness)                          # a verdict in the bar
    terminal.use_cards(readiness.card)                                       # and in the card of nothing selected
    sessions.on_read(readiness.polled)                                       # a failed read asks a check
    terminal.on_view_ended(readiness.view_ended)                             # the login's end asks one at once
    return readiness                                                         # kept on the backend
