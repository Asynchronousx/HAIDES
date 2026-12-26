"""Contract of `adapters.pty_bridge`, against harmless programs (`cat`, `sh`, `sleep`, a small Python child): bytes in
equal bytes out, a resize reaches the program, `on_exit` reports the code after the last output, `close` leaves no
process, no task and no file descriptor. The refusals are checked on the fake too."""
import asyncio                                                               # the pty is read through the loop
import os                                                                    # the descriptor table
import re                                                                    # reading the child's reports
import signal                                                                # what the keys of a terminal send
import sys                                                                   # the Python child

import pytest                                                                # parametrised sides

from ade.adapters import pty_bridge as pty_module                            # its grace, patched per test
from ade.adapters.pty_bridge import Pty, PtyClosed                           # under test
from tests.contract.standins import gone, wait_until                         # a reaped process
from tests.fakes.pty_bridge import FakePty                                   # the same refusals

ENV = {"PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C"}       # a small made-up environment
SIZE_CHILD = (                                                               # reports its size on start, on SIGWINCH, per line
    "import os, signal, sys\n"
    "signal.signal(signal.SIGWINCH, lambda *_: os.write(1, b'winch\\n'))\n"
    "os.write(1, b'ready %d %d\\n' % tuple(os.get_terminal_size(0)))\n"
    "for _ in sys.stdin:\n"
    "    os.write(1, b'size %d %d\\n' % tuple(os.get_terminal_size(0)))\n")


def open_fds() -> set[str]:
    """This process's open descriptors."""
    return set(os.listdir("/dev/fd"))                                        # one entry per descriptor, on every POSIX host


class Seen:
    """What a pty handed on: its output, in order, and its exit, in the order they came."""

    def __init__(self, pty):
        """Listen to both callbacks of `pty`."""
        self.output, self.events = bytearray(), []                           # bytes; ("out", n) and ("exit", code)
        self.at_exit: bytes | None = None                                    # the output as it stood at the exit
        pty.on_output(self._out)                                             # set before `open`
        pty.on_exit(self._exit)                                              # the same

    def _out(self, data: bytes) -> None:
        """Keep the bytes, and when they came."""
        self.output += data                                                  # in order
        self.events.append(("out", len(self.output)))                        # how much had come by then

    def _exit(self, code) -> None:
        """Keep the exit, and the output handed on before it."""
        self.events.append(("exit", code))                                   # in order
        self.at_exit = bytes(self.output) if self.at_exit is None else self.at_exit  # the first exit's view

    async def until(self, condition) -> None:
        """Let the loop run until `condition` holds; fail after a generous bound (never a speed check)."""
        for _ in range(1000):                                                # ten seconds at most
            if condition():                                                  # reached
                return                                                       # done
            await asyncio.sleep(0.01)                                        # the reader gets its turn
        assert condition(), f"not seen within the bound; output so far: {bytes(self.output)[-200:]!r}"


def test_bytes_in_equal_bytes_out():
    """Every byte value, and a payload larger than the kernel's buffer, come back unchanged from `cat` in raw
    mode. Would catch: text decoding, a dropped or reordered byte, or a partial write lost."""
    payload = bytes(range(256)) * 8 + os.urandom(200_000)                    # control bytes, high bytes, a big tail

    async def run():
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output
        await pty.open(["sh", "-c", "stty raw -echo -iexten; printf READY; exec cat"], "/", ENV, 80, 24)
        await seen.until(lambda: b"READY" in seen.output)                    # raw mode is on
        start = seen.output.index(b"READY") + len(b"READY")                  # what cat echoes comes after
        pty.feed_pty(payload)                                                # one call; queued as the kernel takes it
        await seen.until(lambda: len(seen.output) - start >= len(payload))  # all of it back
        assert bytes(seen.output[start:]) == payload                         # unchanged, in order
        await pty.close()                                                    # the hangup ends cat

    asyncio.run(run())


