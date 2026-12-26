"""A session whose source keeps its terminal open (`model.source.HELD`), as the pane shows it: opened when nobody has it
open yet, and then taken as it is.

Opening one may take minutes, when its CLI has to start its server first: `opened_or_card` is asked before the pane
takes its lock, so that a person can go on to another session meanwhile, and `Terminal` asks again, under the lock, for
the one that is open then.
"""
from __future__ import annotations

from dataclasses import replace                                              # a row with its process

from ade.adapters.source_port import SessionSource                           # the CLI and the account of a session
from ade.model import pane                                                   # the cards where no pty is shown
from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.session import Row                                            # a session
from ade.model.source import HELD, own_row                                   # how it is shown; its key there
from ade.model.state import CardState                                        # a card
from ade.usecases.held_view import HeldView                                  # its terminal
from ade.usecases.pane_pty import PanePty                                    # the pane's one pty


def is_held(source: SessionSource) -> bool:
    """Whether this source keeps a terminal open for each of its sessions."""
    return source.source.can.open == HELD                                    # as it declares


async def opened_or_card(source: SessionSource, row: Row) -> tuple[Row | None, CardState | None]:
    """The row once its terminal is open, with its process; else None and the pane's card, with the reason. A row of any
    other source is given back at once, as it is: its line runs when the pane takes it."""
    if not is_held(source):
        return row, None
    try:
        view = await source.view(own_row(row))                               # the one that is open, or a new one
    except (OSError, ValueError) as error:                                   # no program, no folder, no way back
        return None, failed(source, error)
    return replace(row, pid=view.pid), None                                  # it runs now: a page that comes back finds
                                                                             # it by that


def failed(source: SessionSource, error: Exception) -> CardState:
    """The card of a session that could not be shown."""
    if is_held(source):                                                      # the reason, as it was raised
        return pane.not_opened(str(error))
    return pane.card(pane.FAILED, source=source.source)                      # in the words of a line that did not start


async def take(source: SessionSource, row: Row, run: PanePty) -> HeldView:
    """The session's open terminal becomes the pane's, as an attach is. The page is told that it is answered here, and
    how many lines to keep above the screen. Raises as `view` does."""
    view = await source.view(own_row(row))                                   # open since `opened_or_card`
    run.take(view, PtyKind.ATTACH, row, {"held": True, "lines": source.history})  # every page is told
    return view
