"""Holds the one view state, applies transitions, pushes the whole tree to every open page.

The hub owns two parts of the tree itself, the view and who is driving; every other part is put here by the use
case that owns it (`put`), so the hub imports none of them. The tree is never changed in place: every change
builds a new one, and a change that draws nothing new pushes nothing (a poll that finds the same rows is silent).
"""
from __future__ import annotations

from dataclasses import replace                                              # a view with its tab set
from typing import Callable                                                  # transitions and listeners

from ade.adapters.clock import Clock                                         # the instant of a press
from ade.adapters.log import Log                                             # events
from ade.adapters.settings_store import SettingsStore                        # the layout kept across starts
from ade.model.driving import Driving, touch                                 # who may act; a press
from ade.model.keymap_hosts import PASTES                                    # what pastes in a session's terminal
from ade.model.path_form import LINUX                                        # the system served until another is named
from ade.model.state import DrivingState, State, driving_state, empty_state  # the pushed tree
from ade.model.view_state import view_state                                  # the view as JSON
from ade.model.view import (Tab, View, alone, from_layout, select, to_layout,  # the shared view, kept across starts
                            unmarked)                                        # the two starts' transitions

Push = Callable[[State], None]                                               # one open page's listener
PARTS = ("rows", "rows_problem", "need_you", "waited", "events", "terminal", "settings", "keys", "window_keys",
         "extensions", "panels.diff", "panels.files", "panels.artifacts", "panels.strip", "panels.folders",
         "panels.file", "panels.cover", "panels.pending", "search", "shell", "shell_tab",
         "closing", "apart", "host", "paste_keys", "sources", "groups", "first_offer",
         "lead", "sign_in")                                                  # what `put` may replace


