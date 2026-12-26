"""A pty that runs nothing: it records the line it was opened on, every byte fed and every size told, and lets a
test play the child (`emit` its output, `end` it). Its refusals are the real pty's: used once, a size in range,
nothing fed once the child ended or the pty closed.
"""
from __future__ import annotations

import asyncio                                                               # yields and gates
from dataclasses import dataclass                                            # what `open` was given
from typing import Callable, Mapping, Sequence                               # callbacks, the environment, the line

from ade.adapters.pty_bridge import Pty, PtyClosed, _in_range                # the adapter it stands for; its size rule

SIGHUP_CODE = -1                                                             # how a child killed by the hangup ends


@dataclass(frozen=True)
class Opened:
    """What `open` was given."""
    argv: tuple[str, ...]                                                    # the line
    cwd: str                                                                 # its folder
    env: dict[str, str]                                                      # its environment
    cols: int                                                                # the first size
    rows: int                                                                # the first size


class FakePty:
    """`opened`, `fed` and `sizes` say what happened; `close_code` is what a child ended by the hangup reports.

    A race can be shown: `open` and `close` always yield to the loop once, as the real ones do, and wait
    for `open_gate` / `close_gate` when a test sets them (a slow start, a slow end); `emit(…, late=True)` plays a
    chunk the loop had already read when the pty was closed; `hang_up` closes without a signal (`signalled` stays
    False), `close` signals a child that still runs."""
    ADAPTER = Pty                                                            # checked against it

    def __init__(self):
        """Nothing runs until `open`."""
        self.opened: Opened | None = None                                    # set by `open`
        self.fed: list[bytes] = []                                           # every write, in order
        self.sizes: list[tuple[int, int]] = []                               # every size told after `open`
        self.closed, self.code, self.close_code = False, None, SIGHUP_CODE   # the end, and how it ends
        self.hung_up, self.signalled = False, False                          # how it was closed
        self.survives_hangup = False                                         # a child that runs on after a hangup
        self.open_gate: asyncio.Event | None = None                          # held open by a test
        self.close_gate: asyncio.Event | None = None                         # held closing by a test
        self.strangers: set[int] = set()                                     # processes that only the child has started
        self.works = False                                                   # a program at work in the shell it is
        self.program: Callable[[bytes], None] | None = None                  # what a test's child does with a key
        self._output: Callable[[bytes], None] | None = None                  # set by `on_output`
        self._exit: Callable[[int | None], None] | None = None               # set by `on_exit`
        self._ended = False                                                  # the child was reaped

    async def open(self, argv: Sequence[str], cwd: str, env: Mapping[str, str], cols: int, rows: int) -> None:
        """Record the line; the real pty's refusals apply. Yields once, and waits for `open_gate` when set."""
        if self.opened is not None:                                          # one child per pty
            raise RuntimeError("a Pty is used once: open, then close")       # the real message
        if not _in_range(cols, rows):                                        # the real size rule
            raise ValueError(f"not a terminal size: {cols}x{rows}")          # the real message
        self.opened = Opened(tuple(argv), cwd, dict(env), cols, rows)        # recorded
        await self._wait(self.open_gate)                                     # the child starts

    def on_output(self, callback: Callable[[bytes], None]) -> None:
        """Hand every chunk `emit` plays to `callback`."""
        self._output = callback                                              # one consumer

    def on_exit(self, callback: Callable[[int | None], None]) -> None:
        """Call `callback` with the code once the child ends."""
        self._exit = callback                                                # one consumer

    def is_child(self, pid: int) -> bool:
        """Every process but those a test has called strangers."""
        return pid not in self.strangers                                     # nothing runs here to be asked

    def busy(self) -> bool:
        """As a test says it, while the child runs."""
        return self.works and self.opened is not None and not self.closed and not self._ended

    def feed_pty(self, data: bytes) -> None:
        """Record the bytes; refused, as by the real pty, when not open or once the child ended."""
        if self.opened is None or self.closed or self._ended:                # the real refusal
            raise PtyClosed("the pty is not open: nothing was written")      # the real message
        self.fed.append(bytes(data))                                         # recorded in order
        if self.program is not None:                                         # it reads that a moment later
            asyncio.get_running_loop().call_soon(self.program, bytes(data))

    def resize(self, cols: int, rows: int) -> None:
        """Record a size in range while open; ignore anything else, as the real pty does."""
        if self.opened is not None and not self.closed and _in_range(cols, rows):  # what the real one tells the kernel
            self.sizes.append((cols, rows))                                  # recorded

    async def close(self) -> int | None:
        """Close: waits for `close_gate` when set; a child still running is signalled and ends with `close_code`,
        reported once; its code returned."""
        return await self._end_by(signal=True)                               # hangup, then the signals

    async def hang_up(self) -> int | None:
        """Close without a signal: a child still running ends with `close_code` (the hangup), reported once."""
        return await self._end_by(signal=False)                              # the hangup alone

    def emit(self, data: bytes, late: bool = False) -> None:
        """Play the child writing `data` (for tests); with `late`, even after the close (a chunk already read)."""
        if self._output is not None and (late or not self.closed):           # a closed pty reads nothing more
            self._output(bytes(data))                                        # handed on

    def end(self, code: int | None) -> None:
        """Play the child ending with `code` (for tests); reported once."""
        if self._ended:                                                      # reaped once only
            return                                                           # nothing more
        self._ended, self.code = True, code                                  # reaped
        if self._exit is not None:                                           # someone is told
            self._exit(code)                                                 # once

    async def _end_by(self, signal: bool) -> int | None:
        """The close itself: yields, waits for `close_gate`, records how, ends a child still running."""
        if self.opened is None:                                              # never started
            return None                                                      # as the real one
        await self._wait(self.close_gate)                                    # the attach client takes a moment
        self.closed = True                                                   # `feed_pty` refuses from here
        self.hung_up = self.hung_up or not signal                            # a hangup alone
        self.signalled = self.signalled or (signal and not self._ended)      # TERM and KILL to a live child
        if not self._ended and (signal or not self.survives_hangup):         # the hangup (or the signals) end it
            self.end(self.close_code)                                        # reported
        return self.code                                                     # its exit code; None while it runs on

    @staticmethod
    async def _wait(gate: "asyncio.Event | None") -> None:
        """Yield to the loop once, then wait for `gate` when one is set."""
        await asyncio.sleep(0)                                               # the real adapter awaits too
        if gate is not None:                                                 # held by a test
            await gate.wait()                                                # until released

