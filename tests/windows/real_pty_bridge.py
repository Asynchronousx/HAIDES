"""`windows.pty_bridge` on the real system: a Python program on a pseudoconsole, its size, its keys, its last words, its
end; what a close ends and what it leaves; a flood. What is measured is printed: it is part of the answer."""
import asyncio                                                               # the pty is told on the loop
import ctypes                                                                # two things nobody else asks the system
import os                                                                    # this process's own environment
import re                                                                    # what the program reports
import subprocess                                                            # an app of its own
import sys                                                                   # this interpreter
import time                                                                  # how long each thing takes
from pathlib import Path                                                     # what a program wrote

from ade.adapters.windows import process, run, winapi                        # who is still there; the other start
from ade.adapters.windows.pty_bridge import WinPty                           # under test
from tests.windows.processes import running                                  # which programs run

ROOT = Path(__file__).resolve().parents[2]                                   # where `ade` is imported from
ENV = {name: value for name, value in os.environ.items()} | {"TERM": "xterm-256color", "PYTHONUTF8": "1"}  # as given
ASKS = b"\x1b[c"                                                             # what the console itself asks first
IS = b"\x1b[?62;4;22c"                                                       # what a terminal answers
SIZES = ("import os, sys\n"                                                  # its size, its two sides, its folder
         "print('at', *os.get_terminal_size(), sys.stdin.isatty(), sys.stdout.isatty(), os.getcwd(), flush=True)\n"
         "for line in sys.stdin:\n"                                          # a line asks for the size again
         "    print('GOT', ascii(line.strip()), *os.get_terminal_size(), flush=True)\n"
         "    if line.strip() == 'end': break\n"
         "print('last words', flush=True); sys.exit(7)\n")
WAITS = ("import time\nprint('ready', flush=True)\ntry: time.sleep(60)\n"    # until a key interrupts it
         "except KeyboardInterrupt: print('INTERRUPTED', flush=True)\n")
STAYS = ("import ctypes, os, subprocess, sys, time\n"                        # it reads the hangup and does not leave
         "keep = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)(lambda kind: time.sleep(60) or 1)\n"
         "ctypes.windll.kernel32.SetConsoleCtrlHandler(keep, 1)\n"           # for every event of the console
         "line = [sys.executable, '-c', 'import time; time.sleep(60)']\n"    # another one, started as it is told
         "left = subprocess.Popen(line, creationflags=int(sys.argv[1]))\n"
         "print('pids', os.getpid(), left.pid, flush=True)\ntime.sleep(60)\n")
STATES = ("import ctypes, os, sys\n"                                         # it says its state, then asks a question
          "keys = ctypes.windll.kernel32.GetStdHandle(-10)\n"                # reads each key as it is typed, no line
          "ctypes.windll.kernel32.SetConsoleMode(keys, 0x0200)\n"            # and a sequence of keys as one
          "for said in sys.argv[1:]: os.write(1, bytes.fromhex(said))\n"
          "got = b''\nwhile not got.endswith(b'\\x1b\\\\'): got += os.read(0, 200)\n"
          "print('GOT', got.hex(), flush=True)\n")
FLOOD = ("import sys\nline = '\u256d' * 79 + '\\n'\n"                        # three bytes each
         "print('ready', flush=True)\nsys.stdin.readline()\n"
         "for n in range(int(sys.argv[1])): sys.stdout.write(line)\nprint('DONE', flush=True)\nsys.stdin.readline()\n")


class Seen:
    """What a pty handed on, with the time of each thing; it answers the console's question, as a terminal does."""

    def __init__(self, pty, answers=True):
        """Listen to both callbacks of `pty`."""
        self.pty, self.answers, self.begun = pty, answers, time.monotonic()  # from now
        self.output, self.code, self.after_end, self.first = bytearray(), [], 0, []  # in order; the first chunks
        pty.on_output(self._out), pty.on_exit(self.code.append)              # set before `open`

    def _out(self, data: bytes) -> None:
        """Keep the bytes; answer."""
        self.first += [(round(self.at(), 2), bytes(data[:80]))] if len(self.first) < 6 else []  # with their time
        self.after_end += bool(self.code)                                    # a chunk after the end is a fault
        self.output += data                                                  # in order
        if self.answers and ASKS in data:                                    # it waits for this
            self.pty.feed_pty(IS)                                            # at once

    def at(self) -> float:
        """Seconds since it began."""
        return time.monotonic() - self.begun                                 # of this process's clock

    async def until(self, wanted: "bytes | None", seconds: float = 20.0) -> float:
        """Wait for `wanted` in the output, or for the end (None); when it came."""
        while not (self.code if wanted is None else wanted in self.output):  # not yet
            assert self.at() < seconds, (wanted, bytes(self.output[-300:]), self.code)  # bounded
            await asyncio.sleep(0.005)                                       # the loop's turn
        return self.at()                                                     # then


