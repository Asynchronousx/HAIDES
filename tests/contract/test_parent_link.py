"""Contract of `adapters.parent_link`: the `ADDRESS` line, written whole from any thread; a parent
that is gone; the parent's lines read through the event loop on a pipe of the test's own (never this process's
standard input); which standard inputs the loop can read. Every stream here is made by the test."""
import asyncio                                                               # the loop that reads
import json                                                                  # a window as it is told
import os                                                                    # the test's own pipes
import socket                                                                # a socket as standard input
import threading                                                             # two writers at once
import time                                                                  # a writer that takes its time

import pytest                                                                # an expected refusal

from ade.adapters.parent_link import ParentLink, readable                    # under test
from tests.fakes.log import FakeLog                                          # what is said

URL = "http://127.0.0.1:1/made-up-code"                                      # a made-up one-time address


class Recorder:
    """A stream that keeps each `write` call apart, flags a write entered while another runs, and counts flushes."""

    def __init__(self, pause_s: float = 0.0, fails: bool = False):
        """`pause_s` inside each write widens the window two writers could share; `fails` raises a broken pipe."""
        self.writes, self.flushes, self.overlaps = [], 0, 0                  # what happened
        self._pause_s, self._fails, self._inside = pause_s, fails, 0         # how it behaves; writers inside

    def write(self, text: str) -> int:
        """One call, kept whole; a broken pipe when the parent is gone."""
        if self._fails:                                                      # the parent's end is closed
            raise BrokenPipeError(32, "Broken pipe")                         # as the system says
        self._inside += 1                                                    # one more writer inside
        self.overlaps += self._inside > 1                                    # another one was inside too
        time.sleep(self._pause_s)                                            # a slow pipe
        self.writes.append(text)                                             # kept whole
        self._inside -= 1                                                    # out
        return len(text)                                                     # all of it

    def flush(self) -> None:
        """Counted."""
        self.flushes += 1                                                    # one more


def test_one_address_is_one_write_of_the_whole_line_then_a_flush():
    # Catches: `print`, which writes the text and its line end in two calls, or a line left in
    # a buffer the parent never sees.
    out = Recorder()                                                         # the parent's end
    ParentLink(FakeLog(), out=out).say_address(URL)                          # one line
    assert out.writes == [f"ADDRESS {URL}\n"] and out.flushes == 1           # whole, then out


def test_what_an_end_would_cost_is_a_line_of_its_own_kind():
    # Catches: a number that reaches the parent in a line it takes for an address, or stays in a buffer.
    out = Recorder()                                                         # the parent's end
    link = ParentLink(FakeLog(), out=out)                                    # under test
    link.say_losing(2), link.say_losing(0)                                   # work, then none
    assert out.writes == ["LOSING 2\n", "LOSING 0\n"] and out.flushes == 2   # whole, each out at once


def test_who_waits_for_the_person_is_a_line_of_its_own_kind():
    # Catches: the number of those who wait taken for the number of those who would lose something.
    out = Recorder()                                                         # the parent's end
    link = ParentLink(FakeLog(), out=out)                                    # under test
    link.say_need_you(2), link.say_need_you(0)                               # two, then none
    assert out.writes == ["NEED_YOU 2\n", "NEED_YOU 0\n"] and out.flushes == 2  # whole, each out at once


def test_a_parent_gone_hears_no_number_either():
    # Catches: a broken pipe raised into the read of the rows, which would end the list.
    log = FakeLog()                                                          # what is said
    link = ParentLink(log, out=Recorder(fails=True))                         # the parent closed its end
    link.say_losing(1), link.say_address(URL), link.say_losing(0)            # dropped, no error
    assert log.events == [("parent.gone", {"error": "BrokenPipeError"})]     # once


def test_two_threads_writing_at_once_never_share_a_line():
    # Catches: a link called from worker threads (`open-window` and a clicked link run through `asyncio.to_thread`)
    # whose lines interleave, so that the parent reads half an address.
    out, gate = Recorder(pause_s=0.002), threading.Barrier(2)                # a slow pipe widens the race
    link = ParentLink(FakeLog(), out=out)                                    # under test

    def writer(tag: str) -> None:
        """Twenty lines of its own, started with the other thread."""
        gate.wait(10)                                                        # both at once
        for i in range(20):                                                  # each one whole
            link.say_address(f"http://127.0.0.1:1/{tag}{i}")                 # from this thread
    threads = [threading.Thread(target=writer, args=(tag,)) for tag in ("a", "b")]  # two at once
    for t in threads:                                                        # started together
        t.start()
    for t in threads:                                                        # both done
        t.join(10)
    assert out.overlaps == 0 and len(out.writes) == 40                       # never two inside a write
    assert all(w.startswith("ADDRESS http://127.0.0.1:1/") and w.endswith("\n") and w.count("\n") == 1
               for w in out.writes)                                          # every write a whole line


