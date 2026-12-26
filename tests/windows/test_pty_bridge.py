"""`windows.pty_bridge` and `windows.pseudoconsole` on any host: a program on a pseudoconsole, from its start to its
end. The machine is made up (`terminals.Terminals`), over real pipes; it waits and refuses where the real one does."""
import asyncio                                                               # the pty is told on the loop
import inspect                                                               # what the half may use
import ntpath                                                                # that system's paths
import os                                                                    # whether a pipe was closed
import threading                                                             # none is left behind

import pytest                                                                # one case per refusal

from ade.adapters import pty_bridge as first_host                            # its grace, and what it says
from ade.adapters.pty_bridge import Pty, PtyClosed                           # the first host's, for the same refusals
from ade.adapters.refusal import Refused                                     # the library missing
from ade.adapters.windows import pseudoconsole, pty_bridge, winapi           # under test
from ade.adapters.windows.pty_bridge import WinPty                           # the same
from tests.windows.standins import failure                                   # the system's own error
from tests.windows.terminals import Terminals                                # a made-up machine

ENV = {"Path": "C:\\made", "TERM": "xterm-256color", "SystemRoot": "C:\\Windows"}  # a small made-up environment


@pytest.fixture
def machine(monkeypatch, tmp_path):
    """The made-up machine; a program `claude` in its one PATH folder; short graces. At the end no thread, no handle and
    no pipe is left."""
    monkeypatch.setattr(first_host, "CLOSE_GRACE_S", 0.1)                    # not the two seconds
    monkeypatch.setattr(pty_bridge, "SETTLES_S", 0)                          # each program is there at once
    monkeypatch.setattr(pty_bridge, "line", lambda argv, env: (ntpath.join(env["PATH"], f"{argv[0]}.exe"), *argv[1:]))
    made, pipes, pipe = Terminals().put(monkeypatch), [], os.pipe            # to look at; every pipe that is made
    pair = lambda: [pipes.append((fd, os.fstat(fd).st_ino)) or fd for fd in pipe()]  # noqa: E731 both ends kept
    monkeypatch.setattr(pseudoconsole.os, "pipe", pair)                      # counted from here
    yield made
    for one in threading.enumerate():                                        # each thread of a terminal
        if one.name.startswith("pty-"):                                      # it is on its way out
            one.join(5)                                                      # so long at most
            assert not one.is_alive(), one.name                              # none is left
    monkeypatch.setattr(pseudoconsole.os, "pipe", pipe)                      # the real one again
    assert made.handles == {} and made.lists == {}, "a handle was kept"      # the child, its thread, the console
    assert not [one for one in made.screens if one.given_up], "not read to its end"  # whatever became of it
    assert not [fd for fd, file in pipes if there(fd, file)], "a pipe was kept"  # both ends of both


def there(fd: int, file: int) -> bool:
    """Whether the descriptor `fd` is open on the same pipe still."""
    try:
        return os.fstat(fd).st_ino == file                                   # its number may be another's by now
    except OSError:                                                          # closed
        return False                                                         # not there


class Seen:
    """What a pty handed on: its output and its end, in the order they came."""

    def __init__(self, pty):
        """Listen to both callbacks of `pty`."""
        self.told = []                                                       # bytes, then a code
        pty.on_output(self.told.append), pty.on_exit(self.told.append)       # set before `open`

    @property
    def drawn(self) -> bytes:
        """All the output so far."""
        return b"".join(one for one in self.told if isinstance(one, bytes))  # in order

    async def until(self, condition) -> None:
        """Let the loop run until `condition` holds."""
        for _ in range(1000):                                                # ten seconds at most
            if condition():                                                  # reached
                return                                                       # done
            await asyncio.sleep(0.01)                                        # the threads get their turn
        assert condition(), self.told[-3:]                                   # not seen


async def opened(machine, tmp_path, *words):
    """(a pty that runs `claude <words>`, what it hands on, its pseudoconsole)."""
    pty = WinPty()                                                           # a fresh one
    seen = Seen(pty)                                                         # both callbacks
    await pty.open(["claude", *words], str(tmp_path), ENV, 100, 30)          # started
    return pty, seen, machine.screens[-1]                                    # to play with