class ViewHub:
    """One per backend. Every change ends in one push of the whole tree to every page."""

    def __init__(self, clock: Clock, store: SettingsStore, log: Log):
        """A fresh start: the home view, nobody driving, the empty tree, no page."""
        self._clock, self._store, self._log = clock, store, log              # the instant; the layout; events
        self._view, self._driving = View(), Driving()                        # the two parts the hub owns
        self._state: State = empty_state()                                   # the tree as last built
        self._pages: dict[int, Push] = {}                                    # open pages by number
        self._next_page = 1                                                  # the next page's number
        self._pushed = 0                                                     # how many trees were pushed so far
        self._host = LINUX                                                   # whose paths and keys these are

    @property
    def host(self) -> str:
        """The system whose paths and keys this backend serves (`model.path_form`): every use case asks it here."""
        return self._host                                                    # one of the three names

    def use_host(self, host: str) -> None:
        """Serve `host`'s paths and keys from now on (the launcher's, once, before anything is restored or read). The
        tree names it to the page (`host`), and the keys that paste there, only where it is not the first system: there
        the tree is what it was."""
        self._host = host                                                    # asked at each use
        if host != LINUX:                                                    # another way to write a path, or a chord
            self.put("host", host)                                           # the page reads its events by it
        if PASTES[host]:                                                     # keys its own terminals paste at
            self.put("paste_keys", list(PASTES[host]))                       # so does a session's

    @property
    def view(self) -> View:
        """The shared view, as it is now."""
        return self._view                                                    # read by handlers and the terminal

    @property
    def driving(self) -> Driving:
        """Who may act, as it is now."""
        return self._driving                                                 # read by the table and the terminal

    def state(self) -> State:
        """The whole tree, as last pushed (the `state` command's answer, and a new page's first frame)."""
        return self._state                                                   # one tree for every reader

    @property
    def pushed(self) -> int:
        """The number of the tree as last pushed: each has the next one. The answer of a page's command names the one it was
        given at, so that the page knows when it has drawn what the command did (`api/server`)."""
        return self._pushed                                                  # 0: none yet

    def restore(self, start: str = "as_left") -> None:
        """At start, as the setting `start` («Open on», `model.settings.START`) says: `as_left`, the view that was left
        (`model.view.from_layout(store.load_layout())`); `start_screen`, that layout with nothing selected, on the
        Session tab, the centre shown (the start card), the row that was selected kept as the last one; `session_alone`,
        the session alone over the same frame (`model.view.alone`: nothing selected, no wing shown, the wings that
        were shown in the fold's memory, marked as the start's; the widths, the sections, the branch's toggle and the
        same last row kept). The two modes that select nothing first leave the selected session (`select(…, None)`),
        so that its centre is kept for its next pick; the two that hide nothing clear a start's mark the layout holds
        (`model.view.unmarked`). Each keeps the agent view's place as the layout holds it (its row drawn, the view
        never opened by a start) and every session's centre kept."""
        left = from_layout(self._store.load_layout(), self._host)            # what was left
        if start == "start_screen":                                          # the start card over the layout left
            left = unmarked(replace(select(left, None), tab=Tab.SESSION, centre=True))  # nothing selected, the card
        elif start == "as_left":                                             # as it was left
            left = unmarked(left)                                            # a start's mark of an older run cleared
        else:                                                                # the session alone
            left = alone(select(left, None))                                 # the frame kept, nothing shown
        self._view = left                                                    # the view this start opens with
        self._driving = Driving()                                            # off at every start, never read from a file
        self._set({"view": view_state(self._view), "driving": self._driving_now()})  # both parts, one push

    def apply(self, change: Callable[[View], View]) -> View:
        """Apply one transition of `model.view` to the shared view, keep the layout
        (`store.save_layout(model.view.to_layout(view))`), rebuild the tree's `view` and push.

        A layout that cannot be written is logged: the view still changes, only the next start would not see it."""
        self._view = change(self._view)                                      # a pure transition: a new view
        try:
            self._store.save_layout(to_layout(self._view))                   # kept across starts
        except (OSError, ValueError, TypeError) as error:                    # a full disk, a refused value
            self._log.event("layout.unsaved", error=f"{type(error).__name__}: {error}")  # said, not hidden
        self._set({"view": view_state(self._view)})                          # pushed when it changed
        return self._view                                                    # for the caller

    def drive(self, change: Callable[[Driving], Driving]) -> Driving:
        """Apply one transition of `model.driving`, rebuild the tree's `driving` (`model.state.driving_state`)
        and push. Nothing of it is ever stored."""
        self._driving = change(self._driving)                                # a pure transition
        self._set({"driving": self._driving_now()})                          # pushed when what is drawn changed
        return self._driving                                                 # for the caller

    def put(self, part: str, value: object) -> None:
        """Replace one part of the tree (a name of `PARTS`; a dotted one reaches into `panels`) with a value of
        that part's shape in `model.state`, and push. A part that is not in `PARTS` is a mistake of the build."""
        if part not in PARTS:                                                # `view` and `driving` are the hub's own
            raise ValueError(f"not a part the hub takes: {part!r}")          # refused: the message says why
        if part.startswith("panels."):                                       # one panel of the selected session
            panels = {**self._state["panels"], part.split(".", 1)[1]: value}  # a new mapping: nothing changed in place
            self._set({"panels": panels})                                    # the panels as a whole
        else:                                                                # a top-level part
            self._set({part: value})                                         # replaced whole

    def touch(self, in_terminal: bool) -> None:
        """The person pressed a key or a pointer button in some page: `model.driving.touch` at
        `clock.monotonic()` (the quiet period restarts, the outside notice goes)."""
        now = self._clock.monotonic()                                        # the instant of the press
        self.drive(lambda driving: touch(driving, now))                      # pushed only when the notice goes

    def subscribe(self, push: Push) -> int:
        """A page opened its state socket: it gets the tree at once and at every later change. Returns its number."""
        page, self._next_page = self._next_page, self._next_page + 1         # this page's number
        self._pages[page] = push                                             # pushed to from now on
        push(self._state)                                                    # the tree, at once
        return page                                                          # to unsubscribe with

    def unsubscribe(self, page: int) -> None:
        """A page closed its state socket."""
        self._pages.pop(page, None)                                          # no longer pushed to

    def _driving_now(self) -> DrivingState:
        """The `driving` part as drawn now: whether the switch is on is judged at this monotonic instant."""
        return driving_state(self._driving)                                  # the notice

    def _set(self, parts: dict[str, object]) -> None:
        """Build a new tree with `parts` replaced and push it to every page, unless nothing drawn changed."""
        if all(self._state.get(name) == value for name, value in parts.items()):  # the same values again (a poll)
            return                                                           # nothing to draw: no push
        self._state = State(**{**self._state, **parts})                      # a new tree; untouched parts are shared
        self._pushed += 1                                                    # its number
        for push in list(self._pages.values()):                              # every open page (a copy: one may leave)
            push(self._state)                                                # the whole tree
