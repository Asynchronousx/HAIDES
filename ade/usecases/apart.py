"""The sessions shown in windows of their own: one pane for each, over a view of its own (`usecases/apart_hub`).

A session is in one place at a time. `out` first says so, then has the main pane let go of it and waits for that close,
and only then gives it to the pane of its own window; `back` does the same the other way. All of it runs under one lock,
so that two presses, a read of the list and a window that dies never cross. The main pane asks `is_out` before it
attaches anything, so nothing selects a session into two places.

The windows themselves are the shell's: it hears, at each change, which sessions are out and what each is called, and
opens, names and closes its windows by that (`adapters/parent_link`). Its person closing such a window puts the session
in the history, as Hide does (`put_away`); one that cannot be hidden is in the list again. A session comes back at once
when the shell says that its window is gone, `GONE_S` after its page's last socket went, and when its window never came
at all (`OPENS_S`). One that does not run goes out too, and is started there once its window's page is there
(`usecases/apart_start`), never in the main window first.
With no such shell there are no windows, and `out` is refused in words.
"""
from __future__ import annotations

import asyncio                                                               # one change at a time
from dataclasses import dataclass                                            # one that is out
from typing import Awaitable, Callable, Protocol                             # who hides, makes a pane; the window's process

from ade.adapters.clock import Clock, Timer                                  # a page that does not come back
from ade.adapters.log import Log                                             # each way, said
from ade.model.apart import Place, after_read, runs                          # the rules
from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # a window's title
from ade.model.source import source_of                                       # whose session it is
from ade.model.state import ApartState                                       # the pushed part
from ade.usecases.apart_hub import OwnView                                   # what a pane of its own stands in
from ade.usecases.apart_start import ApartStart, waiting                     # one that does not run; who cannot go out
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.terminal import Terminal                                   # a pane
from ade.usecases.view import ViewHub                                        # the pushed tree

GONE_S = 10.0                                                                # a page with no socket for so long is gone
OPENS_S = 30.0                                                               # a new window's page comes within this
NO_WINDOW = "a session gets a window of its own in the HAIDES window, not in a browser"  # no shell started this
NOT_OUT = "it is not in a window of its own"                                 # nothing to bring back


class Windows(Protocol):
    """The process that makes the windows, as `adapters/parent_link.ParentLink` tells it."""

    def say_apart(self, out: list[dict[str, str | int]]) -> None:
        """Every window there is to be now, each with its `id`, its `title` and perhaps its `width` and
        `height`."""

    def say_raise(self, id: str) -> None:
        """Bring the window `id` to the front; an empty one is the main window's."""


@dataclass
class _Own:
    """One session that is out: its window's id (the key it went out with, whatever it is called later), where it is,
    its pane, the view that stands in for the shared one, its title, the size it
    was asked for, the wait for a page that is not there, whether its person closed it, so that it is being hidden, and
    whether one that went out asleep was started."""
    id: str
    place: Place
    pane: Terminal
    view: OwnView
    title: str
    size: tuple[int, int] | None = None
    wait: Timer | None = None
    leaving: bool = False
    # it goes on with another account just now: its key, then that of the row it will be
    moves: str | None = None
    started: bool = False


