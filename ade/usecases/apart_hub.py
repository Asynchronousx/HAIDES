"""The view that a session's own window stands in: what its pane takes of the shared view (`terminal_types.PaneHub`),
with the session always selected, on its terminal. Nothing here moves the shared view.

Who may type is this window's own (`model.driving`): the person's last press in it, whether its pane took input.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the view; the switch taken over
from typing import Callable                                                  # a transition

from ade.adapters.clock import Clock                                         # the instant of a press
from ade.model.driving import Driving, touch                                 # who may type
from ade.model.state import State, TerminalState                             # the pushed tree; the pane's part
from ade.model.view import Tab, View                                         # the tab; the shared view
from ade.usecases.view import ViewHub                                        # the shared view


@dataclass(frozen=True)
class OwnPane:
    """What a pane reads of a view (`terminal_types.PaneView`)."""
    selected: str | None
    tab: Tab = Tab.SESSION
    subagent: str | None = None


class OwnView:
    """The view of one session's window. `key` is None once the session is back: nothing is selected any more."""

    def __init__(self, hub: ViewHub, clock: Clock, key: str, changed: Callable[[], None]):
        """Over the session `key`; `changed` is told when its pane says something new."""
        self._hub, self._clock, self._changed = hub, clock, changed          # the shared view; instants; who pushes
        self._driving = Driving()                                            # this window's own
        self.key: str | None = key                                           # the session shown
        self.terminal: TerminalState | None = None                           # what its pane said last

    @property
    def view(self) -> OwnPane:
        """The session, on its terminal."""
        return OwnPane(self.key)                                             # read again at each use

    @property
    def host(self) -> str:
        """The system whose paths and keys these are."""
        return self._hub.host                                                # the backend's one

    @property
    def driving(self) -> Driving:
        """Who may type here."""
        return self._driving                                                 # this window's

    def drive(self, change: Callable[[Driving], Driving]) -> Driving:
        """Change who may type here."""
        self._driving = change(self._driving)                                # one transition
        return self.driving                                                  # as it is now

    def touch(self, in_terminal: bool) -> None:
        """The person pressed something in this window."""
        now = self._clock.monotonic()                                        # the instant
        self.drive(lambda driving: touch(driving, now))                      # the quiet period of this pane

    def put(self, part: str, value: object) -> None:
        """The pane's one part, `terminal`, kept and told; it puts no other."""
        self.terminal = value                                                # what it says now
        self._changed()                                                      # pushed with the others that are out

    def state(self) -> State:
        """The shared tree, with this window's terminal in the place of the main one."""
        tree = self._hub.state()                                             # as pushed
        return tree if self.terminal is None else State(**{**tree, "terminal": self.terminal})

    def apply(self, change: Callable[[View], View]) -> View:
        """No transition of the shared view is made from here."""
        return self._hub.view                                                # as it is
