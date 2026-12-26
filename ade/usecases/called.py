"""Tells the window's process how many sessions wait for the person, so that the app's own icon can say it, also while no
page is there or the window is hidden (`adapters/parent_link`, `shell/badge.js`).

It is the number the window's title has (`js/title`): the pushed state's `need_you`, read at each push. Nothing is counted
here, and nothing is put in the state.
"""
from __future__ import annotations

from typing import Callable                                                  # the window's process

from ade.model.state import State                                            # what is pushed
from ade.usecases.view import ViewHub                                        # who pushes it


class Called:
    """One per backend that a window's process started."""

    def __init__(self, hub: ViewHub, tell: Callable[[int], None]):
        """Follows every push from now on. `tell` hears the number each time it is another one; none until the first."""
        self._hub, self._tell = hub, tell                                    # who pushes; who hears
        self._told = 0                                                       # what `tell` heard last: none at the start
        self._page = hub.subscribe(self._pushed)                             # as a page does

    def _pushed(self, state: State) -> None:
        """A push: said when the number is another one."""
        if state["need_you"] != self._told:                                  # most pushes change something else
            self._told = state["need_you"]                                   # said once
            self._tell(self._told)                                           # a line of its own

    def end(self) -> None:
        """The backend ends: nobody waits any more, and no push is followed."""
        self._hub.unsubscribe(self._page)                                    # what the end itself pushes is not said
        if self._told:                                                       # a number stands on the icon
            self._told = 0                                                   # taken away
            self._tell(0)                                                    # said once