def test_a_parent_gone_drops_the_line_and_is_said_once():
    # Catches: a broken pipe raised into `open-window` (answered as a failure), or a log line per address.
    log = FakeLog()                                                          # what is said
    link = ParentLink(log, out=Recorder(fails=True))                         # the parent closed its end
    link.say_address(URL)                                                    # dropped, no error
    link.say_address(URL)                                                    # dropped again, nothing said
    assert log.events == [("parent.gone", {"error": "BrokenPipeError"})]     # once, never the address


@pytest.mark.parametrize("url", ["", "http://127.0.0.1:1/a b", "http://127.0.0.1:1/a\nADDRESS http://x/y"])
def test_an_address_that_would_break_the_line_is_refused(url):
    # Catches: a second, forged `ADDRESS` line carried inside one address.
    out = Recorder()                                                         # nothing may reach it
    with pytest.raises(ValueError, match="no space and no control character"):
        ParentLink(FakeLog(), out=out).say_address(url)
    assert out.writes == []                                                  # nothing written


def listened(script, ask_first: bool = False):
    """A `ParentLink` reading the read end of a pipe of the test's: `script(write_end)` plays the parent; the
    callbacks' calls, whether the read end was given back blocking, and whether it is still open."""
    async def body():
        read_fd, write_fd = os.pipe()                                        # the parent's pipe, made up
        source, ended = os.fdopen(read_fd, "rb", buffering=0), asyncio.Event()  # standard input, stood in for
        calls, link = [], ParentLink(FakeLog(), out=Recorder(), source=source)  # under test
        await link.listen(lambda: (calls.append("end"), ended.set()), lambda: calls.append("address"))
        if not ask_first:                                                    # the usual order: the first line out
            link.say_address(URL)                                            # the window's load
        await script(write_fd)                                               # the parent writes, then closes
        await asyncio.wait_for(ended.wait(), 10)                             # the end of the input was heard
        await asyncio.sleep(0.05)                                            # the reader's close has run
        blocking = os.get_blocking(read_fd)                                  # the flag, on the test's descriptor
        source.close()                                                       # the test's own copy
        return calls, blocking
    return asyncio.run(body())


async def written(fd: int, *chunks: bytes) -> None:
    """Write each chunk with a pause between them, then close the write end."""
    for chunk in chunks:                                                     # in order
        os.write(fd, chunk)                                                  # as a parent would
        await asyncio.sleep(0.02)                                            # read apart
    os.close(fd)                                                             # the end of the input


def test_address_lines_ask_other_lines_are_ignored_the_end_ends_once():
    # Catches: a request split across two reads missed, another word taken for a request, an end heard twice, or the
    # descriptor left non-blocking after the end (a terminal would be left so).
    calls, blocking = listened(lambda fd: written(fd, b"addr", b"ess\nhello\n  address \r\n", b"addresses\naddress"))
    assert calls == ["address", "address", "end"] and blocking               # the unended last line is not a request


def test_an_address_before_the_first_line_is_ignored():
    # Catches: a fresh address minted before the backend is bound (its port still 0), printed as the window's load.
    calls, _ = listened(lambda fd: written(fd, b"address\n"), ask_first=True)  # no line said yet
    assert calls == ["end"]                                                  # ignored, then the end


def test_close_gives_the_descriptor_back_blocking_and_keeps_it_open():
    # Catches: standard input itself closed by the reader (fd 0 would be reused by the next file opened), or left
    # non-blocking after a stop by a signal.
    async def body():
        read_fd, write_fd = os.pipe()                                        # the parent's pipe, made up
        source = os.fdopen(read_fd, "rb", buffering=0)                       # standard input, stood in for
        link = ParentLink(FakeLog(), out=Recorder(), source=source)          # under test
        await link.listen(lambda: None, lambda: None)                        # reading
        link.close()                                                         # the stop
        await asyncio.sleep(0.05)                                            # the reader's close has run
        state = os.get_blocking(read_fd), os.fstat(read_fd) is not None      # blocking; still open
        source.close(), os.close(write_fd)                                   # the test's own
        return state
    assert asyncio.run(body()) == (True, True)