def test_a_program_starts_by_its_full_path_with_its_words_and_a_sorted_environment(machine, tmp_path):
    # Catches: a program looked up in the folder it is started in, words split again at their blanks, an environment the
    # system would read wrong, a program on this process's own streams, or one that inherits «Ctrl+C is ignored».
    async def run():
        pty, _, screen = await opened(machine, tmp_path, "attach", "two words", 'a "quote"')  # three words
        path, line, folder, block = screen.started                           # as the system got them
        assert path == "C:\\made\\claude.exe"                                # by its place alone
        assert line == 'C:\\made\\claude.exe attach "two words" "a \\"quote\\""'  # each one word there
        assert folder == str(tmp_path) and screen.size == (100, 30)          # where, and how large
        assert block == "PATH=C:\\made\0SYSTEMROOT=C:\\Windows\0TERM=xterm-256color\0\0"  # sorted; two zeros at last
        assert machine.said == [(None, False)]                               # what it inherits
        assert pty.pid == screen.program.pid                                 # its number
        screen.ends(0), await pty.close()                                    # ended
        assert pty.pid == screen.program.pid                                 # told apart from others still
    asyncio.run(run())


def test_what_it_writes_comes_in_order_and_its_end_once_and_last(machine, tmp_path):
    # Catches: an end drawn before the session's last words, one told twice, or keys that go nowhere without a word.
    async def run():
        pty, seen, screen = await opened(machine, tmp_path)                  # running
        screen.says(b"one ", "tw\u00f2".encode()[:3]), await seen.until(lambda: seen.drawn)  # a letter cut in two
        screen.last = b" last"                                               # drawn late, once the console is closed
        screen.says("tw\u00f2".encode()[3:]), screen.ends(7)                 # it leaves at once
        await seen.until(lambda: 7 in seen.told)                             # its end was told
        assert seen.drawn == "one tw\u00f2 last".encode()                    # every byte, as it was written
        assert seen.told.index(7) == len(seen.told) - 1                      # then the code, and nothing after it
        assert screen.closed.is_set() and screen.closer == "pty-waits"       # the console is closed, off the loop
        with pytest.raises(PtyClosed, match="nothing was written"):          # it is not there any more
            pty.feed_pty(b"x")
        pty.resize(120, 40)                                                  # nobody to tell (the stand-in would fail)
        assert await pty.close() == 7 == await pty.hang_up()                 # the same code, however often
        assert seen.told.count(7) == 1 and machine.asked == []               # told once; nobody was ended
    asyncio.run(run())


def test_keys_are_typed_in_order_and_as_they_came(machine, tmp_path):
    # Catches: a letter with an accent typed as two wrong ones, keys out of order, or keys lost behind a long text.
    async def run():
        pty, seen, screen = await opened(machine, tmp_path)                  # running
        pieces = [b"h\xc3", b"\xa9", b"\x1b[A", b"", b"\xff\r", b"p" * 300000, b"\x03"]  # a cut letter, a long text
        for piece in pieces:                                                 # as the page sends them
            pty.feed_pty(piece)                                              # never waits
        await seen.until(lambda: len(screen.typed()) == 300009)              # all of them
        assert screen.typed() == b"".join(pieces)                            # in order, unchanged
        screen.ends(0), await pty.close()                                    # ended
    asyncio.run(run())


def test_a_flood_waits_for_the_loop(machine, tmp_path):
    # Catches: a program that prints without end and leaves the window no turn: everything it says would stand in the
    # loop's queue before any click.
    async def run():
        for closes in (False, True):                                         # one that is drawn, one closed meanwhile
            pty, seen, screen = await opened(machine, tmp_path)              # running
            told, tell = [], pty._line._tell                                 # each piece handed to the loop
            pty._line._tell = lambda call, *what: (told.append(what), tell(call, *what))  # counted
            flood = threading.Thread(target=screen.says, args=(b"x" * 65536,) * 40)  # as much as it likes
            flood.start(), threading.Event().wait(0.2)                       # the loop is busy meanwhile
            assert len(told) == pty_bridge.AHEAD                             # so many wait for it, no more
            if closes:                                                       # before the loop's next turn
                assert await pty.close() == 0xC000013A                       # it left
                assert seen.told == [0xC000013A]                             # the screen is cleared: nothing is drawn
                await asyncio.to_thread(flood.join, 10)                      # read to its end all the same
            else:                                                            # nobody closes it
                await asyncio.to_thread(flood.join, 10), screen.ends(0)      # it leaves
                await seen.until(lambda: 0 in seen.told)                     # drawn at last
                assert len(seen.drawn) == 40 * 65536                         # and none was lost
            assert not flood.is_alive()                                      # it was never left waiting
    asyncio.run(run())


