"""What `tests/conftest.py` gives every test, for the checks that run on the third host: a bound. A test past it ends
its process with every thread's place written out (`__main__` runs one process a file).

And the system's boxes, as on a person's own PC. A program inherits whether they are shown, and what GitHub's machine
starts has them turned off: a start that waits behind one went unseen there."""
import ctypes                                                                # whether a box is shown
import faulthandler                                                          # a timer that needs no signal

import pytest                                                                # the autouse fixture

BOUND_S = 60                                                                 # seconds a test may take


def pytest_configure():
    """Before the first test: a failure is shown in a box, unless who starts a program has said otherwise
    (https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-seterrormode)."""
    ctypes.windll.kernel32.SetErrorMode(0)                                   # what a person's programs have


@pytest.fixture(autouse=True)
def bounded():
    """A test that waits for something that never comes ends the file's run instead of hanging it."""
    faulthandler.dump_traceback_later(BOUND_S, exit=True)                    # from now
    yield                                                                    # the test
    faulthandler.cancel_dump_traceback_later()                               # it ended in time
