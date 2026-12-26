"""The bound of a test on the real system: the one thing `tests/unit/test_bound.py` cannot show elsewhere."""
import asyncio                                                               # a loop with nothing to do
import contextlib                                                            # the fixture's two halves round a wait

import pytest                                                                # the error that is awaited

from tests import conftest                                                   # under test


def expire(_signum, _frame):
    """The bound is reached, as the fixture says it."""
    raise TimeoutError("the bound")                                          # in the thread that waits


def test_a_loop_that_waits_for_nothing_is_woken():
    # Catches: a suite that hangs on this host at the first test whose event never comes.
    with contextlib.contextmanager(conftest.by_a_timer)(0.05, expire):       # armed for a moment
        with pytest.raises(TimeoutError, match="the bound"):                 # raised where it waits
            asyncio.run(asyncio.Event().wait())                              # nothing will ever set it