def test_a_close_hangs_up_whatever_waits_and_hands_nothing_on_after_it(machine, tmp_path):
    # Catches: a close that waits for keys nobody takes, a screen drawn after the pane was cleared, or a child left
    # behind.
    async def run():
        pty, seen, screen = await opened(machine, tmp_path)                  # running
        pty.feed_pty(b"p" * (1 << 20)), pty.feed_pty(b"nor this")            # more than a pipe holds; one behind it
        await asyncio.sleep(0.05)                                            # the writing thread is in it
        closing = asyncio.create_task(pty.close())                           # asked
        await asyncio.sleep(0)                                               # begun
        assert await closing == 0xC000013A and seen.told == [0xC000013A]     # it left; only its end was told
        assert machine.asked == []                                           # the hangup was enough
        assert screen.closer not in ("MainThread", "pty-reads")              # neither the loop nor who reads it
        pty, seen, screen = await opened(machine, tmp_path)                  # another one
        screen.shared = True                                                 # somebody stays on its console
        pty.feed_pty(b"p" * (1 << 20)), pty.feed_pty(b"nor this")            # the same
        await asyncio.sleep(0.05), await pty.close()                         # the person has left it
        await seen.until(lambda: len(screen.typed()) >= 1 << 20)             # what was on its way arrives
        await asyncio.sleep(0.05)                                            # and nothing after it
        assert b"nor this" not in screen.typed()                             # typed into nobody's hands
        screen.leaves()                                                      # it goes too
    asyncio.run(run())


def test_a_program_is_not_hung_up_in_its_first_moment(machine, tmp_path, monkeypatch):
    # Catches: a person who clicks on while a session is being attached: its program is still coming to its console, is
    # not told, and the next session waits the whole grace for it; a launch that is left so runs on for nobody.
    monkeypatch.setattr(pty_bridge, "SETTLES_S", 0.2)                        # not the one tenth, to be seen

    async def run():
        clock = asyncio.get_running_loop().time                              # of the loop that waits
        for wait in (0, 0.25):                                               # at once; when it has settled
            pty, seen, screen = await opened(machine, tmp_path)              # started
            begun, _ = clock(), await asyncio.sleep(wait)                    # so old
            closing = asyncio.create_task(pty.close())                       # asked
            await asyncio.sleep(0.05)                                        # and a little more
            assert screen.closed.is_set() is (wait > 0)                      # not told yet, or told at once
            assert await closing == 0xC000013A and machine.asked == []       # it left by itself, both times
            assert clock() - begun > 0.19 and seen.told == [0xC000013A]      # never sooner; nothing was drawn
    asyncio.run(run())


def test_a_program_that_stays_after_the_hangup_is_ended_it_alone(machine, tmp_path):
    # Catches: an attach left behind by every close, or the background service it started ended with it.
    async def run():
        pty, seen, screen = await opened(machine, tmp_path)                  # running
        screen.stays = True                                                  # it reads the hangup and goes on
        assert await pty.close() == 1                                        # ended by this app
        assert machine.asked == [("end", screen.program.pid, 1)]             # one process
        assert seen.told == [1]                                              # its end was told
    asyncio.run(run())


def test_who_shares_its_terminal_does_not_hold_up_its_end(machine, tmp_path, monkeypatch):
    # Catches: a pane that shows a session as running, or a close that never comes, while a program it left on its
    # terminal takes its time; or that program's words drawn after the end.
    async def run():
        for closes in (False, True):                                         # it ends by itself; it is closed
            monkeypatch.setattr(pty_bridge, "LAST_WORDS_S", 30 if closes else 0.1)  # not waited for after a close
            pty, seen, screen = await opened(machine, tmp_path)              # running
            screen.shared = True                                             # another one is on its console
            if closes:                                                       # the hangup, which the other one ignores
                assert await pty.close() == 0xC000013A                       # told at once
            else:                                                            # its own end
                screen.says(b"last words"), screen.ends(3)                   # both
                await seen.until(lambda: 3 in seen.told)                     # told, a little later
                assert seen.told == [b"last words", 3]                       # after what it wrote
            told = list(seen.told)                                           # so far
            screen.says(b"a stranger's"), await asyncio.sleep(0.05)          # the other one still draws
            assert seen.told == told                                         # nobody sees it
            screen.leaves()                                                  # the system has let it go
    asyncio.run(run())