class Beat:
    """The longest time the loop was held, measured by a task that wants a turn every 5 ms."""

    async def __aenter__(self):
        """Begin."""
        self.longest, self._task = 0.0, asyncio.create_task(self._run())     # nothing yet
        return self                                                          # to ask at the end

    async def __aexit__(self, *_):
        """End."""
        self._task.cancel()                                                  # enough

    async def _run(self) -> None:
        """A turn every 5 ms, and how late each one was."""
        while True:                                                          # until it is ended
            before = time.monotonic()                                        # now
            await asyncio.sleep(0.005)                                       # the turn
            self.longest = max(self.longest, time.monotonic() - before - 0.005)  # how late


async def opened(script, *words, cwd=None, answers=True, size=(100, 30)):
    """(a pty that runs `script` in this interpreter, what it hands on)."""
    pty = WinPty()                                                           # a fresh one
    seen = Seen(pty, answers)                                                # both callbacks
    await pty.open([sys.executable, "-X", "utf8", "-c", script, *map(str, words)], cwd or str(ROOT), ENV, *size)
    return pty, seen                                                         # running


def there(pid: int) -> bool:
    """Whether the process `pid` runs."""
    held = process.held(pid)                                                 # none, or its handle
    if held is None:                                                         # no such process
        return False                                                         # gone
    with held:                                                               # given back
        return held.runs()                                                   # or a handle keeps its number


def end(pid: int) -> None:
    """End a process this file started."""
    if (held := process.held(pid, process.ASK | winapi.TERMINATE)) is not None:  # it is there
        with held:                                                           # given back
            held.end()                                                       # at once


def test_its_size_its_keys_its_last_words_and_its_code(tmp_path):
    # Catches: text garbled on the way, a size that never arrives, an end before the last words, or a wrong code.
    async def run():
        async with Beat() as beat:                                           # is the loop held?
            pty, seen = await opened(SIZES, cwd=str(tmp_path).replace("\\", "/"))  # a folder with the other slashes
            opened_in = beat.longest                                         # by the start
            ready = await seen.until(b"at ")                                 # its first words
            await seen.until(str(tmp_path).encode())                         # where it runs, as the system writes it
            assert b"at 100 30 True True" in seen.output                     # the size, and a terminal on both sides
            pty.feed_pty("h\u00e9llo \u20ac \U0001f600\r".encode())          # three widths of a character
            await seen.until(rb"GOT 'h\xe9llo \u20ac \U0001f600' 100 30")    # as it was typed
            pty.resize(132, 50), pty.feed_pty(b"again\r")                    # a new size, then ask
            await seen.until(b"GOT 'again' 132 50")                          # columns, then rows
            asked = seen.at()                                                # now
            pty.feed_pty(b"end\r")                                           # its end
            took = await seen.until(None) - asked                            # told after
            print(f"first words after {ready:.2f} s; end told {took:.2f} s after it was asked; the loop held "
                  f"{opened_in * 1000:.0f} ms by the start, {beat.longest * 1000:.0f} ms at most")
            assert seen.code == [7] and b"last words" in seen.output and not seen.after_end  # in that order, once
            assert await pty.close() == 7                                    # the same
    asyncio.run(run())


def test_what_the_console_asks_first_and_how_long_it_waits_for_an_answer():
    # Catches nothing: what a terminal is asked before anything is shown, and what it costs not to answer.
    async def run():
        for answers in (True, False):                                        # a terminal that answers, and none
            pty, seen = await opened(WAITS, answers=answers)                 # one program
            at = await seen.until(b"ready")                                  # its first words
            print(f"answered: {answers}; first words after {at:.2f} s; chunks: {seen.first}")
            await pty.close()                                                # ended
    asyncio.run(run())


