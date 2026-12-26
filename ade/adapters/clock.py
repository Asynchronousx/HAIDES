"""The instant and the timers: the poll, the rest before an attach.

The only module that reads a clock (guard): the checks of the tree and the quiet period run on
`tests.fakes.clock.FakeClock`.
"""
from __future__ import annotations

import asyncio                                                               # the running loop's timers and tasks
import inspect                                                               # is a callback's result awaitable?
import math                                                                  # whole intervals skipped after an overrun
import time                                                                  # the two clocks
from typing import Awaitable, Callable, Protocol                             # callbacks, and what a timer is

Callback = Callable[[], "Awaitable[None] | None"]                            # run on the event loop; an awaitable is awaited
_RUNNING: set[asyncio.Future] = set()                                        # runs still going: the loop holds tasks weakly


class Timer(Protocol):
    """A pending call that can be withdrawn."""

    def cancel(self) -> None:
        """Withdraw it: the callback is not called again. Cancelling twice is harmless."""


class _LoopTimer:
    """One timer on the running loop: once (`interval` None) or every `interval` seconds, never overlapping."""

    def __init__(self, loop: asyncio.AbstractEventLoop, interval: float | None, callback: Callback):
        """Nothing is scheduled here; `start` does it."""
        self._loop, self._interval, self._callback = loop, interval, callback  # where, how often, what
        self._handle: asyncio.TimerHandle | None = None                      # the next due call on the loop
        self._run: asyncio.Future | None = None                              # an awaitable run still going
        self._owed = False                                                   # a due call waits for that run to end
        self._cancelled = False                                              # withdrawn: nothing more runs
        self._due = 0.0                                                      # the loop time of the next due call

    def start(self, delay_s: float) -> _LoopTimer:
        """Schedule the first call `delay_s` seconds from now."""
        self._due = self._loop.time() + max(0.0, delay_s)                    # a negative delay means now
        self._handle = self._loop.call_at(self._due, self._fire)             # on the loop's own clock
        return self                                                          # handed to the caller

    def cancel(self) -> None:
        """Withdraw it; a run already going finishes, nothing starts after it."""
        self._cancelled, self._owed = True, False                            # no further call, none owed
        if self._handle is not None:                                         # a call is pending
            self._handle.cancel()                                            # the loop forgets it
            self._handle = None                                              # cancelling again finds nothing

    def _fire(self) -> None:
        """A due instant: schedule the next one first (a failing call must not end the series), then run."""
        self._handle = None                                                  # this one is used up
        if self._cancelled:                                                  # withdrawn meanwhile
            return                                                           # nothing runs
        if self._interval is not None:                                       # a repeating timer
            self._schedule_next()                                            # the series goes on whatever happens
        if self._run is not None and not self._run.done():                   # the previous run is still going
            self._owed = True                                                # this one waits for it (no overlap)
            return                                                           # started by `_ended`
        self._start_run()                                                    # nothing in the way

    def _schedule_next(self) -> None:
        """The next due instant on the fixed grid; instants already past are skipped, not run in a burst."""
        now = self._loop.time()                                              # the loop's clock
        self._due += self._interval                                          # one interval later
        if self._due <= now:                                                 # an overrun passed one or more instants
            skipped = math.floor((now - self._due) / self._interval) + 1     # whole intervals behind
            self._due += skipped * self._interval                            # the next instant still ahead
        self._handle = self._loop.call_at(self._due, self._fire)             # pending

    def _start_run(self) -> None:
        """Call the callback; an awaitable result runs as a task whose end is watched."""
        result = self._callback()                                            # the call itself
        if inspect.isawaitable(result):                                      # a coroutine or a future
            self._run = asyncio.ensure_future(result)                        # it runs on the loop
            _RUNNING.add(self._run)                                          # kept alive until it ends
            self._run.add_done_callback(self._ended)                         # its end may release an owed call

    def _ended(self, run: asyncio.Future) -> None:
        """A run ended: report its error to the loop (never hidden), then start the owed call, if any."""
        _RUNNING.discard(run)                                                # no longer ours to keep
        if not run.cancelled() and run.exception() is not None:              # the callback failed
            self._loop.call_exception_handler({"message": "a clock callback failed", "exception": run.exception(),
                                               "future": run})               # the loop's handler shows it
        if self._owed and not self._cancelled:                               # a due call waited for this run
            self._owed = False                                               # paid now
            self._start_run()                                                # at once, after the previous one


class Clock:
    """The real clock, on the running event loop."""

    def now(self) -> float:
        """The wall clock, seconds since the epoch: only for what is shown or stored (when the switch ends)."""
        return time.time()                                                   # the system's wall clock

    def monotonic(self) -> float:
        """Seconds that never go back: every interval and deadline (the quiet period, the code's life)."""
        return time.monotonic()                                              # never steps back

    def call_later(self, delay_s: float, callback: Callback) -> Timer:
        """Call `callback` once, `delay_s` seconds from now."""
        return _LoopTimer(asyncio.get_running_loop(), None, callback).start(delay_s)  # once

    def every(self, interval_s: float, callback: Callback) -> Timer:
        """Call `callback` every `interval_s` seconds, the first time one interval from now; a run that is still
        going when the next is due makes that next one wait, so two never overlap."""
        if not interval_s > 0:                                               # zero, negative or NaN would spin
            raise ValueError(f"an interval must be positive, got {interval_s!r}")  # refused: the message says why
        return _LoopTimer(asyncio.get_running_loop(), interval_s, callback).start(interval_s)  # first due one interval on
