"""One place of the shell drawer (`model.shell_pair`: 0 or 1) as the pages see it: every page's socket for that place,
which shell the place shows, its numbered reset, and the pages whose tail is not acknowledged yet. Split from
`usecases.shell`, which holds the ptys and decides which shell each place shows.

Each place has its own `usecases.pages.Pages`, so its own owner, size and acknowledgements: a page's widget of one
place types into that place's shell only, and is told that shell's size only. When the shell a place shows changes,
every page of that place gets a numbered `reset`, the shell is told the place's size, then each page gets the shell's
tail and a `{type: tail}` frame. A tail drawn on other grids than the place has now comes in parts, before each a
`{type: grid, cols, rows}` frame (`usecases.shell_tail`). A page's bytes may reach the shell once it acknowledged that
reset, which it does once its widget wrote the tail: what the widget answers to the queries in a tail never reaches the
shell. Nothing here writes to a pty: `Shells.type_in` does, after `may_type`.
"""
from __future__ import annotations

from typing import Protocol                                                  # what a shown shell offers here

from ade.adapters.pty_bridge import Pty                                      # told its size
from ade.model.state import FRAME_RESET, REPORT_INPUT                        # frames
from ade.usecases.pages import Pages                                         # the pages, their owner, size, resets
from ade.usecases.shell_tail import Tail                                     # a shell's last output, by its grids
from ade.usecases.terminal_types import DEFAULT_COLS, DEFAULT_ROWS, PageSink  # a first size; a page's sink

FRAME_TAIL = "tail"                                                          # backend → page: the tail ends here
FRAME_GRID = "grid"                                                          # backend → page: what the tail's next bytes
                                                                             # were drawn on, {cols, rows}


class Shown(Protocol):
    """What a place needs of the shell it shows: its pty (told the size) and its tail (replayed)."""
    pty: Pty                                                                 # its pty
    tail: Tail                                                               # its last output, bounded


class ShellSlot:
    """One place's pages and the shell it shows."""

    def __init__(self):
        """No page, no shell shown, the reset numbered 0."""
        self.pages = Pages((DEFAULT_COLS, DEFAULT_ROWS))                     # every socket of this place
        self.shown: Shown | None = None                                      # the shell the pages show
        self._sinks: dict[int, PageSink] = {}                                # page → its sink: a tail is sent to one
        self._gen = 0                                                        # bumped at every change of what is shown
        self._replaying: set[int] = set()                                    # pages sent a tail not yet acknowledged

    def join(self, sink: PageSink) -> int:
        """A page opened its socket for this place: told it owns nothing, the size, the number, then the tail."""
        page = self.pages.add(sink, self._gen)                               # owner, size, reset
        self._sinks[page] = sink                                             # its own sink
        self._send_tail(page)                                                # what it shows first
        return page                                                          # this place's number for it

    def leave(self, page: int) -> None:
        """A page closed its socket for this place: its reports end with it; no shell ends."""
        self.pages.remove(page)                                              # its owner, size, acknowledgement
        self._sinks.pop(page, None)                                          # its sink
        self._replaying.discard(page)                                        # nothing to wait for

    def may_type(self, page: int) -> bool:
        """True when a shell is shown and `page` owns the size and has acknowledged the tail it was sent."""
        return (self.shown is not None and page not in self._replaying       # a shell, its tail written
                and self.pages.may_write(page, self._gen))                   # the owner, for this reset

    def resize(self, page: int, cols: int, rows: int) -> None:
        """A page's size: taken from the owner (any page while none owns), told to the shown shell."""
        if self.pages.resize(page, cols, rows) and self.shown is not None:   # taken
            self._fit(self.shown)                                            # SIGWINCH

    def report(self, page: int, kind: str) -> bool:
        """A page's report: `input` (a key or a press in this place's widget) makes it the owner. True when it did."""
        if kind != REPORT_INPUT or not self.pages.has(page):                 # another report, or a page gone
            return False                                                     # nothing changes
        self.pages.take_owner(page)                                          # it owns the size and types
        return True                                                          # the person acted in this place

    def acknowledge(self, page: int, n: int) -> None:
        """A page's widget wrote the tail of the reset numbered `n`: from now on its bytes may reach the shell."""
        if n == self._gen:                                                   # the current one
            self._replaying.discard(page)                                    # the tail is written
        self.pages.acknowledge(page, n)                                      # kept for `may_write`

    def resync(self, page: int) -> None:
        """A page whose socket fell behind has drained: the reset, the tail and its end again, never a close."""
        sink = self._sinks.get(page)                                         # still open
        if sink is not None:                                                 # a page that left gets nothing
            sink.frame({"type": FRAME_RESET, "n": self._gen})                # the widget clears
            self._send_tail(page)                                            # then the tail; its bytes wait for its ack

    def show(self, shell: Shown | None) -> None:
        """Show `shell` (None: none) in this place. A change is a numbered reset, the shell told the size, then each
        page's tail; the same shell again changes nothing."""
        if shell is self.shown:                                              # unchanged
            return                                                           # nothing sent
        self.shown, self._gen = shell, self._gen + 1                         # a new number
        self.pages.reset(self._gen)                                          # every widget of this place clears
        if shell is not None:                                                # a shell shown
            self._fit(shell)                                                 # told the size before its tail
        for page in list(self._sinks):                                       # every page
            self._send_tail(page)                                            # its tail

    def output(self, shell: Shown, data: bytes) -> None:
        """A shell's bytes: to every page of this place when it is the one shown here."""
        if shell is self.shown:                                              # the pages show it
            self.pages.output(data)                                          # every page draws it

    def _fit(self, shell: Shown) -> None:
        """A shell told this place's size; what it draws from here on is drawn on that grid."""
        shell.tail.sized(*self.pages.size)                                   # before its answer can come
        shell.pty.resize(*self.pages.size)                                   # its terminal

    def _send_tail(self, page: int) -> None:
        """Send one page the shown shell's tail and the frame that ends it; its bytes wait for its acknowledgement."""
        self._replaying.add(page)                                            # until it writes the tail
        sink = self._sinks[page]                                             # its own socket
        parts = self.shown.tail.parts() if self.shown is not None else []    # something to replay, or nothing
        for (cols, rows), drawn in parts:                                    # in order
            if len(parts) > 1 or (cols, rows) != self.pages.size:            # not all on the grid the pages have
                sink.frame({"type": FRAME_GRID, "cols": cols, "rows": rows})  # the one it was drawn on
            sink.output(drawn)                                               # one binary frame
        sink.frame({"type": FRAME_TAIL})                                     # the tail ends here
