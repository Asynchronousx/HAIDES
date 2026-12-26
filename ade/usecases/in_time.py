"""How long anybody waits for what is read in the background: a bound on the app's clock, after which whoever waited goes
on and the reading does too. A conversation's record can be a gigabyte: the list, the pane and the window never wait for
it (`usecases/transcripts`, `usecases/behind`).
"""
from __future__ import annotations

import asyncio                                                               # the wait

from ade.adapters.clock import Clock                                         # its bound


async def ended_within(clock: Clock, task: asyncio.Task, seconds: float) -> bool:
    """Wait until `task` ended or `seconds` passed; whether it ended. It is never cancelled here, nor is its error
    raised: both are its owner's."""
    passed = asyncio.get_running_loop().create_future()                      # the bound
    timer = clock.call_later(seconds, lambda: passed.done() or passed.set_result(None))  # by the app's clock
    try:
        await asyncio.wait({task, passed}, return_when=asyncio.FIRST_COMPLETED)  # whichever comes first
    finally:
        timer.cancel()                                                       # no bound left behind
        passed.cancel()                                                      # nobody waits for it now
    return task.done()                                                       # in time, or not
