"""The backend's link to the window that started it, on the third host: the first host's lines, read by a thread.

The loop there reads only a pipe that was made for it (`FILE_FLAG_OVERLAPPED`,
https://docs.python.org/3.14/library/asyncio-platforms.html), and the window's is an ordinary one: Node makes the other
kind only when it is asked to (`'overlapped'`, https://nodejs.org/api/child_process.html#optionsstdio), and an ordinary
read of that kind may answer before anything came. So the window keeps `'pipe'`, and a thread waits in an ordinary read
of it, or of a console.
"""
from __future__ import annotations

import asyncio                                                               # where the lines are told
import os                                                                    # the descriptor's copy, its reads
import sys                                                                   # standard input
import threading                                                             # who waits for the parent
from typing import Any, Callable                                             # the callbacks

from ade.adapters.parent_link import MAX_LINE, ParentLink, _Lines            # the contract, the lines


class WinParentLink(ParentLink):
    """`ParentLink`, its input read by a thread of its own and told on the loop."""
    _listens = False                                                         # between `listen` and `close`

    async def listen(self, on_end: Callable[[], None], on_address: Callable[[], None]) -> None:
        """Read the parent's lines from now on, and return: `address` calls `on_address`, the end of the input calls
        `on_end` once, both on the running loop."""
        source = sys.stdin if self._source is None else self._source         # standard input unless a test's
        copy, lines = os.dup(source.fileno()), _Lines(self, on_end, on_address)  # fd 0 itself is never closed here
        self._listens = True                                                 # from here
        threading.Thread(target=self._read, args=(copy, asyncio.get_running_loop(), lines), name="parent-reads",
                         daemon=True).start()                                # an exit does not wait for the parent

    def close(self) -> None:
        """Hear nothing more. The thread stays in its read until the parent writes or leaves: a descriptor closed
        under a read would wait for the same thing."""
        self._listens = False                                                # what comes later is dropped

    def _read(self, fd: int, loop: asyncio.AbstractEventLoop, lines: _Lines) -> None:
        """The thread: each piece told in order, then the end, then the copy closed."""
        try:
            while data := _piece(fd):                                        # waits; empty at the end
                loop.call_soon_threadsafe(self._heard, lines.data_received, data)  # split into lines there
            loop.call_soon_threadsafe(self._heard, lines.eof_received)       # the parent is gone: the backend ends
        except RuntimeError:                                                 # the loop is closed
            pass                                                             # the backend has ended already
        finally:
            os.close(fd)                                                     # by the one that reads it

    def _heard(self, call: Callable[..., Any], *what: Any) -> None:
        """On the loop: `call`, unless the link was closed meanwhile."""
        if self._listens:                                                    # still open
            call(*what)                                                      # as the first host's loop calls it


def _piece(fd: int) -> bytes:
    """What the parent wrote, as it comes; empty when it closed its end, or when nothing can be read any more."""
    try:
        return os.read(fd, MAX_LINE)                                         # waits for the first byte
    except OSError:                                                          # a console that is gone
        return b""                                                           # the end
