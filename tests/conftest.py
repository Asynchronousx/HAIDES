"""Shared test setup: a `claude` that fails is first on the PATH, and one of each other coding CLI the app may run over;
browser tests need `--e2e` (and the tests with real sessions `--e2e-real` as well).

A test that would start a session therefore fails instead of starting one. The fakes are installed when this file is
imported, before any test module, and removed when the run ends.

No test, and no program that one starts, knows of a screen: at a desktop git would open a box there for a login that a
test's own server asks for.
"""
import _thread                                                               # the bound, on a host without SIGALRM
import faulthandler                                                          # that host's last resort
import os                                                                    # the PATH, removing the fakes
import signal                                                                # the bound of a test that waits too long
import tempfile                                                              # the fakes' own folder
import threading                                                             # that host's timer
from pathlib import Path                                                     # files

import pytest                                                                # the autouse bound

CLIS = ("claude", "agy", "codex", "opencode", "pi", "dcode")                 # the names a session would be started by
FAILING = "#!/bin/sh\necho 'a test tried to start {}: refused by tests/conftest.py' >&2\nexit 97\n"  # all it does


def _install_failing_clis() -> Path:
    """Write a failing program for each of `CLIS` into a folder of its own and put that folder first on the PATH."""
    folder = Path(tempfile.mkdtemp(prefix="ade-no-claude-"))                 # outside the repository
    for cli in CLIS:                                                         # each one
        script = folder / cli                                                # the name it is looked for by
        script.write_text(FAILING.format(cli), encoding="utf-8")             # it only fails
        script.chmod(0o755)                                                  # executable, so the PATH lookup finds it
        (folder / f"{cli}.exe").touch()                                      # the third host's: found first, no program
    os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ.get('PATH', '')}"  # first: it wins over the real ones
    return folder                                                            # kept, to remove it at the end


for _name in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "SSH_ASKPASS"):     # the way to a person's screen, and the
    os.environ.pop(_name, None)                                              # program that asks there for a login
FAKE_DIR = _install_failing_clis()                                           # at import: before any test module loads


def pytest_addoption(parser) -> None:
    """`--e2e`: collect the tests marked `browser` (they start headless Chrome). `--e2e-real`: also collect the
    tests marked `real`, which start real Claude Code sessions in a throwaway folder (on a
    person's go). `--shots DIR`: the browser tests save their screenshots there instead of a temporary folder."""
    parser.addoption("--e2e", action="store_true", default=False,            # off by default: the verifier's first line
                     help="collect the tests marked `browser` (headless Chrome over the fake app)")
    parser.addoption("--e2e-real", action="store_true", default=False,       # never in the verifier
                     help="also collect the tests marked `real` (real Claude Code sessions, on a person's go)")
    parser.addoption("--shots", default=None,                                # where a person wants the pictures
                     help="a folder for the browser tests' screenshots (default: the test's temporary folder)")


def pytest_collection_modifyitems(config, items) -> None:
    """Without `--e2e` a test marked `browser` is deselected; without `--e2e-real` a test marked `real` is
    deselected: not collected, and not reported as passed or left out."""
    browser, real = config.getoption("--e2e"), config.getoption("--e2e-real")  # what was asked for
    dropped = [item for item in items if (item.get_closest_marker("browser") is not None and not browser)
               or (item.get_closest_marker("real") is not None and not real)]  # what was not
    if dropped:                                                              # say so in the summary line
        config.hook.pytest_deselected(items=dropped)                         # counted as deselected
        items[:] = [item for item in items if item not in dropped]           # the run goes on without them


BOUND_S = {"real": 1800, "browser": 300}                                     # seconds a test may take; else 60
LAST_S = 30                                                                  # past it, for a wait that hears no timer


@pytest.fixture(autouse=True)
def bounded(request):
    """A test that waits for something that never comes fails after its bound instead of hanging the suite
    (a fake clock's wait has no end of its own). SIGALRM raises in the test's own thread; `by_a_timer` stands in for it
    on a host that has no such signal."""
    bound = next((s for marker, s in BOUND_S.items() if request.node.get_closest_marker(marker)), 60)  # by marker

    def expire(_signum, _frame):
        """The bound is reached."""
        raise TimeoutError(f"the test took more than {bound} s: something it waits for never came")
    if not hasattr(signal, "SIGALRM"):                                       # the third host
        yield from by_a_timer(bound, expire)                                 # the test, bounded another way
        return                                                               # nothing of the signal's to undo
    previous = signal.signal(signal.SIGALRM, expire)                         # this test's handler
    signal.alarm(bound)                                                      # armed
    yield                                                                    # the test
    signal.alarm(0)                                                          # disarmed
    signal.signal(signal.SIGALRM, previous)                                  # as it was


def by_a_timer(bound, expire):
    """The same bound with no SIGALRM: a timer's thread has the test's own thread call `expire`, as if a signal had come
    that nothing sends there (SIGILL). It wakes an event loop's wait; one inside the system (a child's end, a lock) does
    not hear it, and ends the process `LAST_S` later, with every thread's place written out."""
    previous = signal.signal(signal.SIGILL, expire)                          # this test's handler
    timer = threading.Timer(bound, _thread.interrupt_main, (signal.SIGILL,))  # the call, from another thread
    timer.daemon = True                                                      # it holds no process open
    timer.start()                                                            # armed
    faulthandler.dump_traceback_later(bound + LAST_S, exit=True)             # the last resort, armed too
    yield                                                                    # the test
    faulthandler.cancel_dump_traceback_later()                               # both disarmed
    timer.cancel()                                                           # it may have gone off already
    signal.signal(signal.SIGILL, previous)                                   # as it was


def pytest_unconfigure(config) -> None:
    """Remove the failing programs and their folder when the run ends."""
    if FAKE_DIR.exists():                                                    # a second call finds nothing
        for script in FAKE_DIR.iterdir():                                    # each program, by both its names
            os.remove(script)                                                # the file
        os.rmdir(FAKE_DIR)                                                   # then its now empty folder
