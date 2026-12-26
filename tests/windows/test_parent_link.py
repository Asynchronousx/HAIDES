"""`windows.parent_link` on any host: the window's lines read by a thread from a pipe of the test's own, with the first
host's cases."""
import asyncio                                                               # the loop it is told on
import os                                                                    # the test's own pipe
import threading                                                             # where each call came from; who is left

import pytest                                                                # the end of a console

from ade.adapters.windows import parent_link                                 # its read, replaced once
from ade.adapters.windows.parent_link import WinParentLink                   # under test
from tests.contract.test_parent_link import URL, Recorder, written           # the first host's parent, and its cases
from tests.fakes.log import FakeLog                                          # what is said


def listened(script, first_line: bool = True, close_after: "float | None" = None) -> list:
    """What a link heard from `script(write_end)`, each call with whether it came on the loop's own thread; the
    descriptor is still open and nobody is left reading at the end. `close_after`: the link is closed so soon."""
    async def body():
        read_fd, write_fd = os.pipe()                                        # the window's pipe, made up
        source = os.fdopen(read_fd, "rb", buffering=0)                       # standard input, stood in for
        calls, link = [], WinParentLink(FakeLog(), out=Recorder(), source=source)  # under test
        heard = lambda what: calls.append((what, threading.current_thread() is threading.main_thread()))  # noqa: E731
        await link.listen(lambda: heard("end"), lambda: heard("address"))    # back at once
        readers = [one for one in threading.enumerate() if one.name == "parent-reads"]  # it waits, or has left
        if first_line:                                                       # the usual order
            link.say_address(URL)                                            # the window's load
        if close_after is not None:                                          # the backend ends first
            await asyncio.sleep(close_after)                                 # a little later
            link.close()                                                     # nothing is heard from here
        await script(write_fd)                                               # the window writes, then closes
        for reader in readers:                                               # one, or none
            await asyncio.to_thread(reader.join, 10)                         # it went to the end
        await asyncio.sleep(0.05)                                            # what it told has its turn
        assert not any(one.is_alive() for one in readers) and os.fstat(read_fd)  # gone; standard input is still open
        source.close()                                                       # the test's own
        return calls
    return asyncio.run(body())


def test_address_lines_ask_other_lines_are_ignored_the_end_ends_once():
    # Catches: a request cut by two reads and lost, another word taken for one, an end told twice, or a call from the
    # reading thread: no use case may run beside the loop.
    calls = listened(lambda fd: written(fd, b"addr", b"ess\nhello\n  address \r\n", b"addresses\naddress"))
    assert calls == [("address", True), ("address", True), ("end", True)]    # the unended last line is not a request


def test_an_address_before_the_first_line_is_ignored():
    # Catches: a page's address made before the backend has its port.
    assert listened(lambda fd: written(fd, b"address\n"), first_line=False) == [("end", True)]  # the end alone


def test_a_closed_link_hears_nothing_more():
    # Catches: a page opened, or a second end, while the backend is already leaving.
    assert listened(lambda fd: written(fd, b"address\n"), close_after=0.0) == []  # neither the line nor the end


def test_a_console_that_is_gone_is_the_end(monkeypatch):
    # Catches: a thread that fails with a traceback and a backend that never hears its window leave.
    def broken(fd: int, size: int) -> bytes:
        """A read of what is not there any more."""
        raise OSError(6, "The handle is invalid")                            # the system's words
    monkeypatch.setattr(parent_link.os, "read", broken)                      # the next one
    assert listened(lambda fd: written(fd, b"never read")) == [("end", True)]  # the clean end


def test_an_end_after_the_loop_is_closed_is_quiet(monkeypatch):
    # Catches: an error on the console while the process is leaving.
    failed = []                                                              # a thread that ended with an error
    monkeypatch.setattr(threading, "excepthook", failed.append)              # said here instead of on the console
    read_fd, write_fd = os.pipe()                                            # the window's pipe
    link = WinParentLink(FakeLog(), out=Recorder(), source=os.fdopen(read_fd, "rb", buffering=0))  # under test
    asyncio.run(link.listen(lambda: pytest.fail("told"), lambda: None))      # the loop is closed here
    reader = next(one for one in threading.enumerate() if one.name == "parent-reads")  # it waits still
    os.close(write_fd)                                                       # the window leaves
    reader.join(10)                                                          # so does the thread
    assert not reader.is_alive() and failed == []                            # without a word