def test_a_resize_reaches_the_program_and_bad_sizes_are_ignored():
    """The child starts at the size given, gets SIGWINCH and reads the new size after `resize`; a zero or
    absurd size is ignored. Would catch: the ioctl on the wrong side, rows and columns swapped, or a zero-size
    container shrinking the session to nothing."""
    async def run():
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output
        await pty.open([sys.executable, "-I", "-c", SIZE_CHILD], "/", ENV, 80, 24)  # reports its size
        await seen.until(lambda: b"ready 80 24" in seen.output)              # the first size
        pty.resize(132, 50)                                                  # a new size
        await seen.until(lambda: b"winch" in seen.output)                    # the signal arrived
        pty.resize(0, 50), pty.resize(132, 0), pty.resize(1001, 10)          # each ignored
        pty.feed_pty(b"\n")                                                  # ask for the size now
        await seen.until(lambda: re.search(rb"size \d+ \d+", seen.output))   # answered
        assert re.findall(rb"size (\d+) (\d+)", seen.output) == [(b"132", b"50")]  # columns, then rows
        await pty.close()                                                    # ended

    asyncio.run(run())


def test_the_keys_of_a_terminal_act_whatever_started_the_app():
    """A child gets Ctrl+C, Ctrl+\\ and Ctrl+Z as every terminal gives them, and the signal of its end, even when this
    process ignores them (as one that a script started with `&`, or with `nohup`, does). Would catch: a shell whose
    programs none of the three can end or stop; one whose programs go on once its terminal is closed."""
    typed = (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP, signal.SIGHUP)   # the three keys; the terminal's end
    before = [signal.signal(one, signal.SIG_IGN) for one in typed]           # as inherited from such a script
    ask = "from signal import *; print(*(getsignal(one) == SIG_IGN for one in (SIGINT, SIGQUIT, SIGTSTP, SIGHUP)))"

    async def run():
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output and exit
        await pty.open([sys.executable, "-I", "-c", ask], "/", ENV, 200, 24)  # says how it stands
        await seen.until(lambda: any(kind == "exit" for kind, _ in seen.events))  # ended
        return seen.at_exit.decode()                                         # what it said
    try:
        said = asyncio.run(run())                                            # one child
    finally:
        for one, old in zip(typed, before):                                  # as it was
            signal.signal(one, old)                                          # this process's own again
    assert said.split() == ["False"] * 4                                     # not one of them ignored


def test_which_process_stands_for_the_child():
    """The child, and the program that it started in its own place, as a small script does; a command in a group of its
    own is another's, and so is a process that has ended. Would catch: what a command says taken for the program's word,
    or a program that nobody believes because a script had started it."""
    start = ("import subprocess, sys\n"
             "one = subprocess.Popen(['sleep', '30'])\n"
             "two = subprocess.Popen(['sleep', '30'], start_new_session=True)\n"
             "print('ready', one.pid, two.pid, flush=True); sys.stdin.readline(); one.kill(); two.kill(); one.wait()\n"
             "print('over', flush=True); sys.stdin.readline()\n")            # the script itself runs on

    async def run():
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output and exit
        assert not pty.is_child(os.getpid())                                 # nothing runs in it yet
        await pty.open([sys.executable, "-I", "-c", start], "/", ENV, 80, 24)
        await seen.until(lambda: re.search(rb"ready \d+ \d+", seen.output))
        placed, apart = map(int, re.search(rb"ready (\d+) (\d+)", seen.output).groups())
        assert [pty.is_child(one) for one in (pty.pid, placed, apart, os.getpid())] == [True, True, False, False]
        pty.feed_pty(b"\n")                                                  # both are ended
        await seen.until(lambda: b"over" in seen.output)
        assert not pty.is_child(placed) and pty.is_child(pty.pid)            # gone; the script is there
        await pty.close()

    asyncio.run(run())