def test_status_messages_pass_whole_in_both_directions():
    # Catches: a console that eats, cuts or changes what a program says about its state (OSC 7501), or an answer that
    # does not reach it: the list would show every session of that terminal without a state.
    said = [b"\x1b]7501;state=working:app=test\x1b\\", b"\x1b]7501;state=blocked:kind=permission\x07",
            b"\x1b]2;a title\x07", b"\x1b]7501;?\x07"]                       # both ends; a title; the question
    answer = b"\x1b]7501;?:states=idle,working,done,blocked,error:kinds=permission,question,auth\x1b\\"  # the app's

    async def run():
        pty, seen = await opened(STATES, *(one.hex() for one in said))       # it says all four
        at = [await seen.until(one) for one in said]                         # each as it was said, byte for byte
        pty.feed_pty(answer)                                                 # typed
        await seen.until(b"GOT "), await seen.until(None)                    # it leaves by itself
        got = re.sub(rb"\s", b"", bytes(seen.output).split(b"GOT ")[1])      # a long line may be cut in two
        print(f"the messages came after {', '.join(f'{one:.2f}' for one in at)} s; in order: {at == sorted(at)}")
        assert answer.hex().encode() in got, got                             # every byte
    asyncio.run(run())


def test_ctrl_c_reaches_a_program_also_when_this_process_ignores_it():
    # Catches: a terminal where Ctrl+C does nothing: a backend started apart ignores it, and so would every child.
    script = ("import asyncio, sys\nsys.path.insert(0, sys.argv[1])\n"       # the check itself, in a process apart
              "from tests.windows import real_pty_bridge\nasyncio.run(real_pty_bridge.ctrl_c(sys.argv[2]))\n")
    apart = winapi.CREATE_NEW_PROCESS_GROUP | winapi.CREATE_NO_WINDOW        # as the app starts a backend
    for how, wanted in (("as it is", "INTERRUPTED True"), ("without the call", "INTERRUPTED False")):  # and why
        done = subprocess.run([sys.executable, "-c", script, str(ROOT), how], cwd=ROOT, capture_output=True, text=True,
                              timeout=60, creationflags=apart)               # bounded
        print(f"Ctrl+C {how}: {done.stdout.strip()}")                        # said for both
        assert done.returncode == 0 and wanted in done.stdout, done          # it got there; it would not have


async def ctrl_c(how: str) -> None:
    """In a process that ignores Ctrl+C: whether a program on its terminal is interrupted by it."""
    if how == "without the call":                                            # what this process does not undo then
        winapi.SetConsoleCtrlHandler = lambda handler, ignore: None          # found before the table is asked
    pty, seen = await opened(WAITS)                                          # it waits
    await seen.until(b"ready")                                               # it is there
    pty.feed_pty(b"\x03")                                                    # the key
    await asyncio.sleep(1.5)                                                 # as long as it needs
    print("INTERRUPTED", b"INTERRUPTED" in seen.output, seen.code)           # read by the check above
    await pty.close()                                                        # ended, whatever it heard


def test_a_close_ends_the_program_and_what_shares_its_terminal():
    # Catches: a program left behind by every close, or a close that holds the window.
    async def run():
        async with Beat() as beat:                                           # is the loop held?
            pty, seen = await opened(WAITS)                                  # one that leaves at the hangup
            await seen.until(b"ready")                                       # it is there
            begun = time.monotonic()                                         # asked
            code, pid = await pty.close(), pty.pid                           # its end
            print(f"a close took {time.monotonic() - begun:.2f} s, code {code:#x}, the loop held "
                  f"{beat.longest * 1000:.0f} ms")
            assert not there(pid) and code not in (None, 0)                  # gone
            pty, seen = await opened(STAYS, 0)                               # one that does not, and its child
            await seen.until(b"pids")                                        # both are there
            await asyncio.sleep(0.2)                                         # the whole line
            own, left = map(int, re.search(rb"pids (\d+) (\d+)", seen.output).groups())  # who they are
            begun = time.monotonic()                                         # asked
            code = await pty.close()                                         # its end, by force
            print(f"a program that stays was ended after {time.monotonic() - begun:.2f} s, code {code}")
            assert code == 1 and not there(own)                              # by this app
            await asyncio.sleep(1)                                           # the other one got the hangup too
            assert not there(left)                                           # it shared the terminal
            assert beat.longest < 0.5, beat.longest                          # and the window went on
    asyncio.run(run())