def test_readable_inputs_are_a_pipe_a_socket_a_terminal_only(tmp_path):
    # Catches: `/dev/null` or a file accepted, then served forever (no end ever comes) or a
    # traceback inside the loop; an input closed at the start crashing instead of being refused.
    read_fd, write_fd = os.pipe()                                            # a pipe
    one, two = socket.socketpair()                                           # a socket
    master, slave = os.openpty()                                             # a terminal
    plain = tmp_path / "input.txt"                                           # a regular file
    plain.write_text("address\n", encoding="utf-8")
    with os.fdopen(read_fd, "rb") as pipe, os.fdopen(slave, "rb") as tty, open(os.devnull, "rb") as null, \
            plain.open("rb") as file, one.makefile("rb") as sock:
        assert readable(pipe) and readable(sock) and readable(tty)           # the loop reads these
        assert not readable(null) and not readable(file) and not readable(_Closed())  # never at its end; refused
    os.close(write_fd), os.close(master), one.close(), two.close()           # the test's own


class _Closed:
    """An input with no descriptor (standard input closed at the start)."""

    def fileno(self) -> int:
        """As a closed stream answers."""
        raise ValueError("I/O operation on closed file")                     # no descriptor


def test_the_windows_there_are_to_be_and_the_one_to_raise_are_a_line_each():
    # Catches: a title with a line break or another script's letters that breaks the line in two for the parent.
    out = Recorder()                                                         # the parent's end
    link = ParentLink(FakeLog(), out=out)                                    # under test
    said = [{"id": "madeup/00000001", "title": "a «name»\nof two lines"}]    # as a person may write one
    link.say_apart(said), link.say_raise("madeup/00000001"), link.say_raise(""), link.say_apart([])
    first, *rest = out.writes                                                # whole lines
    assert first.startswith("APART ") and first.count("\n") == 1 and first.isascii()  # one line, whatever it holds
    assert json.loads(first[6:]) == said                                     # read back as it was
    assert rest == ['RAISE "madeup/00000001"\n', 'RAISE ""\n', "APART []\n"] and out.flushes == 4


def test_the_parents_word_that_a_window_closed_is_told_by_its_id():
    # Catches: a window's end that nobody hears of; a stray line that ends a session's window, or the reader.
    async def body():
        reader, writer = os.pipe()                                           # the parent's end is ours
        told, ended = [], asyncio.Event()                                    # what was told; the end
        link = ParentLink(FakeLog(), out=Recorder(), source=os.fdopen(reader, "rb"))  # under test
        link.use_closed(told.append)                                         # as the launcher does
        await link.listen(ended.set, lambda: None)                           # reads from now on
        os.write(writer, b'closed "one"\nclosed\nclosed {"id": 1}\nclosed "\nclosed "two"\nclosing "three"\n')
        os.close(writer)                                                     # and its end
        await asyncio.wait_for(ended.wait(), 5)                              # everything was read
        assert told == ["one", "two"]                                        # the two that name one
        link.close()                                                         # given back
    asyncio.run(body())


def test_the_parents_word_that_a_person_closed_a_window_is_told_apart_from_one_that_is_gone():
    # Catches: a session hidden because its window died, or given back to the list when its person closed it.
    async def body():
        reader, writer = os.pipe()                                           # the parent's end is ours
        gone, hidden, ended = [], [], asyncio.Event()                        # what was told; the end
        link = ParentLink(FakeLog(), out=Recorder(), source=os.fdopen(reader, "rb"))  # under test
        link.use_closed(gone.append)                                         # as the launcher does
        link.use_hide(hidden.append)
        await link.listen(ended.set, lambda: None)                           # reads from now on
        os.write(writer, b'hide "one"\nhide\nhide 7\nhides "x"\nclosed "two"\nhide "three"\n')
        os.close(writer)                                                     # and its end
        await asyncio.wait_for(ended.wait(), 5)                              # everything was read
        assert (hidden, gone) == (["one", "three"], ["two"])                 # each to its own
        link.close()                                                         # given back
    asyncio.run(body())