def test_a_launch_is_hung_up_and_never_ended(machine, tmp_path):
    # Catches: a session that was just being started ended by this app.
    async def run():
        pty, seen, screen = await opened(machine, tmp_path, "--bg")          # a launch
        screen.stays = True                                                  # it goes on
        assert await pty.hang_up() is None and screen.closed.is_set()        # no code yet; its terminal is gone
        with pytest.raises(PtyClosed):                                       # nothing is typed any more
            pty.feed_pty(b"x")
        assert machine.asked == []                                           # nobody was ended
        screen.says(b"nobody looks"), screen.ends(0)                         # later, by itself
        await seen.until(lambda: seen.told == [0])                           # told even so
    asyncio.run(run())


def test_a_terminal_knows_no_job():
    # Catches: the one thing no terminal may do: a job round an attach or a shell would end, or keep, what a person
    # started in it.
    for module in (pty_bridge, pseudoconsole):                               # the class; the console
        assert "job" not in vars(module) and "Job" not in inspect.getsource(module).replace("No job", "")  # nowhere


def test_a_new_size_is_told_while_the_console_is_there(machine, tmp_path):
    # Catches: columns and rows exchanged, a container of size zero that shrinks the session to nothing, or a console
    # asked while it is being closed: its memory is given back there.
    async def run():
        pty, _, screen = await opened(machine, tmp_path)                     # running
        pty.resize(132, 50), pty.resize(0, 50), pty.resize(132, 1001)        # one it can have, two it cannot
        assert screen.sizes == [(132, 50)]                                   # columns, then rows
        clock = asyncio.get_running_loop().time                              # how long the loop is held
        with pty._line.console._guard:                                       # somebody closes it at this moment
            begun, _ = clock(), pty.resize(90, 20)                           # neither asked
        assert clock() - begun < 1                                           # nor waited for
        assert screen.sizes == [(132, 50)]                                   # as before
        screen.ends(0), await pty.close()                                    # ended
        pty.resize(90, 20)                                                   # the stand-in fails when it is asked
    asyncio.run(run())


def test_every_process_may_speak_for_the_child():
    """Which process started which is not asked on that system."""
    # Catches: a program that a script started, believed on one system only: its sessions could not be opened again.
    assert WinPty().is_child(4321)


def test_a_shell_is_busy_while_a_program_it_started_runs(machine, tmp_path, monkeypatch):
    # Catches: a build ended unsaid with its shell; a refusal of the system that stops the hide itself.
    async def run():
        lists, told = [], [WinPty().busy()]                                  # what the system says next; never opened
        monkeypatch.setattr(pty_bridge, "snapshot", lambda: lists.pop(0)())
        pty, _, screen = await opened(machine, tmp_path)                     # running
        denied = lambda: (_ for _ in ()).throw(OSError("made-up refusal"))
        for processes in (lambda: {pty.pid: 1}, lambda: {pty.pid: 1, 77: pty.pid}, denied):
            lists.append(processes)
            told.append(pty.busy())
        screen.ends(0), await pty.close()                                    # ended: nobody is asked
        return [*told, pty.busy()], lists
    assert asyncio.run(run()) == ([False, False, True, False, False], [])


@pytest.mark.parametrize("make", [Pty, WinPty])
def test_what_the_first_host_refuses_is_refused_in_the_same_words(make, machine, tmp_path):
    # Catches: a refusal its callers cannot read (`OSError`, `ValueError`), or a pty used twice.
    async def run():
        with pytest.raises(ValueError, match="not a terminal size: 0x24"):   # a zero-size container
            await make().open(["claude"], str(tmp_path), ENV, 0, 24)
        pty = make()                                                         # a fresh one
        with pytest.raises(PtyClosed, match="the pty is not open: nothing was written"):  # not open yet
            pty.feed_pty(b"x")
        pty.resize(80, 24)                                                   # ignored
        assert pty.pid is None is await pty.close() is await pty.hang_up()   # never started
        with pytest.raises(FileNotFoundError) as raised:                     # a folder that is not there
            await pty.open(["sh"], str(tmp_path / "gone"), {**ENV, "PATH": "/bin"}, 80, 24)
        assert raised.value.filename == str(tmp_path / "gone")               # named
        with pytest.raises(RuntimeError, match="a Pty is used once: open, then close"):  # one start per pty
            await pty.open(["sh"], str(tmp_path), ENV, 80, 24)
    asyncio.run(run())