class Apart:
    """Which sessions are out, and their panes."""

    def __init__(self, hub: ViewHub, sessions: Sessions, main: Terminal, clock: Clock, log: Log,
                 make: Callable[[OwnView, Callable[[bool], None]], Terminal], windows: Windows | None):
        """None is out. `make` makes a pane over a view of its own, which tells its second argument when a page joins,
        leaves, is shown or hidden; `windows` None: no windows here."""
        self._hub, self._sessions, self._main = hub, sessions, main          # the main window's
        self._clock, self._log, self._make, self._windows = clock, log, make, windows  # the outside world
        self._out: dict[str, _Own] = {}                                      # row key → its window's
        self._told: list[dict[str, str | int]] = []                          # what the shell heard last
        self._lock = asyncio.Lock()                                          # one change at a time
        self._tasks: set[asyncio.Task] = set()                               # what a line or a timer began
        self._hide: Callable[[Row], Awaitable[object]] | None = None         # Hide, once there is one
        self._start: ApartStart | None = None                                # who starts one that sleeps, once given
        self._keyed: Callable[[str, bytes], None] | None = None              # who keeps the instant of the last key
        self.on_visible: Callable[[], None] = lambda: None                   # told when `visible` may have changed
        main.use_apart(self.is_out)                                          # the main pane never attaches one of these
        sessions.on_read(self._read)                                         # gone, stopped, renamed, carried

    def use_hide(self, hide: Callable[[Row], Awaitable[object]]) -> None:
        """What takes a session out of the list into the history (`usecases/hiding.Hiding.hide`)."""
        self._hide = hide                                                    # for a window its person closes

    def use_start(self, start: ApartStart) -> None:
        """Who says which session can go out, and starts one that does not run."""
        self._start = start
        start.use_apart(self.is_out)                                         # never woken in the main window too

    def use_keyed(self, given: Callable[[str, bytes], None]) -> None:
        """Every pane that is made from now on tells `given` when the person types (`Terminal.use_keyed`)."""
        self._keyed = given

    def is_out(self, key: str) -> bool:
        """Whether the session `key` is in a window of its own: one started there too, whose new row the main window
        hears of before this has followed it (`_read`)."""
        if key in self._out or any(own.moves == key for own in self._out.values()):  # or where one goes on just now
            return True
        waits = {own.place.session_id for own in self._out.values() if own.place.waits}  # being started
        return bool(waits) and any(r.key == key and r.session_id in waits for r in self._sessions.shown_rows())

    def key_of(self, id: str) -> str | None:
        """The key of the session in the window `id`, or None when there is no such window."""
        return next((key for key, own in self._out.items() if own.id == id), None)  # as it is now

    def size_of(self, key: str) -> tuple[int, int] | None:
        """The size the window of the session `key` was asked for; None: none was, or it has no window."""
        return None if key not in self._out else self._out[key].size

    def pane(self, key: str) -> Terminal | None:
        """The pane of the session `key`'s own window, or None when it is not out."""
        return self._out[key].pane if key in self._out else None             # as it is now

    def panes(self) -> tuple[Terminal, ...]:
        """Every one there is."""
        return tuple(own.pane for own in self._out.values() if own.pane is not None)

    def view(self, key: str) -> OwnView | None:
        """The view its window stands in, or None when it is not out."""
        return self._out[key].view if key in self._out else None             # as it is now

    @property
    def visible(self) -> bool:
        """True when some window of a session's own is visible: the list is then read at the quick pace."""
        return any(own.pane.visible for own in self._out.values())           # as their pages report

    def looked(self) -> frozenset[str]:
        """The sessions a person can see now in windows of their own: attached, on a screen (what «seen» asks)."""
        return frozenset(key for key, own in self._out.items() if own.view.terminal is not None and own.pane.on_screen
                         and own.view.terminal["kind"] == "attach" and own.view.terminal["alive"])  # never a card

    async def out(self, row: Row, again: bool = False, size: tuple[int, int] | None = None) -> None:
        """Show `row` in a window of its own; one that is out already has its window brought to the front, or, with
        `again`, is attached there again (its attach ended). `size`: a new window's, in pixels.
        Refused in words (`RuntimeError`, `ValueError`)."""
        if self._windows is None:                                            # a browser's page
            raise RuntimeError(NO_WINDOW)                                    # said
        async with self._lock:                                               # one change at a time
            own = self._out.get(row.key)                                     # out already?
            if own is None:                                                  # it is in the main window
                return await self._leave_main(row, size)                     # refused, or on its way
            if not again:                                                    # its window is somewhere
                return self._windows.say_raise(own.id)                       # to the front
        if own.place.waits:                                                  # it never ran there
            return self._soon(self._begin(own))                              # started again, as at first
        await own.pane.attach(row, explicit=True)                            # outside the lock: it may take long

    async def refused(self, row: Row) -> str | None:
        """Why `row` cannot be shown in a window of its own, in words, or None: it can, or it is out. Said in the log,
        with no name."""
        if self._windows is None:                                            # a browser's page
            return NO_WINDOW
        why = None if self.is_out(row.key) or self._start is None else await self._start.refusal(row)
        if why is None:                                                      # nothing against it
            return None
        self._log.event("apart.refused", session=row.key, reason=why[0])     # one line
        return why[1]

    def goes(self, key: str, to: str | None = None) -> None:
        """The session `key` is going on with another account (`usecases/carry`), as the row `to` once that is known:
        what the lists say of it meanwhile moves its window nowhere, and no other pane takes that row."""
        if key in self._out:
            self._out[key].moves = to or key

    async def went(self, key: str, row: Row | None) -> bool:
        """It goes on as `row`, or, with None, as it was: its window shows that one. False: it has none (any more)."""
        async with self._lock:
            own = self._out.get(key)
            if own is None:
                return False
            own.moves = None                                                 # the lists say where it is again
            if row is not None:
                self._rekeyed(own, Place(row.key, row.session_id))
                own.title = shown_name(row)
                await own.pane.attach(row, explicit=True)                    # it runs: under the same card
            self._tell()                                                     # its name there; what it shows is pushed
            return True

    def raise_main(self) -> None:
        """Bring the main window to the front: something of a session's own window opened there."""
        if self._windows is not None:                                        # a shell has it
            self._windows.say_raise("")                                      # the one with no id

    async def back(self, key: str) -> None:
        """The session `key` is shown in the main window again. Refused in words when it is not out."""
        async with self._lock:                                               # one change at a time
            if key not in self._out:                                         # nothing to bring back
                raise ValueError(NOT_OUT)                                    # said
            await self._return(key, "asked")

    def closed(self, id: str) -> None:
        """The shell's word that the window `id` is gone, or could not be opened: nobody asked for that."""
        self._soon(self._gone(self._own(id), "its window is gone"))          # back at once

    def put_away(self, id: str) -> None:
        """The shell's word that its person closed the window `id`: its session goes to the history."""
        self._soon(self._put_away(self._own(id)))                            # the stop may take a while

    async def let_go(self, source: str) -> None:
        """The account `source` leaves the app: its sessions come back first."""
        async with self._lock:                                               # one change at a time
            for key in [key for key in self._out if source_of(key) == source]:  # each of its own
                await self._return(key, "its account left")

    async def end(self) -> None:
        """The backend ends: every pane lets go. The windows go with the process that started this one."""
        async with self._lock:                                               # after what is under way
            for own in self._out.values():                                   # each window's
                self._still(own)                                             # no wait any more
                await own.pane.detach()                                      # the session runs on

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _own(self, id: str) -> _Own | None:
        """What is known of the window `id`; None: its session is back already."""
        return next((own for own in self._out.values() if own.id == id), None)  # by the window, not by the row

    async def _put_away(self, own: _Own | None) -> None:
        """Hide the session of a window that its person closed, out of the lock: the read of the list after it takes the
        session off this one (`_read`). It is out until then, so that the main pane attaches nothing that ends. One that
        cannot be hidden is in the list again, running."""
        async with self._lock:                                               # after what is under way
            if own is None or self._out.get(own.place.key) is not own:       # back meanwhile
                return                                                       # nothing to do
            own.leaving = True                                               # its page is waited for no more
            self._still(own)                                                 # nor from before
            self._tell()                                                     # no window for it any more
        why = "hidden"                                                       # as it should end
        try:
            row = next((r for r in self._sessions.shown_rows() if r.key == own.place.key), None)  # as listed now
            if self._hide is None or row is None:                            # nobody hides, or it left by itself
                why = "nothing to hide"
            else:
                await self._hide(row)                                        # marked, stopped, read
        except Exception as error:                                           # refused, or its CLI did not stop it
            why = f"not hidden: {type(error).__name__}"                      # said in the log, never its words
        await self._gone(own, why)                                           # in the list, unless a read took it off

    async def _leave_main(self, row: Row, size: tuple[int, int] | None) -> None:
        """Out of the main window (under the lock): said first, so that nothing attaches it there again; then the main
        pane's close, waited for; then its own pane, which attaches when its window's page is there."""
        row = next((one for one in self._sessions.shown_rows() if one.key == row.key), row)  # as it is after the wait
        refused = await self.refused(row)                                    # open elsewhere, on its way, no folder
        if refused is not None:                                              # said in words
            raise ValueError(refused)
        view = OwnView(self._hub, self._clock, row.key, self._push)          # always over this one
        place = Place(row.key, row.session_id, waits=not runs(row))          # one that sleeps is started there
        own = _Own(row.key, place, None, view, shown_name(row), size)        # its pane follows
        own.pane = self._make(view, lambda shown: self._pages(own))          # with no page yet
        if self._keyed is not None:
            own.pane.use_keyed(self._keyed)                                  # when a key is pressed there
        self._out[row.key] = own                                             # from here on it is out
        try:
            await self._main.let_go(row)                                     # closed there, before anything opens here
            if place.waits:                                                  # started once its page is there
                own.pane.put_card(waiting())                                 # «Attaching…» until then
            else:
                await own.pane.attach(row, explicit=False)                   # its card, until its page is there
        except BaseException:                                                # nothing half done
            del self._out[row.key]                                           # in the main window, as before
            raise                                                            # said by whoever asked
        own.pane.on_look(self._looks)                                        # what a look reads there
        own.wait = self._clock.call_later(OPENS_S, lambda: self._missed(own))  # its window may never come
        self._log.event("apart.out", session=row.key)                        # said
        self._tell()                                                         # the shell opens it

    async def _return(self, key: str, why: str) -> None:
        """Back to the main window (under the lock): its own pane lets go first, then the main one may have it: at once
        where the row is still selected, else when somebody selects it."""
        own = self._out[key]                                                 # its window's
        self._still(own)                                                     # no wait any more
        await own.pane.detach()                                              # closed there, before anything opens here
        own.view.key = None                                                  # that pane is over no session from now on
        del self._out[key]                                                   # from here on the main pane may
        self._log.event("apart.back", session=key, reason=why)               # said
        self._tell()                                                         # the shell closes its window
        self.on_visible()                                                    # one window fewer
        if self._hub.view.selected == key:                                   # the main window shows its place
            await self._main_again(key)                                      # and now the session

    async def _main_again(self, key: str) -> None:
        """The main pane takes the selected row `key` by its own rule: never a restart; a row that is gone is said."""
        row = next((r for r in self._sessions.shown_rows() if r.key == key), None)  # as listed now
        if row is not None:                                                  # there
            return await self._main.attach(row, explicit=False)              # the attach rule
        await self._main.detach()                                            # the card that said where it was goes
        await self._main.selected_row(None)                                  # the words of a row that is not listed

    async def _read(self, _selected: object) -> None:
        """After every read of the list: each session that is out is where the read says (`model.apart.after_read`)."""
        if not self._out:                                                    # nobody is
            return                                                           # nothing to look at
        async with self._lock:                                               # one change at a time
            rows = self._sessions.shown_rows()                               # none hidden, those asleep among them
            for key, own in list(self._out.items()):                         # each is asked for once
                if own.moves is not None:                                    # it goes on elsewhere: told by who moves it
                    continue
                place = after_read(own.place, rows, self._sessions.unread(key))  # the rule
                if place is None:                                            # hidden, stopped, forgotten
                    await self._return(key, "nothing runs there")
                else:                                                        # where it was, or under another key
                    await self._stays(own, place, next((r for r in rows if r.key == place.key), None))
            self._tell()                                                     # a new name, a new key

    async def _stays(self, own: _Own, place: Place, row: Row | None) -> None:
        """One that is still out, as read: carried to its new key, its title as it is now, its pane told of the row."""
        moved, own.place = place.key != own.place.key, place                 # kept
        if moved:                                                            # its commands name the row it is now
            self._rekeyed(own, place)
        if row is not None:                                                  # listed
            own.title = shown_name(row)                                      # as the list says it
        if place.waits:                                                      # its start says how it goes
            return                                                           # no attach rule over that
        await (own.pane.attach(row, explicit=False) if moved else own.pane.selected_row(row))  # the attach rule

    def _rekeyed(self, own: _Own, place: Place) -> None:
        """The window of `own` is that of `place`: its commands name the row it is now."""
        own.place = place
        self._out = {place.key if one is own else key: one for key, one in self._out.items()}  # in the same order
        own.view.key = place.key

    def _pages(self, own: _Own) -> None:
        """A page of that window joined or left, was shown or hidden: with none left it has `GONE_S` to come back (a
        reload, a lost connection)."""
        if own.pane is not None and self._out.get(own.place.key) is own and not own.leaving:  # still out
            self._still(own)                                                 # whatever was waited for
            if own.pane.pages and own.place.waits and not own.started:       # it went out asleep, and is there now
                own.started = True                                           # at its first page alone
                self._soon(self._begin(own))
            if not own.pane.pages:                                           # its last socket is gone
                own.wait = self._clock.call_later(GONE_S, lambda: self._missed(own))
        self.on_visible()                                                    # the poll's speed

    async def _begin(self, own: _Own) -> None:
        """Start the session of `own`, which does not run, in its window: outside the lock, for it may take long."""
        row = next((r for r in self._sessions.shown_rows() if r.key == own.place.key), None)  # as listed now
        if self._start is not None and row is not None and self._out.get(own.place.key) is own:  # still out
            await self._start.start(row, own.view, own.pane)

    def _still(self, own: _Own) -> None:
        """Nothing is waited for any more."""
        if own.wait is not None:                                             # a wait runs
            own.wait.cancel()
            own.wait = None                                                  # none

    def _missed(self, own: _Own) -> None:
        """No page came in time: its session comes back."""
        self._soon(self._gone(own, "no page"))                               # unless one came meanwhile

    async def _gone(self, own: _Own | None, why: str) -> None:
        """Its window is gone: back, unless it came back meanwhile, or that wait is an older window's."""
        async with self._lock:                                               # one change at a time
            if own is None or self._out.get(own.place.key) is not own or (why == "no page" and own.pane.pages):
                return                                                       # nothing to do
            await self._return(own.place.key, why)

    def _soon(self, work) -> None:
        """Run `work` in a task of its own, kept until it ends."""
        task = asyncio.get_running_loop().create_task(work)                  # a line or a timer cannot wait
        self._tasks.add(task)                                                # not collected mid-way
        task.add_done_callback(self._tasks.discard)                          # forgotten once it ended

    def _looks(self) -> None:
        """A page of such a window reported something, or its pane changed: pushed, and what a look reads is told."""
        self._push()                                                         # which window has the keyboard
        self._main.look_again()                                              # «seen» and «ready» ask again

    def _push(self) -> None:
        """Put the `apart` part of the tree: the sessions that are out, in the order they went."""
        self._hub.put("apart", [ApartState(id=own.id, key=key, terminal=own.view.terminal, front=own.pane.front)
                                for key, own in self._out.items() if own.view.terminal is not None])  # once it speaks

    def _tell(self) -> None:
        """The pages and the shell hear who is out, and what each is called; the shell only when it is something new."""
        self._push()                                                         # every page
        now = [{"id": own.id, "title": own.title, **dict(zip(("width", "height"), own.size or ()))}
               for own in self._out.values() if not own.leaving]             # in the same order
        if self._windows is not None and now != self._told:                  # something new
            self._told = now                                                 # said once
            self._windows.say_apart(now)                                     # it opens, names and closes by this
