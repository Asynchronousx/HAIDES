"""A session that does not run, started in the window of its own that it went out into, by the rule a press on its row
follows in the main window: one that its CLI lists is attached there, which wakes it; one that stands in the app's
record alone is resumed by its conversation (`usecases/wake`). And why one cannot go out at all, asked before
anything changes.
"""
from __future__ import annotations

from typing import Awaitable, Callable                                       # what is asked of the others

from ade.model import apart as rules                                         # what a row says by itself
from ade.model import pane                                                   # the cards
from ade.model.session import Row                                            # a session
from ade.model.session_name import shown_name                                # what it is called
from ade.usecases.apart_hub import OwnView                                   # the view its window stands in
from ade.usecases.terminal import Terminal                                   # its window's pane
from ade.usecases.wake import Wake                                           # a conversation taken up again

NO_RESUME = "its CLI takes no conversation up again"                         # the record keeps it, nothing opens it
NO_FOLDER = "its folder is gone"                                             # nowhere to start it


class ApartStart:
    """Who starts a session in its own window."""

    def __init__(self, offers: Callable[[Row, str], bool], kind_of: Callable[[str], Awaitable[str | None]],
                 wake: Wake | None):
        """`offers` says whether a row's CLI has an ability (`Lifecycle.offers`), `kind_of` what a path is
        (`FsReader.kind_of`); `wake` None: this backend resumes nothing."""
        self._offers, self._kind_of, self._wake = offers, kind_of, wake

    def use_apart(self, is_out: Callable[[str], bool]) -> None:
        """A session that `is_out` has out is not woken in the main window meanwhile."""
        if self._wake is not None:
            self._wake.use_apart(is_out)

    async def refusal(self, row: Row) -> tuple[str, str] | None:
        """Why `row` cannot go out: as the log says it, and in a person's words; None: it can."""
        said, name = rules.reason(row), shown_name(row)                      # by the row alone
        if said is not None:                                                 # open elsewhere, on its way
            return said, str(rules.refusal(row))
        if rules.runs(row):                                                  # shown as it is: nothing is started
            return None
        if row.recorded and (self._wake is None or not self._offers(row, "resume")):  # nothing would open it
            return NO_RESUME, f"{name} cannot be started again here: {NO_RESUME}"
        if await self._kind_of(f"{row.cwd}/.") is None:                      # the folder itself, a link to one followed
            return NO_FOLDER, f"{name} cannot be started: {NO_FOLDER} ({row.cwd})"
        return None

    async def start(self, row: Row, view: OwnView, own: Terminal) -> None:
        """Start `row` in the pane of its window, which says how that goes; once it runs, the next read of the list has
        that pane attach it."""
        if not row.recorded:                                                 # listed: its attach wakes it
            await own.attach_now(row)                                        # from a fresh read, as a press does
        elif self._wake is not None:
            await self._wake.open_in(row, view, own)                         # its turn, its resume, its entry


def waiting() -> pane.CardState:
    """What its window says until it is started there."""
    return pane.card(pane.ATTACHING)
