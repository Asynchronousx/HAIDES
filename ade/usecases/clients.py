"""The other attach clients of the pane's live attach.

A background session is drawn for whichever attached terminal told its size last: with `claude attach` of the same
session running in another terminal too, the pane shows a small picture in a corner until it tells its size again
(measured on 20 Nov 2026). For the attached row only, the process list is asked when the attach opens, then every
`ASK_EVERY_S` while that attach is open, and the timer stops with it. While another client exists the pane's note
says so (`NOTE_ALSO_ATTACHED`; a click on it sends `redraw`), and the size is told again (`Terminal.retell`) when the
person comes back to the pane: an input in the terminal after `RETURN_AFTER_S` without one, or a page's window turning
visible. With no other client nothing is said and nothing is re-told by itself. A process list that could not be read
whole is not «no other client»: what was said, and what a return does, stay as they were.

Not seen (a known limit): a client that is not a `claude attach` process (agent view), or one attached by a part of a
name; `redraw` still works. Nor one that could be of another account's session of the same short id or name
(`model.clients.ambiguous`): nothing is said rather than a thing that may be wrong. A session that the pane does not
show by such a line has no client: it is neither asked about nor taken for another account's. Without an adapter
(`launcher.Adapters.clients` None) nothing is asked.
"""
from __future__ import annotations

import asyncio                                                               # the first ask, as a task
from typing import Callable, Iterable                                        # who gives the sessions listed

from ade.adapters.attach_clients import AttachClients                        # the process list, read
from ade.adapters.clock import Clock, Timer                                  # the ask's timer; the instant of a return
from ade.model.clients import ambiguous                                      # whose client it is, when it can be told
from ade.model.row import Row                                                # a session
from ade.model.state import State                                            # a pushed tree
from ade.usecases.terminal import Terminal                                   # the pane: its attach, its note, retell
from ade.usecases.terminal_types import NOTE_ALSO_ATTACHED                   # the note, and what its click does
from ade.usecases.view import ViewHub                                        # every push; the rows as listed

ASK_EVERY_S = 10.0                                                           # while the attach is open
RETURN_AFTER_S = 5.0                                                         # an input after this long is a return


class Clients:
    """Follows the pane's live attach, asks who else attaches, says it, and tells the size again on a return."""

    def __init__(self, adapter: AttachClients | None, terminal: Terminal, hub: ViewHub, clock: Clock,
                 listed: Callable[[], Iterable[Row]] = tuple, by_line: Callable[[str], bool] = lambda key: True):
        """Nothing is asked until an attach opens; with no adapter, never. `listed` gives every session listed now, of
        every account and the app's own or not (`Sessions.rows`); left out: none but the pane's. `by_line` says whether
        the session of a key is shown by an attach line (`Sources.by_line`); left out: every one is."""
        self._adapter, self._terminal, self._hub, self._clock = adapter, terminal, hub, clock  # collaborators
        self._listed, self._by_line = listed, by_line                        # asked at each ask
        self._attach: tuple[str, int | None] | None = None                   # (row key, client pid) followed now
        self._timer: Timer | None = None                                     # the ask, every ASK_EVERY_S
        self._other = False                                                  # another client at the last ask
        self._last_input: float | None = None                                # the last input in the terminal
        self._visible = False                                                # some page's window was visible
        if adapter is not None:                                              # detection is on
            hub.subscribe(self._seen)                                        # every push: is an attach live?

    def returned(self, in_terminal: bool) -> None:
        """A page reported a press (`Terminal`'s `on_input`): in the terminal after `RETURN_AFTER_S` without one, the
        person comes back to the pane; while another client exists, the size is told again."""
        now = self._clock.monotonic()                                        # the instant of the press
        back = in_terminal and (self._last_input is None or now - self._last_input >= RETURN_AFTER_S)  # a return
        if in_terminal:                                                      # the terminal's own presses
            self._last_input = now                                           # the gap starts again
        if back and self._other:                                             # drawn for the other client, maybe
            self._terminal.retell()                                          # told again

    def visible(self, shown: bool) -> None:
        """Whether any page's window is visible (chained with `Sessions.set_visible`): turning visible is a return."""
        back, self._visible = shown and not self._visible, shown             # hidden before, shown now
        if back and self._other:                                             # another client exists
            self._terminal.retell()                                          # told again

    def _seen(self, state: State) -> None:
        """Every push: follow the pane's live attach. One that opens is asked at once and on the timer; the timer
        stops with it. Nothing is put in the tree from here (a put inside a push would reach the pages out of order)."""
        pane = state["terminal"]                                             # as pushed
        live = pane["kind"] == "attach" and pane["alive"] and pane["session"] is not None  # an attach, running
        attach = (pane["session"], self._terminal.attach_pid) if live else None  # which one
        if attach == self._attach:                                           # the same as before
            return                                                           # nothing to change
        if self._timer is not None:                                          # the last attach's timer
            self._timer.cancel()                                             # stopped with it
        self._attach, self._timer, self._other = attach, None, False         # the new one, nothing seen yet
        if attach is not None:                                               # an attach opened
            self._timer = self._clock.every(ASK_EVERY_S, self._ask)          # then every ten seconds
            asyncio.ensure_future(self._ask())                               # asked at once, outside this push

    async def _ask(self) -> None:
        """Ask who else attaches to the followed row; say it in the note while it lasts, and take back what was said
        when nobody else does, or when another account now lists a session that such a client could be of. An answer for
        an attach that changed meanwhile is dropped; «not known» changes nothing."""
        attach = self._attach                                                # the attach asked about
        row = next((r for r in self._hub.state()["rows"] if attach and r["key"] == attach[0]), None)  # as listed
        if row is None or not row["id"] or self._adapter is None or not self._by_line(row["key"]):  # gone, or none
            return                                                           # nothing to ask
        there = [one for one in self._listed() if self._by_line(one.key)]    # all that an attach line could open
        unsure = ambiguous(row["key"], row["id"], row["name"], there)        # whose it would be
        pids = [] if unsure else await self._adapter.others(row["id"], row["name"], attach[1])  # None: not known
        if attach != self._attach or pids is None:                           # the pane moved meanwhile, or nobody knows
            return                                                           # dropped: as at the last ask
        self._other = bool(pids)                                             # what a return does now
        note = self._hub.state()["terminal"]["note"]                         # what the pane says now
        if pids and note is None:                                            # nothing else is said there
            self._terminal.note(NOTE_ALSO_ATTACHED)                          # said
        elif not pids and note == NOTE_ALSO_ATTACHED:                        # nobody else any more
            self._terminal.note(None)                                        # taken back
