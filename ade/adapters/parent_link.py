"""The backend's link to the program that started it in the shell's mode (`ade --shell`): the one
module that writes an `ADDRESS <url>` line on standard output and reads the parent's lines on standard input.

The contract: standard output carries, among lines the parent ignores, lines of five kinds, `ADDRESS <url>`, a fresh
one-time address of the page, `LOSING <n>`, how many sessions would lose something if the app ended now, `NEED_YOU <n>`,
how many wait for the person (both none until the first such line), `APART <json>`, every window there is to be for a
session shown in its own, as a list of `{id, title, width?, height?}` (none until the first such line), and `RAISE
<json>`, the id of the one to bring to the front ("" the main window). A line `address` on standard input asks for
another address, a line `closed <json>` says by its id that such a window is gone or could not be opened, a line `hide
<json>` that its person closed it, which puts its session in the history; the end of standard input ends the backend
cleanly.

- `say_address(url)` may be called from any thread (an outside caller's `open-window` and a link clicked in a
  terminal open their window through `asyncio.to_thread`), and so may `say_losing(count)` and
  `say_need_you(count)`: each line is ONE `write` of
  the whole line with its line end, then a flush, under a lock, through `sys.stdout` (`os.write` belongs to the pty's
  module alone). A parent that is gone (a broken pipe) drops the line and every later one, said once in the log.
- `listen(on_end, on_address)` reads standard input through the running event loop, never by a blocking read, on a
  copy of its descriptor (fd 0 itself is never closed here): `address` calls `on_address`, any other line is
  ignored, the end of the input calls `on_end` once. An `address` that comes before the first `ADDRESS` line is
  ignored: the first one is on its way.
- `close()` gives the descriptor back blocking (the loop made it non-blocking, and a terminal shares that flag with
  the shell that runs it) and stops reading. The end of the input does the same by itself.
- `readable()` says, before anything is bound, whether standard input can be read that way: a pipe, a socket or a
  terminal. The null device, a regular file or no input at all cannot (probed: the first is never at its
  end for the loop and raises inside it, the second is refused by the loop, the third has no descriptor).
"""
from __future__ import annotations

import asyncio                                                               # the loop's reader
import json                                                                  # a window's id and title, on one line
import os                                                                    # the descriptor's copy, its mode, blocking
import stat                                                                  # what kind of file standard input is
import sys                                                                   # standard output and input
import threading                                                             # one line at a time, from any thread
from typing import BinaryIO, Callable, TextIO                                # the copy; the callbacks; the streams

from ade.adapters.log import Log                                             # a parent gone, said once

PREFIX = "ADDRESS "                                                          # the line that brings an address
LOSING = "LOSING "                                                           # the one that says what an end would cost
NEED_YOU = "NEED_YOU "                                                       # the one that says how many wait for the person
APART, RAISE = "APART ", "RAISE "                                            # sessions' own windows; one to raise
CLOSED = b"closed "                                                          # the parent's word that one is gone
HIDE = b"hide "                                                              # and that its person closed it
REQUEST = b"address"                                                         # the parent's one request
MAX_LINE = 4096                                                              # bytes of one input line kept, at most


def readable(stream: TextIO | None = None) -> bool:
    """True when `stream` (standard input with None) is a pipe, a socket or a terminal: what the event loop reads."""
    source = sys.stdin if stream is None else stream                         # standard input unless a test gives one
    try:
        fd = source.fileno()                                                 # its descriptor
        mode = os.fstat(fd).st_mode                                          # what it is
    except (AttributeError, OSError, ValueError):                            # no input at all, or a closed one
        return False                                                         # cannot be read
    if stat.S_ISFIFO(mode) or stat.S_ISSOCK(mode):                           # a pipe, a socket
        return True                                                          # the parent's usual input
    return stat.S_ISCHR(mode) and os.isatty(fd)                              # a terminal, not the null device


class _Lines(asyncio.Protocol):
    """Splits what the parent wrote into lines; hands `address` and the end of the input to the link."""

    def __init__(self, link: "ParentLink", on_end: Callable[[], None], on_address: Callable[[], None]):
        """Nothing read yet."""
        self._link, self._on_end, self._on_address = link, on_end, on_address  # who is told
        self._buffer = bytearray()                                           # a line not ended yet

    def data_received(self, data: bytes) -> None:
        """Each whole line: `address` (spaces and a carriage return around it allowed) asks for an address."""
        self._buffer += data                                                 # after what came before
        *lines, rest = self._buffer.split(b"\n")                             # whole lines, then the start of one
        self._buffer = bytearray(rest[-MAX_LINE:])                           # an endless line is cut, never grown
        for line in lines:                                                   # in order
            if line.strip() == REQUEST:                                      # the one request
                self._link._asked(self._on_address)                          # a fresh address, when one was said
            elif line.startswith(CLOSED):                                    # a session's own window
                self._link._named(line[len(CLOSED):], self._link._on_closed)  # by its id
            elif line.startswith(HIDE):                                      # closed by its person
                self._link._named(line[len(HIDE):], self._link._on_hide)     # by its id too
                                                                             # any other line is ignored

    def eof_received(self) -> bool:
        """The parent closed its end: the backend ends."""
        self._on_end()                                                       # the clean stop
        return False                                                         # the transport closes itself

    def connection_lost(self, exc: Exception | None) -> None:
        """Called before the copy is closed: the descriptor is given back blocking."""
        self._link._restore()                                                # a terminal's flag as it was


