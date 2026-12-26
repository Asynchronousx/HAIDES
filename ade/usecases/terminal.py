"""The live attach of the selected session and the launch shown in the pane.

One pty at a time (`usecases/pane_pty`), shared by every open page (`usecases/pages`). `send_input` is a caller of
`Pty.feed_pty` (guard). The app never answers a prompt: nothing here writes a byte of its own. Which session a
keystroke reaches: every close and every open bumps a generation (older output, exits, rests and reads are dropped), a
close that ended a pty sends every page a numbered `reset` and the next open another, and a page writes only once it
acknowledged the current pty's number; a pty exists only while a page is open, a reload included. When a selected
session is attached is the attach rule's (`usecases/attach_rule`); a launch's pty is hung up, never signalled (the
session must outlive it). Where the pane shows no pty it says why in a card (`model/pane`) and every page's widget was
cleared. What shows a session is its source's to say (`_open_attach`). Of the shared view it takes `PaneHub` alone.
"""
from __future__ import annotations

import asyncio                                                               # the lock, the launch's end, waits
from typing import AsyncContextManager, Awaitable, Callable, Mapping         # the pty's maker; a line's variables

from ade.adapters.clock import Clock
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import Pty, PtyClosed                           # the pty
from ade.model import pane                                                   # the cards where no pty is shown
from ade.model.command_line import CommandLine                               # a launch line
from ade.model.driving import PtyKind, is_view                               # what the pane runs
from ade.model.session import Row                                            # a session
from ade.model.source import own_row                                         # a row as its source listed it
from ade.model.state import (REPORT_CUT, REPORT_FRONT, REPORT_INPUT, REPORT_ON_SCREEN, REPORT_VISIBLE,  # the reports
                             CardState, TerminalState)                       # the part
from ade.usecases.attach_rule import AttachRule, Stops
from ade.usecases.kept_lines import KeptLines                                # what stays beside it till a click
from ade.usecases import pane_held                                           # a terminal that its source keeps open
from ade.usecases.pages import Pages                                         # the pages that show the pane
from ade.usecases.pane_pty import PanePty                                    # the one pty, and what takes its place
from ade.usecases.pane_size import PaneSize                                  # the size on its way to the pty; its lines
from ade.usecases.sources import Sources                                     # the CLI a row runs on
from ade.usecases.terminal_types import (CUTS, DEFAULT_COLS, DEFAULT_ROWS,   # two keys; sizes
                                         RETELL_GAP_S, click_of,             # a retell's gap; a note's click
                                         PUT_AWAY, PageSink, PaneHub)        # what ends a line that stays; the view
from ade.usecases.terminal_view import GivenBack, ViewEnds                   # a view's rules (`terminal_view`)


