"""The pages that show the pane: their terminal sockets, which one owns the size, what each one
reports, and which pty each one has acknowledged. Split from `usecases/terminal`, which holds the pty.

A page's bytes are written only when it owns the size AND has acknowledged the current pty: every new pty is
announced by a numbered `{type: reset, n}` frame, the page clears its widget and answers `{type: ack, n}`, and bytes
it sent before that answer (a late reply of its widget to the previous pty's query) are dropped. The `reset` of a
session whose terminal its source keeps open says so (`held`, and the `lines` to keep above the screen): its program is
answered by the backend, and the page's widget answers nothing.
"""
from __future__ import annotations

from typing import Mapping                                                   # a text frame


class Pages:
    """Every open page's sink and reports; nothing here touches a pty."""

    def __init__(self, size: tuple[int, int]):
        """No page; `size` is the pty's size before any page told one."""
        self._sinks: dict[int, object] = {}                                  # page → its `PageSink`
        self._visible: dict[int, bool] = {}                                  # its window is visible
        self._on_screen: dict[int, bool] = {}                                # its terminal is laid out in sight
        self._front: dict[int, bool] = {}                                    # its window has the keyboard
        self._acked: dict[int, int] = {}                                     # the last reset it acknowledged
        self._owner: int | None = None                                       # the page that last took input
        self._next = 1                                                       # the next page's number
        self._more: dict[str, object] = {}                                   # what the current reset says beside it
        self.size = size                                                     # the size the pty is told
        self.taken = 0                                                       # sizes taken so far: «since» compares it

    @property
    def owner(self) -> int | None:
        """The page that owns the size, or None."""
        return self._owner                                                   # None until someone pressed something

    @property
    def count(self) -> int:
        """How many pages are open."""
        return len(self._sinks)                                              # open sockets

    def add(self, sink, gen: int) -> int:
        """A page opened its socket: told it owns nothing, the size, and the current pty's number (`reset`)."""
        page, self._next = self._next, self._next + 1                        # its number
        self._sinks[page], self._visible[page], self._on_screen[page] = sink, True, False  # until it reports
        sink.frame({"type": "owner", "owner": False})                        # it owns nothing yet
        sink.frame({"type": "size", "cols": self.size[0], "rows": self.size[1]})  # the size the pty holds
        sink.frame({"type": "reset", "n": gen, **self._more})                # the pty it may write to, once acknowledged
        return page                                                          # to leave with

    def remove(self, page: int) -> None:
        """A page closed its socket: its reports and its acknowledgement end with it."""
        for table in (self._sinks, self._visible, self._on_screen, self._front, self._acked):  # its reports
            table.pop(page, None)                                            # gone
        if self._owner == page:                                              # it owned the size
            self._owner = None                                               # nobody now

    def has(self, page: int) -> bool:
        """True while `page` is open."""
        return page in self._sinks                                           # an open socket

    def output(self, data: bytes) -> None:
        """The pty's bytes, to every page."""
        for sink in list(self._sinks.values()):                              # every page draws them
            sink.output(data)                                                # one binary frame

    def frame(self, message: Mapping[str, object]) -> None:
        """One text frame to every page."""
        for sink in list(self._sinks.values()):                              # every page
            sink.frame(message)                                              # the same frame

    def reset(self, gen: int, more: Mapping[str, object] | None = None) -> None:
        """A new pty: every page clears its widget and must acknowledge `gen` before it writes again. `more` is what it
        needs to know of it, told as well to a page that joins later."""
        self._more = dict(more or {})                                        # nothing, for most
        self.frame({"type": "reset", "n": gen, **self._more})                # numbered

    def acknowledge(self, page: int, n: int) -> None:
        """`page` cleared its widget for the pty numbered `n`."""
        if page in self._sinks:                                              # an open page
            self._acked[page] = n                                            # its bytes are for that pty from now on

    def may_write(self, page: int, gen: int) -> bool:
        """True when `page` owns the size and has acknowledged the pty numbered `gen`."""
        return page == self._owner and self._acked.get(page) == gen          # both

    def cleared(self, gen: int) -> bool:
        """False while the page that owns the size, the one that types, has yet to acknowledge the pty numbered `gen`:
        what it sends until then is dropped."""
        return self._owner is None or self.may_write(self._owner, gen)       # with none, nobody has pressed anything

    def take_owner(self, page: int) -> None:
        """`page` becomes the owner; the old and the new owner are told."""
        if self._owner == page or page not in self._sinks:                   # already, or gone
            return                                                           # nothing to tell
        old, self._owner = self._owner, page                                 # the size changes hands
        if old in self._sinks:                                               # still open
            self._sinks[old].frame({"type": "owner", "owner": False})        # it no longer writes
        self._sinks[page].frame({"type": "owner", "owner": True})            # it writes, and tells its size

    def refusal(self, page: int, cols: int, rows: int) -> str | None:
        """Why a page's size would not be taken now: `gone` (its socket closed), `not-owner` (another page owns
        the size), `no-size` (not a terminal's size); None when `resize` would take it."""
        if page not in self._sinks:                                          # its socket closed already
            return "gone"                                                    # nothing to take it from
        if self._owner is not None and page != self._owner:                  # not the size's owner
            return "not-owner"                                               # drawn at the owner's size instead
        if not all(isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 1000 for n in (cols, rows)):
            return "no-size"                                                 # not a terminal's size
        return None                                                          # it would be taken

    def resize(self, page: int, cols: int, rows: int) -> bool:
        """Take a page's size when it owns the size (or none does) and it is a terminal's size (`refusal` says
        why not); told to every page. True when taken."""
        if self.refusal(page, cols, rows) is not None:                       # gone, not the owner's, or no size
            return False                                                     # nothing changes
        self.size, self.taken = (cols, rows), self.taken + 1                 # kept for the next pty; counted
        self.frame({"type": "size", "cols": cols, "rows": rows})             # every page draws at that size
        return True                                                          # taken

    def set_visible(self, page: int, value: bool) -> None:
        """A page reported whether its window is visible."""
        self._visible[page] = value                                          # kept

    def set_on_screen(self, page: int, value: bool) -> None:
        """A page reported whether its terminal is laid out in sight."""
        self._on_screen[page] = value                                        # kept

    def set_front(self, page: int, value: bool) -> None:
        """A page reported whether its window has the keyboard."""
        self._front[page] = value                                            # kept

    def any_front(self) -> bool:
        """True when some page's window has the keyboard."""
        return any(self._front.values())                                     # the person is there

    def any_visible(self) -> bool:
        """True when some page's window is visible (no page: hidden)."""
        return any(self._visible.values())                                   # the poll's speed

    def on_screen(self) -> bool:
        """True when a visible page reports its terminal on screen."""
        return any(self._visible.get(p) and self._on_screen.get(p) for p in self._sinks)  # seen by someone