class ParentLink:
    """The backend's lines on standard output and the parent's lines on standard input."""

    def __init__(self, log: Log, out: TextIO | None = None, source: TextIO | None = None):
        """`out` and `source` are standard output and standard input unless a test gives its own streams."""
        self._log, self._out, self._source = log, out, source                # who says; where to
        self._lock = threading.Lock()                                        # one line at a time
        self._gone, self._said = False, False                                # a broken pipe; a first line written
        self._on_closed: Callable[[str], None] = lambda id: None             # told of a window that is gone
        self._on_hide: Callable[[str], None] = lambda id: None               # told of one its person closed
        self._pipe: BinaryIO | None = None                                   # the descriptor's copy, read by the loop
        self._transport: asyncio.BaseTransport | None = None                 # the loop's reader

    def say_address(self, url: str) -> None:
        """Write `ADDRESS <url>` as one line, from any thread. A url holding a control character or a space is
        refused (`ValueError`): it would break the line. A parent that is gone drops the line, said once."""
        if not url or any(ord(c) < 33 or c == "\x7f" for c in url):         # a line break would split the contract
            raise ValueError("an address on the parent's line holds no space and no control character")
        with self._lock:                                                     # never two lines at once
            self._said = self._write(f"{PREFIX}{url}\n") or self._said       # `address` is answered from now on

    def say_losing(self, count: int) -> None:
        """Write `LOSING <count>` as one line, from any thread: so many sessions would lose something if the app ended
        now. The parent asks its person before it closes the window, as long as there are any."""
        with self._lock:                                                     # never two lines at once
            self._write(f"{LOSING}{count}\n")                                # nothing is asked back

    def say_apart(self, out: list[dict[str, str | int]]) -> None:
        """Write `APART <json>` as one line: every window there is to be for a session shown in its own, each with its
        `id`, its `title` and perhaps the size it is to be made at (`width`, `height`). The parent
        opens those it lacks, names each, and closes the others."""
        with self._lock:                                                     # never two lines at once
            self._write(f"{APART}{json.dumps(out)}\n")                       # ASCII, one line whatever a title holds

    def say_raise(self, id: str) -> None:
        """Write `RAISE <json>` as one line: the window `id` is to come to the front, the main one when it is
        empty."""
        with self._lock:                                                     # never two lines at once
            self._write(f"{RAISE}{json.dumps(id)}\n")                        # as in `APART`

    def use_closed(self, on_closed: Callable[[str], None]) -> None:
        """Tell `on_closed` the id of each window that the parent says is gone, or could not be opened."""
        self._on_closed = on_closed                                          # from the next line on

    def use_hide(self, on_hide: Callable[[str], None]) -> None:
        """Tell `on_hide` the id of each window that its person closed: its session goes to the history."""
        self._on_hide = on_hide                                              # from the next line on

    def say_need_you(self, count: int) -> None:
        """Write `NEED_YOU <count>` as one line, from any thread: so many sessions wait for the person now. The parent puts
        the number on the app's icon."""
        with self._lock:                                                     # never two lines at once
            self._write(f"{NEED_YOU}{count}\n")                              # nothing is asked back

    def _write(self, line: str) -> bool:
        """One whole line, written and flushed by whoever holds the lock; whether it went out."""
        if self._gone:                                                       # nobody reads any more
            return False                                                     # dropped
        out = self._out if self._out is not None else sys.stdout             # as it is now (a test may capture it)
        try:
            out.write(line)                                                  # one write
            out.flush()                                                      # then out
            return True
        except (OSError, ValueError, AttributeError) as error:               # a broken pipe, a closed or no stream
            self._gone = True                                                # no line is written again
            self._log.event("parent.gone", error=type(error).__name__)       # said once, never the address
            return False

    async def listen(self, on_end: Callable[[], None], on_address: Callable[[], None]) -> None:
        """Read the parent's lines through the running loop from now on, and return: `address` calls `on_address`,
        the end of the input calls `on_end` once."""
        loop = asyncio.get_running_loop()                                    # the backend's loop
        source = sys.stdin if self._source is None else self._source         # standard input unless a test's
        self._pipe = open(os.dup(source.fileno()), "rb", buffering=0)        # a copy: closing it leaves fd 0 open
        self._transport, _ = await loop.connect_read_pipe(lambda: _Lines(self, on_end, on_address), self._pipe)

    def close(self) -> None:
        """Stop reading and give the descriptor back blocking; nothing when not listening."""
        if self._transport is not None:                                      # listening
            self._restore()                                                  # before the copy is closed
            self._transport.close()                                          # the copy is closed by the loop
            self._transport = None                                           # once

    def _named(self, text: bytes, told: Callable[[str], None]) -> None:
        """What stands after `closed` or `hide`: the id it names, `told`; anything else is ignored."""
        try:
            id = json.loads(text)                                            # as `RAISE` writes one
        except ValueError:                                                   # not this contract's
            return                                                           # ignored, as any other line
        if isinstance(id, str):                                              # an id
            told(id)                                                         # back in the list, or in the history

    def _asked(self, on_address: Callable[[], None]) -> None:
        """An `address` line: `on_address` once the first `ADDRESS` line was written; a failure is logged."""
        if not self._said:                                                   # the first line is on its way
            return                                                           # ignored
        try:
            on_address()                                                     # the backend mints and says one
        except Exception as error:                                           # a failure never ends the reading
            self._log.event("parent.address_failed", error=type(error).__name__)  # never an address in it

    def _restore(self) -> None:
        """The descriptor's copy set blocking again (the flag belongs to the file both descriptors share)."""
        try:
            if self._pipe is not None:                                       # listening, or was
                os.set_blocking(self._pipe.fileno(), True)                   # as the parent left it
        except (OSError, ValueError):                                        # already closed
            pass                                                             # nothing to give back