def test_a_shell_says_whether_a_program_runs_in_it():
    """While a command has the terminal, never at the prompt, nor for one in the background. Would catch: a build ended
    unsaid with its shell; a question about every shell whose prompt has a helper of its own."""
    async def run():
        pty = Pty()                                                          # the real pty
        seen, told = Seen(pty), []                                           # its output and exit; each answer
        told.append(pty.busy())                                              # nothing runs in it yet
        await pty.open(["sh", "-i"], "/", {**ENV, "PS1": "made-prompt> "}, 80, 24)
        prompts = lambda n: seen.until(lambda: seen.output.count(b"made-prompt> ") >= n)  # it waits for a command
        await prompts(1)
        told.append(pty.busy())
        pty.feed_pty(b"sleep 30 &\n")                                        # its job goes on behind the prompt
        await prompts(2)
        told.append(pty.busy())
        pty.feed_pty(b"sleep 30\n")
        await seen.until(pty.busy)                                           # in front, or this ends in an error
        pty.feed_pty(b"\x03")                                                # Ctrl+C
        await seen.until(lambda: not pty.busy())
        await pty.close()
        return [*told, pty.busy()]                                           # closed: nothing runs in it
    assert asyncio.run(run()) == [False] * 4


def test_exit_is_reported_once_after_the_last_output_and_feeding_then_is_refused():
    """`on_exit` gets the code once, after the child's last output was handed on; `feed_pty` then raises
    `PtyClosed`; `close` returns the same code. Would catch: an exit drawn before the session's last words, or
    keys silently dropped into a dead pty."""
    async def run():
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output and exit
        await pty.open(["sh", "-c", "printf 'last words'; exit 7"], "/", ENV, 80, 24)
        await seen.until(lambda: ("exit", 7) in seen.events)                 # reaped
        assert b"last words" in seen.at_exit                                 # handed on before the exit was told
        assert [e for e in seen.events if e[0] == "exit"] == [("exit", 7)]   # once
        with pytest.raises(PtyClosed):                                       # nothing reaches a dead pty
            pty.feed_pty(b"x")
        assert await pty.close() == 7                                        # the same code

    asyncio.run(run())


def test_close_leaves_no_process_no_task_and_no_descriptor(monkeypatch):
    """A child (and its child) that ignore the hangup and TERM are killed by the group's KILL; both are gone,
    the loop has no task left and the descriptor table is as before. Would catch: an orphan `claude attach`
    after the pane closed, or a leaked master per attach."""
    monkeypatch.setattr(pty_module, "CLOSE_GRACE_S", 0.3)                    # short graces for the test

    async def run():
        before = open_fds()                                                  # the table before the pty
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output
        await pty.open(["sh", "-c", 'trap "" HUP TERM; sleep 60 & echo "pids $! $$"; wait'], "/", ENV, 80, 24)
        await seen.until(lambda: re.search(rb"pids (\d+) (\d+)", seen.output))  # both pids known
        pids = [int(p) for p in re.search(rb"pids (\d+) (\d+)", seen.output).groups()]  # grandchild, child
        assert await pty.close() == -9                                       # only KILL ended it
        assert asyncio.all_tasks() == {asyncio.current_task()}               # the reaper ended
        assert open_fds() == before                                          # no descriptor left
        return pids                                                          # checked below

    pids = asyncio.run(run())                                                # the loop is closed here
    assert wait_until(lambda: all(gone(pid) for pid in pids))                # both reaped (the grandchild by init)


def test_a_child_that_cannot_start_leaves_no_descriptor():
    """A missing program raises as the system says and closes both sides of the pty.
    Would catch: one leaked master per failed attach."""
    async def run():
        before = open_fds()                                                  # the table before
        with pytest.raises(FileNotFoundError):                               # as raised by the system
            await Pty().open(["/nonexistent/made-up-program"], "/", ENV, 80, 24)
        assert open_fds() == before                                          # nothing left open

    asyncio.run(run())