def test_what_left_the_terminal_outlives_it():
    # Catches: a background service ended with the terminal of the attach or the launch that started it.
    async def run():
        for how, flags in (("no window", 0x08000200), ("no console", 0x00000208)):  # two ways to leave a terminal
            for ends in ("hang_up", "close"):                                # a launch; an attach
                pty, seen = await opened(STAYS, flags)                       # one that starts another
                await seen.until(b"pids")                                    # both are there
                await asyncio.sleep(0.2)                                     # the whole line
                left = int(re.search(rb"pids (\d+) (\d+)", seen.output).group(2))  # the other
                await getattr(pty, ends)()                                   # its terminal goes
                await asyncio.sleep(1)                                       # as long as the system would take
                alive = there(left)                                          # still
                end(left), end(pty.pid)                                      # this test's own
                print(f"started with {how}: alive {alive} after {ends}")     # said for both
                assert alive                                                 # it goes on
    asyncio.run(run())


def test_a_flood_is_drawn_whole_and_a_close_in_the_middle_of_one_is_quick():
    # Catches: a loop with no turn left while a program prints, or a close that never comes while it does.
    async def run():
        async with Beat() as beat:                                           # is the loop held?
            pty, seen = await opened(FLOOD, 20000)                           # 1.6 million characters
            await seen.until(b"ready")                                       # it waits for a key
            begun = seen.at()                                                # now
            pty.feed_pty(b"\r")                                              # go
            took = await seen.until(b"DONE", 60) - begun                     # all of it
            text = seen.output.decode("utf-8", "replace")                    # as a terminal reads it
            print(f"{len(seen.output) / 1e6:.1f} MB in {took:.2f} s; {text.count(chr(0xFFFD))} characters lost of "
                  f"{text.count(chr(0x256D))}; the loop held {beat.longest * 1000:.0f} ms")
            pty.feed_pty(b"\r"), await pty.close()                           # ended
            pty, seen = await opened(FLOOD, 10 ** 7)                         # one that does not end
            await seen.until(b"ready"), pty.feed_pty(b"\r")                  # go
            await asyncio.sleep(1)                                           # in the middle
            beat.longest, begun = 0.0, time.monotonic()                      # from now
            code = await pty.close()                                         # ended
            print(f"a close in the middle of a flood took {time.monotonic() - begun:.2f} s, code {code}, the loop held "
                  f"{beat.longest * 1000:.0f} ms")
            assert not there(pty.pid) and time.monotonic() - begun < 5       # gone, soon
    asyncio.run(run())


def test_a_terminal_closed_before_its_program_is_there_is_gone_at_once():
    # Catches: a program that comes to a console which is gone: it never hears of its end and runs on, and every close
    # as quick as that takes the whole grace. A person clicks through sessions as fast as that.
    async def run():
        took = []                                                            # each close
        for wait in (0, 0, 0, 0.001, 0.002, 0.005, 0.01, 0.02, 0.03) * 3:    # at once, and a little later
            pty, _ = await opened(WAITS)                                     # one
            await asyncio.sleep(wait)                                        # it is on its way
            begun = time.monotonic()                                         # asked
            await pty.close()                                                # gone
            took.append(time.monotonic() - begun)                            # so long
            assert not there(pty.pid)                                        # and nobody is left
        print(f"closes of a starting program took {max(took):.2f} s at most, {sum(took) / len(took):.3f} s on average")
        assert max(took) < 1.0, took                                         # never the whole grace
    asyncio.run(run())


def test_many_terminals_leave_nothing_behind():
    # Catches: a handle, a thread or a console program more at each terminal that was opened and closed; or a loop that
    # stands still for ever at one of them, as it did with the package's own class (`windows.pseudoconsole` says why).
    import threading                                                         # this process's threads
    counted = ctypes.c_uint32()                                              # the answer's place

    def handles() -> int:
        """This process's open handles."""
        ctypes.windll.kernel32.GetProcessHandleCount(ctypes.c_void_p(-1), ctypes.byref(counted))  # this process
        return counted.value                                                 # as the system counts

    async def run():
        for _ in range(3):                                                   # what is loaded once
            pty, seen = await opened(WAITS)                                  # one
            await seen.until(b"ready")                                       # it is there
            assert hosts(), "a count that sees none"                         # it would say so of any number
            await pty.close()                                                # gone
        before, consoles, begun = handles(), hosts(), time.monotonic()       # from here
        for _ in range(150):                                                 # as fast as a person cannot
            pty, seen = await opened(WAITS)                                  # one
            await seen.until(b"ready"), await pty.close()                    # opened and closed
        took = time.monotonic() - begun                                      # all of them
        await asyncio.sleep(0.5)                                             # the last threads leave
        print(f"150 terminals in {took:.1f} s; handles {before} then {handles()}; console programs {consoles} then "
              f"{hosts()}; threads {[one.name for one in threading.enumerate()]}")
        assert handles() - before < 75 and hosts() <= consoles               # not even one for two terminals
        assert not [one for one in threading.enumerate() if one.name.startswith("pty-")]  # nor a thread
    asyncio.run(run())


