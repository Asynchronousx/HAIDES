"""The pane's size on its way to a pty: a page's `resize` frame taken or refused (and why), the pty told it, and the
three log lines that let a start be read afterwards: `terminal.join` (a page opened its terminal socket, and whether an
attach waited for it), `terminal.resize` (each `resize` frame of a page, `taken` or `refused` with its reason) and
`pty.resize` (each time a pty is told a size, `changed` or `same` against the size it holds).

The wait: an attach that a start left waiting for a page (no page was open) opens on a size a page TOLD, never on the
size held before any did. From the page's join, the attach's rest and the wait run together: the rested attach goes on
at once when a page's size was taken since that join, else when one is (`after_told`), and at `BOUND_S` after the join
at the latest, at the size held then, said as `terminal.size_untold` (a start whose widget has no box: the Diff or
Shell tab, a file over the centre). The last page leaving first withdraws it (`cancel`). While the wait is armed any
rested attach waits with it (a selection moved in that second); attaches made while a page is open do not arm it.

Split from `usecases/terminal`, which holds the pty and calls this for each size. While no page owns the size every
page's size is taken and echoed to the others, so a second page that joins resizes the pty under the first. A page
that joins a live pty is sent its numbered `reset` and no bytes: it stays blank until the session draws again.
"""
from __future__ import annotations

from typing import Callable                                                  # the waiting attach

from ade.adapters.clock import Clock, Timer                                  # the waiting attach; the bound
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import Pty                                      # the pty told a size, or what stands for it
from ade.usecases.pages import Pages                                         # who owns the size, the size held

WAITED, NONE = "waited", "none"                                              # `terminal.join`: an attach waited, or none
TAKEN, REFUSED = "taken", "refused"                                          # `terminal.resize`: the frame's fate
CHANGED, SAME = "changed", "same"                                            # `pty.resize`: against the size it holds
BOUND_S = 1.0                                                                # the wait, at most, from the page's join


class PaneSize:
    """The size the pages hold on its way to the pane's pty, each step said in the log."""

    def __init__(self, pages: Pages, log: Log, clock: Clock):
        """No pty told anything yet; `pages` holds the size, `log` takes the three lines, `clock` runs the attach
        that waited for a page."""
        self._pages, self._log, self._clock = pages, log, clock              # the size's holder; the log; the clock
        self._told: tuple[int, int] | None = None                            # the size the current pty holds
        self._bound: Timer | None = None                                     # the wait's timer while it is armed
        self._since = 0                                                      # `Pages.taken` at the join it waits from
        self._held: Callable[[], object] | None = None                       # the rested attach that waits for a size

    def joined(self, page: int, waited: bool, attach: Callable[[], object]) -> None:
        """`page` opened its terminal socket, said; `waited` when an attach waited for a page and nothing runs: then
        `attach` (the attach rule for that row, its rest included: never a restart) runs at once on the clock."""
        self._log.event("terminal.join", page=page, count=self._pages.count, state=WAITED if waited else NONE)
        if waited:                                                           # the first page opens it
            self.cancel()                                                    # an older wait withdrawn
            self._since, self._held = self._pages.taken, None                # sizes taken before this join do not count
            self._bound = self._clock.call_later(BOUND_S, self._untold)      # armed: the bound, from the join
            self._clock.call_later(0, attach)                                # by the rule, its rest from now

    def after_told(self, then: Callable[[], object]) -> object:
        """A rested attach: `then()` at once (its result returned, for the clock to run) unless the wait is armed and
        no page's size was taken since the join; then it is held, and run when one is, or at the bound."""
        if self._bound is None or self._pages.taken > self._since:           # nothing waits, or a size was told
            return then()                                                    # on with the attach rule
        self._held = then                                                    # run by the next size, or the bound
        return None                                                          # nothing to run now

    def cancel(self) -> None:
        """Withdraw the wait (the last page left before it ended): its timer, and the attach it held."""
        if self._bound is not None:                                          # armed
            self._bound.cancel()                                             # the bound never comes
        self._bound, self._held = None, None                                 # nothing waits

    def _told_since(self) -> None:
        """A page's size was taken while the wait was armed: the wait ends, and a held attach goes on at once."""
        held = self._held                                                    # the rested attach, if it waits already
        self.cancel()                                                        # ended
        if held is not None:                                                 # it waited for this
            self._clock.call_later(0, held)                                  # on with the attach rule, on the clock

    def _untold(self) -> object:
        """The bound: no page told a size since the join. Said, and a held attach goes on at the size held."""
        held, self._bound, self._held = self._held, None, None               # ended
        cols, rows = self._pages.size                                        # what the pty will be given
        self._log.event("terminal.size_untold", cols=cols, rows=rows, ms=int(BOUND_S * 1000))  # said
        return held() if held is not None else None                          # for the clock to run

    def resize(self, page: int, cols: int, rows: int, pty: Pty | None) -> bool:
        """A page's `resize` frame: refused (logged with `Pages.refusal`'s reason) or taken (`Pages.resize`: kept,
        echoed to every page) and told to `pty`, the running child's pty or None. True when taken."""
        reason = self._pages.refusal(page, cols, rows)                       # why it is not taken, or None
        if reason is not None:                                               # not the owner's, not a size, gone
            self._log.event("terminal.resize", page=page, cols=cols, rows=rows, state=REFUSED, reason=reason)
            return False                                                     # nothing changes
        self._pages.resize(page, cols, rows)                                 # kept for the next pty; every page told
        self._log.event("terminal.resize", page=page, cols=cols, rows=rows, state=TAKEN)  # said
        if self._bound is not None:                                          # the wait was armed
            self._told_since()                                               # it ends: a page told
        if pty is not None:                                                  # a running child
            self.tell(pty, cols, rows)                                       # it gets SIGWINCH on a change
        return True                                                          # taken

    def opened(self) -> tuple[int, int]:
        """A new pty opened at the size the pages hold: kept as the size it holds, and returned."""
        self._told = self._pages.size                                        # what it was given
        return self._told                                                    # for the open's own line

    def tell(self, pty: Pty, cols: int, rows: int) -> None:
        """Tell the current `pty` a size (`Pty.resize`, every call: the kernel signals only a change), said
        `changed` or `same` against the size it holds."""
        state = SAME if self._told == (cols, rows) else CHANGED              # a change, or the size it has
        self._told = (cols, rows)                                            # what it holds now
        self._log.event("pty.resize", cols=cols, rows=rows, state=state)     # said
        pty.resize(cols, rows)                                               # told
