"""The pane's views: a pty that runs one of Claude Code's own screens over the selection instead of a session, Claude
Code's agent view (`PtyKind.AGENTS`) or its login (`PtyKind.LOGIN`), as `model.driving.is_view` names them. Split from
`usecases/terminal` so that the class stays under its budget: the two rules a view adds to the pane. Nothing here holds
a pty, opens one or does I/O; `Terminal` asks.

- A view is opened by `Terminal.open_view` over the selected row as listed (`over`; None: nothing selected), taking
  the pane as a launch takes it; the selection does not move (the page draws no row selected while it runs, and the
  view's name in the Session tab's place). The person's keys reach it; an outside caller's never.
- A poll leaves a live view open while it lists the row the view opened over, or while it opened over none
  (`follows`); any selection, a press or a key move, closes it as it closes any pty.
- The view's own end (its child ended: the person left it) gives the pane back (`ViewEnds`): to what its opener chose
  for it (`Terminal.end_view_with`, the agent view's newest claimed row), else by the attach rule to the row it opened
  over while that row is still selected, else to none; at the clock's next turn, only while no other pty opened.
"""
from __future__ import annotations

from typing import Awaitable, Callable                                       # the chooser; the attach rule

from ade.adapters.clock import Clock                                         # the next turn
from ade.model.driving import PtyKind, is_view                               # the pane's kinds; a view's
from ade.model.session import Row                                            # a session
from ade.usecases.terminal_types import PaneHub                              # the selection

GivenBack = Callable[[Row | None], Awaitable[None]]                          # a view's end: the row it opened over, if still selected


def follows(kind: PtyKind | None, alive: bool, attached: Row | None, given: Row | None,
            seen: tuple[str, int | None] | None, row: Row) -> bool:
    """Whether a poll that lists the selected `row` runs the attach rule again: never over a launch (`kind`), a live
    attach of the row, or a live view over the row or over none (`attached`: the pty's row); else when the pane was
    never given the row (`given`), or the row's process changed since the last poll (`seen`: its key and pid then)."""
    if kind is PtyKind.LAUNCH:                                               # a person's start, live or ended
        return False                                                         # left as it is
    if alive and kind is PtyKind.ATTACH and attached is not None and attached.key == row.key:  # its live attach
        return False                                                         # left as it is
    if alive and is_view(kind) and (attached is None or attached.key == row.key):  # a live view over it, or over none
        return False                                                         # left open
    return not (given is not None and given.key == row.key and seen == (row.key, row.pid))  # changed, or never given


class ViewEnds:
    """What a view's own end gives the pane back to; one chooser, for the view's pty alone."""

    def __init__(self, hub: PaneHub, clock: Clock, attach: Callable[..., Awaitable[None]]):
        """`attach` is the attach rule (`Terminal.attach`), what an end with no chooser runs."""
        self._hub, self._clock, self._attach = hub, clock, attach            # the selection; the turn; the rule
        self._chosen: tuple[int, GivenBack] | None = None                    # (the view's pty number, its chooser)

    def use(self, gen: int, given: GivenBack) -> None:
        """At the end of the view of pty number `gen`, `given(over)` gives the pane back instead of the attach rule."""
        self._chosen = (gen, given)                                          # replaces any older one

    def ended(self, gen: int, over: Row | None, current: Callable[[], int]) -> None:
        """The view of pty number `gen` ended by itself, opened over `over`: at the clock's next turn, while `current()`
        is still `gen` (no other pty opened), its chooser runs, else the attach rule, each given `over` while it is
        still the selection (else None)."""
        given = self._chosen[1] if self._chosen is not None and self._chosen[0] == gen else None  # this view's own
        self._chosen = None                                                  # used once
        row = over if over is not None and over.key == self._hub.view.selected else None  # still selected
        back = given or (lambda r: self._attach(r, explicit=False))          # the chooser, or the rule
        self._clock.call_later(0, lambda: current() == gen and back(row))    # as `join` does: no restart