class Terminal:
    """The pane's pty and the pages that show it."""

    def __init__(self, sources: Sources, new_pty: Callable[[], Pty], clock: Clock, hub: PaneHub, log: Log,
                 on_visible: Callable[[bool], None] | None = None,
                 on_input: Callable[[bool], None] | None = None):
        """No pty and no page. `new_pty` makes one unopened pty per attach or launch; `on_visible` is told
        whether any page's window is visible (the launcher gives `Sessions.set_visible`); `on_input` is told of each
        press a page reports, and whether it was in the terminal (the launcher gives `Clients.returned`)."""
        self._sources, self._new_pty, self._clock = sources, new_pty, clock  # the outside world
        self._hub, self._log, self._on_visible = hub, log, on_visible        # fellow use cases
        self._on_input = on_input                                            # a person's return to the pane
        self._pages = Pages((DEFAULT_COLS, DEFAULT_ROWS))                    # the pages that show the pane
        self._size = PaneSize(self._pages, log, clock)                       # their size on its way to the pty
        self._ends = ViewEnds(hub, clock, self.attach)                       # what a view's end gives the pane back to
        self._run = PanePty(self._pages, log, clock, self._heard, self._ended)  # what the pane runs
        self._lock = asyncio.Lock()                                          # one close-and-open at a time
        self._rule = AttachRule(sources, clock, hub, self._pages, self._size, self._run, self._lock, self._close,
                                self._open_attach, self._show)
        self._session: str | None = None                                     # the row the pane speaks of
        self._keyed: Callable[[str, bytes], None] | None = None              # who keeps the instant of the last key
        self._note: str | None = None                                        # what the pane says beside the widget
        self._card: CardState | None = None                                  # what it says where it shows no pty
        self._beneath: tuple[CardState | None] | None = None                 # what `cover` lies over, where it does
        self.kept = KeptLines()                                              # lines that stay, by session: till a click
        self._launched: asyncio.Future | None = None                         # the running launch's end
        self._looks: list[Callable[[], None]] = []                           # told when what a look reads may change
        self._view_ends: list[Callable[[PtyKind], None]] = []                # told which view ended by itself
        self._view_lefts: list[Callable[[PtyKind], None]] = []               # told which view the person left
        self.cut = False                                                     # the last key typed there was a `CUTS` one
        self._renews: Callable[[Row], bool] = lambda row: False              # whether opening one begins it anew
        self._renew: Callable[[Row], None] = lambda row: None                # and what does that

    @property
    def owner(self) -> int | None:
        """The page that last took the person's input: it alone tells the pty its size and writes to it."""
        return self._pages.owner                                             # None until someone pressed something

    @property
    def attach_pid(self) -> int | None:
        """The pid of the pane's live attach client (`Pty.pid`), what tells it from another client of the same
        session; None with no live attach, or a stand-in pty that has no child process."""
        return getattr(self._run.pty, "pid", None) if self._run.live(PtyKind.ATTACH) else None  # a stand-in has none

    @property
    def kind(self) -> PtyKind | None:
        """What the pane's pty runs: an attach, a launch, or None when there is no pty."""
        return self._run.kind                                                # an ended child's pty still shows it

    @property
    def on_screen(self) -> bool:
        """True when a visible page reports its terminal on screen (`Pages.on_screen`): what «seen» asks. Read-only."""
        return self._pages.on_screen()                                       # some page shows it

    @property
    def pages(self) -> int:
        """How many pages are open."""
        return self._pages.count                                             # none: nobody shows it

    @property
    def visible(self) -> bool:
        """True when some page's window is visible."""
        return self._pages.any_visible()                                     # what the poll's speed asks

    @property
    def front(self) -> bool:
        """True when some page's window has the keyboard, as a session's own window reports."""
        return self._pages.any_front()                                       # the person is there

    def join(self, sink: PageSink) -> int:
        """A page opened its terminal socket: it receives the output from now on. Returns its number. The first
        page opens the attach that waited for one (by the attach rule's rest: no restart)."""
        page = self._pages.add(sink, self._run.gen)                          # owner, size, the current pty's number
        wanted = self._rule.waited()                                         # an attach that waited for a page
        waited = wanted is not None and self._run.pty is None                # and nothing took the pane meanwhile
        self._size.joined(page, waited, lambda: self.attach(wanted, explicit=False))  # said; opened
        self._run.show()                                                     # a terminal open before this page came
        self._tell_visible()                                                 # the poll's speed
        return page                                                          # to leave with

    async def leave(self, page: int) -> None:
        """A page closed its terminal socket: its reports end with it. After the last one the attached row is kept for
        the next page and the pty is closed, to its end even when the socket's task is cancelled."""
        self._pages.remove(page)                                             # its socket and its reports
        if not self._pages.count:                                            # the last page closed
            self._rule.keep_for_next_page()                                  # before any await
            self._size.cancel()                                              # a wait for its size withdrawn
            await asyncio.shield(asyncio.ensure_future(self._rule.close_for_no_page()))  # not cut short by a cancel
        self._tell_visible()                                                 # the poll's speed

    @property
    def size(self) -> tuple[int, int]:
        """The columns and rows of its pages."""
        return self._pages.size

    async def attach(self, row: Row | None, explicit: bool = False) -> None:
        """The selection moved to `row`, or stays there (`AttachRule.attach`); `explicit`: ↵, a click on the note."""
        if explicit and row is not None and pane_held.is_held(self._sources.of(row.key)):  # it may take a while to open
            return await self.attach_now(row)                                # so outside the lock
        await self._rule.attach(row, explicit)

    async def attach_now(self, row: Row) -> None:
        """A click on a row, the explicit open of a background row (`AttachRule.attach_now`)."""
        await self._rule.attach_now(row)

    async def launch(self, line: CommandLine, env: Mapping[str, str]) -> int | None:
        """A person's start: close the pty, run `line` with `env`, its source's variables, in a new pty, where its output,
        a trust dialog or an error stand as the CLI wrote them and a person answers, and return its exit code. Closed
        before it ended (another row was selected, the last page closed) it returns the code the hangup gave."""
        async with self._lock:                                               # one close-and-open at a time
            await self._close()                                              # whatever ran there
            self._rule.forget()                                              # the launch takes the pane
            done = self._launched = asyncio.get_running_loop().create_future()  # resolved by its end or a close
            await self._open(line, PtyKind.LAUNCH, None, env)                # raises when it cannot start
            self._show(None, f"starting a session in {line.cwd}")            # above the launch's own output
        return await done                                                    # outside the lock: a selection may close it

    async def open_view(self, line: CommandLine, kind: PtyKind, note: str, row: Row | None,
                        env: Mapping[str, str]) -> bool:
        """Open `line` in the pane, with `env`, its source's variables, as the view `kind` over `row`, the selection as
        listed (`usecases/terminal_view`): False, nothing touched, while a live launch holds the pane; else True once it
        is open, `note` beside it. Raises as the pty's open does (`OSError`: no such folder); nothing is open then."""
        async with self._lock:                                               # one close-and-open at a time
            if self._run.live(PtyKind.LAUNCH):                               # a person's start holds the pane
                return False                                                 # the caller says why
            await self._close()                                              # whatever ran there
            self._rule.forget()                                              # it takes the pane, as a launch does
            await self._open(line, kind, row, env)                           # raises when it cannot start
            self._show(None, note)                                           # beside its own screen
        return True                                                          # open: the person drives it

    def end_view_with(self, given: GivenBack) -> None:
        """At the end of the view open now, `given(over)` gives the pane back instead of the attach rule (`ViewEnds`)."""
        self._ends.use(self._run.gen, given)                                 # this pty's alone

    async def leave_view(self, kind: PtyKind, row: Row | None) -> bool:
        """The person leaves the view `kind`: its program is hung up and the pane goes back to `row`, the selection as
        listed, by the attach rule. False, and nothing touched, when no such view runs."""
        if not self._run.live(kind):                                         # it ended, or something else is shown
            return False                                                     # the caller says so
        await self.attach(row, explicit=False)                               # as after the view's own end
        return True                                                          # it is gone

    async def detach(self) -> None:
        """Close the pty, if any, and cancel a pending attach. The session keeps running."""
        async with self._lock:                                               # one close-and-open at a time
            await self._close(told=False)                                    # the attach client gets its hangup
            self._rule.forget()                                              # nothing waits for a page
            self._show(None, None)                                           # an empty pane

    def send_input(self, page: int, data: bytes) -> None:
        """WRITE PATH 1 — the person's bytes from a page's widget (keys, paste, mouse, the widget's replies).
        Dropped unless `page` is the owner, has acknowledged the current pty, and that pty's child runs; otherwise
        handed to `Pty.feed_pty` unchanged."""
        if not self._pages.may_write(page, self._run.gen) or not self._run.alive:  # not this page's turn
            return                                                           # dropped
        try:
            self._run.pty.feed_pty(data)                                     # the person's bytes, unchanged
        except PtyClosed:                                                    # the child ended a moment ago
            return                                                           # nothing was written
        if not data.startswith(b"\x1b"):                                     # no answer of the widget's, no pointer
            self.cut = data in CUTS                                          # what ends a program from its keys
        if self._keyed is not None and self._session is not None:
            self._keyed(self._session, data)                                 # when, never what

    def resize(self, page: int, cols: int, rows: int) -> None:
        """The size from a page's `resize` frame (`PaneSize.resize`): taken from the owner alone (from any page while
        none owns), told to a running child's pty and kept for the next one, every page then sent a `size` frame;
        refused otherwise (a zero-size container among them). Each frame is said in the log."""
        if self._size.resize(page, cols, rows, self._run.screen if self._run.alive else None):  # taken
            self._push()                                                     # the state says it too

    def report(self, page: int, kind: str, value: bool) -> None:
        """One of the reports a page sends, by its `model.state.REPORT_*` name: `input` (the person pressed a key or a
        pointer button; `value` is whether the focus was in the terminal): the page becomes the owner and
        `hub.touch(value)`; `visible`: `on_visible` is told whether any page is; `on_screen`: kept for
        `KeysFacts.on_screen`; `cut`: its grid was another one for an instant, and lost what stood there. After the two
        in the middle the `on_look` listeners are told. No byte of a report reaches the pty."""
        if not self._pages.has(page):                                        # a socket already gone
            return                                                           # nothing to change
        if kind == REPORT_INPUT:                                             # the person pressed something here
            self._pages.take_owner(page)                                     # this page now owns the size
            self._hub.touch(bool(value))                                     # the quiet period restarts
            if self._on_input is not None:                                   # wired by the launcher
                self._on_input(bool(value))                                  # a return to the pane, maybe
        elif kind == REPORT_VISIBLE:                                         # its window shown or hidden
            self._pages.set_visible(page, bool(value))                       # kept
            self._tell_visible()                                             # the poll's speed
            self._tell_look()                                                # a look may begin or end
        elif kind == REPORT_FRONT:                                           # its window has the keyboard, or not
            self._pages.set_front(page, bool(value))                         # kept
            self._tell_look()                                                # told as the others are
        elif kind == REPORT_ON_SCREEN:                                       # its terminal laid out in sight
            self._pages.set_on_screen(page, bool(value))                     # for `keys`
            self._tell_look()                                                # a look may begin or end
        elif kind == REPORT_CUT and self._run.alive and self._pages.owner in (None, page):  # of the size's page
            self._run.screen.repaint(*self._pages.size)                      # what it cut off is drawn again

    def look_again(self) -> None:
        """What a look reads changed elsewhere, in a session's own window: the `on_look` listeners are told."""
        self._tell_look()                                                    # as after a report

    def acknowledge(self, page: int, n: int) -> None:
        """A page cleared its widget for the pty numbered `n` (its `{type: ack, n}` frame): its bytes are for that pty
        from now on. An old number changes nothing that matters: the page writes only with the current one."""
        self._pages.acknowledge(page, n)                                     # kept for `send_input`
        self._run.acknowledged()                                             # the loader may have waited for it

    async def selected_row(self, row: Row | None) -> None:
        """Called after every poll of its list (`Sessions.on_selected`) with the selected row as listed, or None (none
        selected, not listed, the list unread): the attach rule runs again when `AttachRule.polled` says so."""
        if self._rule.polled(row):                                           # changed, or new
            await self.attach(row, explicit=False)                           # the rule again: never a restart

    def note(self, text: str | None) -> None:
        """Say something in the pane beside what the pty shows (`not started`, `several new sessions`)."""
        self._note = text                                                    # replaced whole
        self._push()                                                         # drawn by every page

    def keep_note(self, session: str, text: str, lasts: bool = True) -> None:
        """Say something of `session` beside its terminal until a person presses it away (`KeptLines.keep`)."""
        self.kept.keep(session, text, lasts)
        self._push()

    def drop_note(self, session: str, text: str | None = None) -> None:
        """No more of that; `text`: only when it is this one still."""
        if self.kept.drop(session, text):
            self._push()

    def use_kept(self, kept: KeptLines) -> None:
        """These lines, the same for every pane: a session may go out into a window of its own."""
        self.kept = kept

    def cover(self, sessions: tuple[str, ...], card: CardState) -> None:
        """`card` over whatever the pane shows of one of `sessions`; another session's pane is left alone."""
        if self._session not in sessions:
            return
        if self._beneath is None:                                            # the first of them
            self._beneath = (self._card,)
        self._card = card
        self._push()

    def uncover(self, card: CardState | None = None) -> bool:
        """What `cover` lay over is there again; nothing where the pane shows something else since. True: the pane says
        `card` still and opens nothing, so that nobody would ever take it away."""
        if self._beneath is not None:
            (self._card,), self._beneath = self._beneath, None
            self._push()
        return card is not None and self._card == card and self._run.pty is None

    def use_stops(self, stops: Stops) -> None:
        """Ask `stops` what is being stopped just now, and tell it what is opened (`usecases/stop_wins`)."""
        self._rule.stops = stops

    async def lets_go(self, key: str, all: bool) -> bool:
        """The session `key` is about to be stopped: the pane is not about to open it any more, does not go on opening
        it (its terminal has not drawn yet), nor, with `all`, holds it. Whether it did."""
        async with self._lock:                                               # after whatever was opening
            loads = self._card is not None and self._card["kind"] == pane.ATTACHING
            row = self._run.row if self._run.live(PtyKind.ATTACH) else None
            holds = row is not None and row.key == key and (all or loads)
            if not (holds or loads and self._rule.opens(key)):
                return False
            await self._rule.yields(key)
            return True

    async def shows_again(self, row: Row) -> None:
        """What is so of `row`, which the pane let go of for a stop, unless it shows something else by now."""
        if self._session == row.key and self._run.pty is None:
            await self.attach(row, explicit=False)

    def use_going(self, given: Callable[[str], CardState | None]) -> None:
        """Ask `given` what the place of a session says while it goes on with another account, and until its terminal
        there has drawn."""
        self._rule.going = given                                             # from the next attach on

    def retell(self) -> bool:
        """A click on the line beside the terminal. One that stays (`keep_note`) goes, and nothing else happens. Else
        the live attach is told its size again (a session attached in another terminal too is drawn for whichever client
        told its size last): the pty resized to one row fewer, then, `RETELL_GAP_S` later and only if it is
        still the same pty, to the size the pages hold then. Nothing is typed. False with no live attach."""
        if self._note is None and self._session in self.kept:                # it is what was pressed
            self.drop_note(self._session)
            return True
        pty = self._run.pty                                                  # the pty told now
        if not self._run.live(PtyKind.ATTACH):                               # no live attach
            return False                                                     # nothing to tell
        cols, rows = self._pages.size                                        # the size the pages hold
        self._size.tell(pty, cols, rows - 1 if rows > 1 else rows + 1)       # a size it did not have
        self._clock.call_later(RETELL_GAP_S, lambda: self._run.pty is pty and self._run.alive
                               and self._size.tell(pty, *self._pages.size))  # the size the pages hold then
        return True                                                          # told

    def put_card(self, card: CardState) -> None:
        """Show `card` (`model.pane.card`) where the pane shows no pty and speaks of no row (a launch not started)."""
        self._show(None, card=card)                                          # the card replaces any note

    def use_cards(self, given: Callable[..., CardState]) -> None:
        """Ask `given` (as `pane.card`) for the cards of nothing selected and of a selection not listed."""
        self._rule.cards = given                                             # from the next card on

    def use_unread(self, given: Callable[[str], bool]) -> None:
        """Ask `given` (`Sessions.unread`) whether a selected row that is not listed may be there all the same."""
        self._rule.unread = given                                            # from the next card on

    def use_apart(self, given: Callable[[str], bool]) -> None:
        """Ask `given` whether a session is shown in a window of its own: the pane then never attaches it."""
        self._rule.apart = given                                             # from the next selection on

    def use_keyed(self, given: Callable[[str, bytes], None]) -> None:
        """`given` is told of each write of a page into a session's terminal (`usecases/hands`)."""
        self._keyed = given

    def use_moving(self, given: Callable[[Row], bool]) -> None:
        """Ask `given` whether a session goes on with another account just now, however old the row in hand is: no pane
        attaches it meanwhile, which would start it again."""
        self._rule.moving = given                                            # from the next selection on

    def use_renewal(self, renews: Callable[[Row], bool], renew: Callable[[Row], None]) -> None:
        """Ask `renews` whether opening a session is to begin it anew (its CLI would open it empty): `renew` is then
        given it, and says in the pane how that ends."""
        self._renews, self._renew = renews, renew                            # from the next attach on

    def use_barred(self, given: Callable[[Row], Awaitable[str | None]]) -> None:
        """Ask `given` why a session is not to be opened just now: its conversation runs under another account."""
        self._rule.barred = given                                            # from the next attach on

    def beside(self, key: str, alone: bool = False) -> AsyncContextManager[None]:
        """HAIDES has another terminal open on the session `key` meanwhile (`AttachRule.beside`)."""
        return self._rule.beside(key, alone)

    async def let_go(self, row: Row) -> None:
        """A window of its own shows `row` from now on (`AttachRule.let_go`)."""
        await self._rule.let_go(row)

    def on_look(self, listener: Callable[[], None]) -> None:
        """Be told, with no argument, after each `visible` or `on_screen` report of a page and after each push of the
        pane: what a look reads (the pane as pushed, `on_screen`) may have changed (the launcher's «ready» marks)."""
        self._looks.append(listener)                                         # called in order

    def on_view_ended(self, listener: Callable[[PtyKind], None]) -> None:
        """Be told the kind of a view whose program ended by itself (the login: `Readiness.view_ended`)."""
        self._view_ends.append(listener)                                     # called in order

    def failure(self) -> str | None:
        """Why the view that has just ended did so with an error, in its words (`PanePty.failure`); None: in order."""
        return self._run.failure()

    def on_view_left(self, listener: Callable[[PtyKind], None]) -> None:
        """Be told the kind of a view that the person left while its program ran: by a press on a row, by Esc, for
        something else in the pane. Never for one that went with the last page, or with the app."""
        self._view_lefts.append(listener)                                    # called in order

    # ---- inside ---------------------------------------------------------------------------------------------------
    async def _open_attach(self, row: Row) -> None:
        """The one place where the pane is given a session: the terminal its source keeps open (`pane_held`), else the
        line of the row's source (`open_line`), run in the row's folder with that source's variables; the pty has taken
        no input yet. «Attaching…» stays over it until it is heard (`PanePty`), or `pane.loader_max` on the clock."""
        if self._renews(row):                                                # nothing of it is on the disk: never attached
            return self._renew(row)                                          # begun anew, and shown then
        source = self._sources.of(row.key)                                   # the CLI and the account it runs on
        try:
            if pane_held.is_held(source):                                    # open already: shown, never run again
                await pane_held.take(source, row, self._run)                 # every page told
            else:
                await self._open(source.open_line(own_row(row)), PtyKind.ATTACH, row, source.environment())  # its line
        except (OSError, ValueError) as error:                               # the folder is gone, no such program
            return self._show(row.key, card=pane_held.failed(source, error))  # in the app's words
        self._rule.given(row)                                                # as it runs now: for the next page
        if self._rule.stops is not None:
            self._rule.stops.opened(row.key)                                 # its waking may take a moment from here
        self._session, self._card = row.key, self._rule.loader(row.key)      # the loader is over it; a note stays
        self._push()                                                         # drawn by every page
        gen, most = self._run.gen, pane.loader_max(self._run.ran_s)          # this attach's pty
        self._clock.call_later(most, lambda: self._loaded(gen, False, most))  # silent so long
        if self._run.held:                                                   # after the loader: it may end it
            self._size.opened()                                              # the size it holds from now on
            self._run.show()                                                 # its modes, then its screen

    async def _open(self, line: CommandLine, kind: PtyKind, row: Row | None, env: Mapping[str, str]) -> None:
        """Run `line` with the variables `env` in a new pty, the pane's from now on (`PanePty.take`). Raises as the
        pty's own open does; nothing is then open."""
        pty, self.cut = self._new_pty(), False                               # not opened yet; nothing typed into it
        self._run.take(pty, kind, row)                                       # wired, current; every page told
        try:
            await pty.open(line.argv, line.cwd, env, *self._pages.size)      # no shell
        except BaseException:                                                # it did not start
            self._run.drop()                                                 # nothing runs
            raise                                                            # the caller says why
        cols, rows = self._size.opened()                                     # what it was given, kept as its size
        self._log.event("pty.open", argv=list(line.redacted()), cwd=line.cwd, cols=cols, rows=rows)

    async def _close(self, told: bool = True) -> None:
        """Close the pty (`PanePty.close`) and cancel a pending rest; older output, exits, rests and reads are dropped
        from now on. A start whose launch it ended reads its code; a view that ran is told as left (`told`)."""
        self._rule.withdraw()                                                # an attach waiting for its rest
        left = self._run.kind if told and self._run.alive and self._pages.count else None  # with no page nobody left it
        code = await self._run.close()                                       # hung up, or nothing was open
        for listener in list(self._view_lefts) if is_view(left) else ():     # in order
            listener(left)                                                   # which view it was
        if self._launched is not None and not self._launched.done():         # a launch closed before its end
            self._launched.set_result(code)                                  # its start reads it

    def _heard(self) -> None:
        """The current pty wrote something: its first bytes end the loader; nothing changes at the next ones."""
        self._loaded(self._run.gen, True)

    def _loaded(self, gen: int, given: bool, waited_s: float = 0.0) -> None:
        """The loader's one hook: for the current pty, the card `model.pane.after_attach` keeps, pushed
        only when it changed; nothing else changes (a note put meanwhile stays). An older pty's call changes nothing."""
        if self._beneath is not None:                                        # a cover stays; what is under it goes on
            if gen == self._run.gen:
                self._beneath = (pane.after_attach(self._beneath[0], given, waited_s),)
            return
        card = pane.after_attach(self._card, given, waited_s) if gen == self._run.gen else self._card  # the rule
        if card is not self._card:                                           # the loader went
            self._card = card                                                # the widget is shown
            self._push()                                                     # drawn by every page

    def _ended(self, code: int | None) -> None:
        """The current pty's child ended by itself: said in the pane, or handed to the launch waiting for it; a view's
        end gives the pane back (`ViewEnds.ended`)."""
        kind = self._run.kind                                                # what it was
        if kind == PtyKind.LAUNCH:                                           # a person's start
            if self._launched is not None and not self._launched.done():     # someone waits for it
                self._launched.set_result(code)                              # the start goes on
            return self._push()                                              # the output stays on screen
        if is_view(kind):                                                    # the person left a view
            self._ends.ended(self._run.gen, self._run.row, lambda: self._run.gen)  # given back at the next turn
            for told in list(self._view_ends):                               # in order
                told(kind)                                                   # which view it was
            return self._push()                                              # ended
        self._rule.ended(self._session)                                      # the attach ended

    def _tell_visible(self) -> None:
        """Tell the poll whether any page's window is visible."""
        if self._on_visible is not None:                                     # wired by the launcher
            self._on_visible(self._pages.any_visible())                      # no page: hidden

    def _show(self, session: str | None, note: str | None = None, card: CardState | None = None) -> None:
        """The pane speaks of `session`, saying `note` beside a pty, or `card` where it shows none; pushed."""
        self._session, self._note, self._card, self._beneath = session, note, card, None  # what the pane says
        self._push()                                                         # drawn by every page

    def _tell_look(self) -> None:
        """Tell every `on_look` listener that what a look reads may have changed; a line on the screen is seen."""
        if self._note is None and self.on_screen:
            self.kept.seen(self._session)
        for told in list(self._looks):                                       # in order
            told()                                                           # it reads what it needs

    def _push(self) -> None:
        """Put the `terminal` part of the tree; then the `on_look` listeners are told."""
        kind = self._run.kind.value if self._run.kind is not None else None  # what runs
        cols, rows = self._pages.size                                        # the pty's size
        stays = self.kept.get(self._session) if self._note is None else None  # what the pane itself says comes first
        said, click = (f"{stays} {PUT_AWAY}", "redraw") if stays else (self._note, click_of(self._note))
        self._hub.put("terminal", TerminalState(kind=kind, session=self._session, alive=self._run.alive,
                                                exit_code=self._run.code, cols=cols, rows=rows, note=said,
                                                card=self._card, note_click=click))
        self._tell_look()                                                    # the pane may be a live attach now