def test_a_start_that_fails_says_why_and_leaves_nothing(machine, tmp_path, monkeypatch):
    # Catches: an error its caller does not read as a failed start, a pseudoconsole or a pipe left open by one, a
    # variable that would change the ones after it, or a crash where the library is not installed.
    async def run():
        for machine.refuses, words in ((1260, "the system's error 1260"),    # «blocked by group policy»: its words
                                       (193, "not a program this computer can run: .*claude.exe$")):  # `%1` in them
            pty = WinPty()                                                   # a fresh one
            with pytest.raises(OSError, match=words):                        # said to the person
                await pty.open(["claude"], str(tmp_path), ENV, 80, 24)
            assert pty.pid is None is await pty.close()                      # nothing runs
        assert machine.screens[-1].closed.is_set() and machine.handles == {}  # its console is gone
        machine.none, made = -2147024809, len(machine.screens)               # `E_INVALIDARG`: no console at all
        with pytest.raises(OSError, match="the terminal did not start: the system answered 0x80070057"):  # its number
            await WinPty().open(["claude"], str(tmp_path), ENV, 80, 24)
        for bad in ({"A=B": "x"}, {"": "x"}, {"A": "one\0B=two"}):           # each more than one variable
            with pytest.raises(ValueError, match="not a variable") as raised:  # refused before anything opens
                await WinPty().open(["claude"], str(tmp_path), {**ENV, **bad}, 80, 24)
            assert "two" not in str(raised.value)                            # its value is not said
        assert len(machine.screens) == made                                  # no console for any of them
        monkeypatch.delitem(vars(winapi), "CreatePseudoConsole")             # as on this host: not installed
        with pytest.raises(Refused, match="not available on this system: a terminal"):  # by name
            await WinPty().open(["claude"], str(tmp_path), ENV, 80, 24)
    asyncio.run(run())


def test_a_list_that_is_refused_leaves_nothing(machine, monkeypatch):
    # Catches: a pseudoconsole left open, or a list whose room is gone before it is, when a program cannot be put on it.
    def refused(*_):
        """The system does not take the console."""
        raise failure(winapi.ERROR_INVALID_PARAMETER)                        # its number for it
    monkeypatch.setitem(vars(winapi), "UpdateProcThreadAttribute", refused)  # the second step of three
    console = pseudoconsole.Pseudoconsole(80, 24)                            # there
    with pytest.raises(OSError, match="error 87"):                           # said
        console.start(["C:\\made\\claude.exe"], "C:\\", "A=1\0")
    assert machine.screens[-1].closed.is_set() and machine.lists == {}       # both given back


def test_an_output_that_breaks_off_is_an_end(machine, monkeypatch):
    # Catches: a reading thread that fails, with its words on the console and the pipe left open, when the system says
    # «broken» where it usually says nothing more.
    def broken(fd, most):
        """The system's answer about a pipe whose other side is gone."""
        raise OSError(22, "made up")                                         # as an error
    console = pseudoconsole.Pseudoconsole(80, 24)                            # there
    monkeypatch.setattr(pseudoconsole.os, "read", broken)                    # from here
    assert list(console.output()) == []                                      # no more of it; its pipe is closed
    console.close(), console.no_more_keys()                                  # the rest


def test_an_app_that_has_ended_is_told_nothing(machine, tmp_path):
    # Catches: a thread that fails, with its words on the console, because the loop it speaks to is closed.
    held, failed = {}, []                                                    # kept past the loop; a thread's error
    hook, threading.excepthook = threading.excepthook, failed.append         # said here

    async def run():
        held["pty"], _, held["screen"] = await opened(machine, tmp_path)     # never closed
    asyncio.run(run())                                                       # the loop is closed here
    held["screen"].says(b"nobody hears"), held["screen"].ends(0)             # it goes on, then ends
    for one in threading.enumerate():                                        # they go to their end
        if one.name.startswith("pty-"):                                      # one of the three
            one.join(5)                                                      # each leaves
    threading.excepthook = hook                                              # as before
    assert failed == [] and held["screen"].closed.is_set()                   # without a word
    held["pty"]._line.child.close()                                          # what the end on the loop does