def hosts() -> int:
    """How many console programs of a pseudoconsole run on this machine."""
    return sum(name == "OpenConsole.exe" for _, name in running().values())  # as the system lists them


def test_a_file_that_is_no_program_is_an_error_at_once(tmp_path):
    # Catches: the app standing still behind a box of the system's until somebody answers it, once at every read of the
    # list, when `claude.exe` is broken: this test would never come to its end.
    (tmp_path / "made.exe").write_bytes(b"no program at all")                # a file with the right name
    path, where = str(tmp_path / "made.exe"), str(tmp_path)                  # by its full path
    for how, start in (("in a terminal", lambda: WinPty().open([path], where, ENV, 80, 24)),
                       ("run once", lambda: run.run([path], where, None, 10.0, 999))):  # the two starts there are
        begun = time.monotonic()                                             # from now
        try:
            asyncio.run(start())                                             # not one the system runs
        except OSError as error:                                             # as its callers read a failed start
            print(f"a file that is no program, {how}: said after {time.monotonic() - begun:.2f} s: {error}")
            assert error.strerror == f"{run.NOT_RUN}: {path}", error         # which file: the system's words have «%1»
        else:
            raise AssertionError("started")                                  # it cannot have


def test_a_program_in_a_terminal_hears_of_errors_as_from_the_desktop():
    # Catches: a shell in which a program that lacks a library ends without a word, because the app was started by a
    # program that has the system's boxes turned off, as its window has.
    script = "import ctypes\nprint('HEARS', ctypes.windll.kernel32.GetErrorMode(), 'END', flush=True)"  # what it has

    async def run_it():
        before = ctypes.windll.kernel32.SetErrorMode(0x8003)                 # as such a program starts others
        try:
            pty, seen = await opened(script)                                 # one of ours
            await seen.until(b"END"), await pty.close()                      # it has said it
        finally:
            ctypes.windll.kernel32.SetErrorMode(before)                      # as it was
        assert b"HEARS 0 END" in seen.output, bytes(seen.output)             # nothing is turned off
    asyncio.run(run_it())


def test_a_shell_says_whether_a_program_runs_in_it():
    # Catches: a build ended unsaid with its shell; a question about every shell, at its prompt too.
    async def run():
        pty = WinPty()
        seen = Seen(pty)
        await pty.open([os.environ["COMSPEC"], "/d", "/q", "/k", "prompt made-prompt$g"], str(ROOT), dict(ENV), 80, 24)
        await seen.until(b"made-prompt>")
        told, end = [pty.busy()], time.monotonic() + 20
        pty.feed_pty(b"ping -n 60 127.0.0.1\r")
        while not pty.busy():                                                # it has started
            assert time.monotonic() < end, bytes(seen.output[-300:])
            await asyncio.sleep(0.05)
        pty.feed_pty(b"\x03")                                                # Ctrl+C
        while pty.busy():                                                    # and has ended
            assert time.monotonic() < end, bytes(seen.output[-300:])
            await asyncio.sleep(0.05)
        await pty.close()
        return [*told, pty.busy()]
    assert asyncio.run(run()) == [False, False]


def test_two_terminals_at_once():
    # Catches: one terminal's keys typed into the other.
    async def run():
        (one, first), (two, second) = await opened(SIZES), await opened(SIZES, size=(60, 20))  # side by side
        await first.until(b"at 100 30"), await second.until(b"at 60 20")     # each its own size
        one.feed_pty(b"one\r"), two.feed_pty(b"two\r")                       # each its own keys
        await first.until(b"GOT 'one'"), await second.until(b"GOT 'two'")    # as typed
        assert b"two" not in first.output and b"'one'" not in second.output  # and nobody else's
        await one.close(), await two.close()                                 # both ended
    asyncio.run(run())
