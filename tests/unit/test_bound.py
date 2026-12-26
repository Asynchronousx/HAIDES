"""The bound of a test (`tests/conftest.py`) by a timer's thread, as a host without SIGALRM has it. What it is made of
is on every host, so it is tried on each; that it wakes an event loop which waits for nothing else is that host's own
(`tests/windows/real_bound.py`)."""
import asyncio                                                               # a wait with no end
import contextlib                                                            # the fixture's two halves round a wait
import signal                                                                # what is put back
import subprocess                                                            # the last resort, in a process of its own
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository

import pytest                                                                # the error that is awaited

from tests import conftest                                                   # under test

ROOT = Path(__file__).resolve().parents[2]                                   # where `tests` is imported from


def expire(_signum, _frame):
    """The bound is reached, as the fixture says it."""
    raise TimeoutError("the bound")                                          # in the thread that waits


async def waits():
    """A wait with no end, that wakes by itself now and then."""
    while True:                                                              # nothing ends it from inside
        await asyncio.sleep(0.01)                                            # the loop turns


def test_a_wait_with_no_end_is_ended_by_the_timer_and_the_signal_is_put_back():
    # Catches: a timer that never calls the test's own thread, or a handler left behind that would raise in the next
    # test.
    before = signal.getsignal(signal.SIGILL)                                 # this process's own
    with contextlib.contextmanager(conftest.by_a_timer)(0.05, expire):       # armed for a moment
        with pytest.raises(TimeoutError, match="the bound"):                 # raised where it waits
            asyncio.run(waits())                                             # the suite would hang here
    assert signal.getsignal(signal.SIGILL) == before                         # as it was


def apart(*lines):
    """`lines` run by an interpreter of their own, with the bound as `bound` and its last resort 0.2 s after it."""
    first = ("import contextlib, threading", "from tests import conftest", "conftest.LAST_S = 0.2",
             "bound, wait = contextlib.contextmanager(conftest.by_a_timer), threading.Event().wait")  # the two used
    return subprocess.run([sys.executable, "-c", "\n".join((*first, *lines))], cwd=ROOT, capture_output=True, text=True,
                          timeout=15)                                        # longer than any of them takes


def test_a_test_that_ends_in_time_leaves_nothing_armed():
    # Catches: the bound of one test that calls the handler of the next one, or ends the whole run in the middle of it.
    ran = apart("with bound(0.1, print): pass",                              # a test that takes no time
                "with bound(9, lambda *_: print('called')): wait(0.3)",      # the next one, past the first one's bound
                "with bound(0.1, print): pass", "wait(0.6)",                 # the last one, and its report after it
                "print('whole')")                                            # it got here
    assert (ran.returncode, ran.stdout) == (0, "whole\n")                    # and nothing was called


def test_a_wait_the_timer_cannot_reach_ends_the_process_with_its_place():
    # Catches: a wait inside the system that hangs a whole run with no word of where.
    ran = apart("with bound(0.1, lambda *_: None): wait(20)")                # a handler that raises nothing
    assert ran.returncode == 1 and "Timeout" in ran.stderr and "wait" in ran.stderr  # ended, and it says where