@pytest.mark.parametrize("which", ["real", "fake"])
def test_refusals_are_the_same_on_both_sides(which):
    """Before `open` and after `close` nothing is fed; a size out of range is refused at `open`; a pty is used
    once; a resize after `close` is ignored. Would catch: a fake that accepts what the real pty refuses."""
    async def run():
        make = Pty if which == "real" else FakePty                           # either side
        with pytest.raises(ValueError):                                      # a zero-size container
            await make().open(["cat"], "/", ENV, 0, 24)
        pty = make()                                                         # a fresh one
        with pytest.raises(PtyClosed):                                       # not open yet
            pty.feed_pty(b"x")
        await pty.open(["cat"], "/", ENV, 80, 24)                            # harmless
        pty.feed_pty(b"x")                                                   # accepted while open
        with pytest.raises(RuntimeError, match="used once"):                 # one child per pty
            await pty.open(["cat"], "/", ENV, 80, 24)
        code = await pty.close()                                             # the hangup ends cat
        with pytest.raises(PtyClosed):                                       # closed
            pty.feed_pty(b"x")
        pty.resize(100, 30)                                                  # ignored, no error
        assert code == -1                                                    # cat ended by the hangup (SIGHUP)

    asyncio.run(run())


def test_fake_records_the_line_bytes_and_sizes_and_plays_the_child():
    """The fake keeps what a use case's test checks (the line and its folder, every byte, every size) and lets it
    play output and the end. Would catch: a fake that cannot show the bytes a pty got or the line a launch ran."""
    async def run():
        pty = FakePty()                                                      # the fake
        heard = Seen(pty)                                                    # both callbacks
        await pty.open(["claude", "attach", "00000001"], "/p/one", {"TERM": "xterm-256color"}, 120, 36)
        pty.feed_pty(b"hi"), pty.resize(100, 30), pty.resize(0, 0)           # one write, one size, one ignored
        pty.emit(b"output"), pty.end(0), pty.end(3)                          # the child speaks, then ends once
        assert (pty.opened.argv, pty.opened.cwd, pty.opened.cols, pty.opened.rows) == (
            ("claude", "attach", "00000001"), "/p/one", 120, 36)
        assert (pty.fed, pty.sizes, bytes(heard.output)) == ([b"hi"], [(100, 30)], b"output")
        assert [e for e in heard.events if e[0] == "exit"] == [("exit", 0)] and await pty.close() == 0

    asyncio.run(run())


def test_hang_up_never_signals_the_childs_group(monkeypatch):
    """`hang_up` closes the master side and sends no signal: a child (and a child of its group, as a supervisor a
    launch started may be) that ignore the hangup run on; `close` on the same kind of child ends both. Would
    catch: a launch's pty closed with TERM and KILL to a group a supervisor may share."""
    monkeypatch.setattr(pty_module, "CLOSE_GRACE_S", 0.3)                    # short graces for the test

    async def run():
        pty = Pty()                                                          # the real pty
        seen = Seen(pty)                                                     # its output
        await pty.open(["sh", "-c", 'trap "" HUP; sleep 60 & echo "pids $! $$"; wait'], "/", ENV, 80, 24)
        await seen.until(lambda: re.search(rb"pids (\d+) (\d+)", seen.output))  # both pids known
        pids = [int(p) for p in re.search(rb"pids (\d+) (\d+)", seen.output).groups()]  # grandchild, child
        assert await pty.hang_up() is None                                   # it runs on: no code yet
        await asyncio.sleep(pty_module.CLOSE_GRACE_S * 3)                    # past the grace: a late signal would land
        alive = [not gone(pid) for pid in pids]                              # neither was signalled, then or since
        assert not any(e[0] == "exit" for e in seen.events)                  # the reaper saw no end either
        for pid in pids:                                                     # the test's own clean-up
            os.kill(pid, 9)                                                  # not the adapter's
        await seen.until(lambda: any(e[0] == "exit" for e in seen.events))  # the reaper saw the end
        return alive, pids                                                   # checked below

    alive, pids = asyncio.run(run())                                         # the loop is closed here
    assert alive == [True, True]                                             # the hangup alone: both ran on
    assert wait_until(lambda: all(gone(pid) for pid in pids))                # and are gone now
