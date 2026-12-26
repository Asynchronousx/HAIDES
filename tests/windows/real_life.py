"""The backend's own life on the real system: what ends it (`signals`), how its window speaks to it (`parent_link`), how
one without a window is started and told to end (`backend_start`, `backend_end`). Each backend here is a small program
of this file, in a process of its own."""
import asyncio                                                               # the halves are asked on a loop
import ctypes                                                                # a number an earlier call left
import json                                                                  # what a program of this file says
import os                                                                    # this process's environment
import subprocess                                                            # the programs
import sys                                                                   # this interpreter
import time                                                                  # how long each thing takes
from pathlib import Path                                                     # what they write

import pytest                                                                # an expected refusal

from ade.adapters.clock import Clock                                         # the real one
from ade.adapters.windows import process, signals, winapi                    # who is there; the bell
from ade.adapters.windows.backend_end import WinBackendEnd                   # under test
from ade.adapters.windows.backend_start import WinBackendStart, leads_its_session  # under test
from ade.adapters.windows.pty_bridge import WinPty                           # a console to close
from tests.fakes.control_file import FakeControlFile                         # its file, made up

ROOT = Path(__file__).resolve().parents[2]                                   # where `ade` is imported from
BACKEND = ("import asyncio, os, pathlib, sys, time\nsys.path.insert(0, sys.argv[1])\n"  # until it is told to end
           "from ade.adapters.windows import backend_start, signals\nsaid = pathlib.Path(sys.argv[2])\n"
           "async def main():\n    told = asyncio.Event()\n    signals.on_stop_signal(told.set)\n"
           "    said.with_suffix('.up').write_text(f'{os.getpid()} {backend_start.leads_its_session()}')\n"
           "    print('up', os.getpid(), flush=True)\n    await told.wait()\n"
           "    await asyncio.sleep(0.5)\n    said.write_text('a clean end')\n"  # what a backend does at its end
           "asyncio.run(main())\n")
PARENT = ("import asyncio, sys\nsys.path.insert(0, sys.argv[1])\n"           # the window's child
          "from ade.adapters.parent_link import readable\n"
          "from ade.adapters.windows.parent_link import WinParentLink\nfrom tests.fakes.log import FakeLog\n"
          "async def main():\n    link, end, n = WinParentLink(FakeLog()), asyncio.Event(), iter(range(9))\n"
          "    print('readable', readable(), flush=True)\n"
          "    await link.listen(end.set, lambda: link.say_address(f'http://127.0.0.1:1/{next(n)}'))\n"
          "    link.say_address('http://127.0.0.1:1/first')\n"
          "    run = await asyncio.create_subprocess_exec(sys.executable, '-c', 'print(1)', stdin=-3, stdout=-1)\n"
          "    print('ran', (await run.communicate())[0].strip(), flush=True)\n"  # a program run while the thread waits
          "    await end.wait()\n    link.close()\n    print('ended', flush=True)\nasyncio.run(main())\n")


async def until(path: Path, seconds: float = 15.0) -> str:
    """The text of `path` once it is there, and written."""
    begun = time.monotonic()                                                 # from now
    while not (path.is_file() and path.read_text()):                         # not yet
        assert time.monotonic() - begun < seconds, path.name                 # bounded
        await asyncio.sleep(0.02)                                            # a little
    return path.read_text()                                                  # what it wrote


@pytest.mark.parametrize("how", ["Ctrl+C", "its console closed"])
def test_a_console_ends_the_backend_cleanly(tmp_path, how):
    # Catches: a backend that dies with its control file left behind when its console is closed.
    async def run():
        pty, said = WinPty(), tmp_path / "said"                              # a console; what the backend writes last
        await pty.open([sys.executable, "-c", BACKEND, str(ROOT), str(said)], str(ROOT), dict(os.environ), 80, 24)
        assert (await until(said.with_suffix(".up"))).endswith("False")      # it was typed, not started apart
        begun = time.monotonic()                                             # now
        if how == "Ctrl+C":                                                  # the key
            pty.feed_pty(b"\x03")                                            # as typed
        else:                                                                # the console's window
            closing = asyncio.create_task(pty.hang_up())                     # nobody is ended by force
        assert await until(said) == "a clean end"                            # it had the time
        print(f"{how}: a clean end after {time.monotonic() - begun:.2f} s")  # said in the report
        await (closing if how != "Ctrl+C" else pty.close())                  # done
    asyncio.run(run())


def test_a_backend_started_apart_has_no_window_and_ends_at_its_bell(tmp_path):
    # Catches: a backend that dies with the program that started it, a window on the screen, a second one started by the
    # first without end, or a `--stop` that cuts it short.
    async def run():
        said = tmp_path / "said"                                             # what it writes last
        program = ("-c", BACKEND, str(ROOT), str(said))                      # the made-up backend
        started = WinBackendStart(program=program, folder=ROOT).start()      # apart
        pid, leads = (await until(said.with_suffix(".up"))).split()          # its own number, and what it knows
        assert leads == "True" and leads_its_session() is False              # it serves where it is; this one does not
        print(f"started as {'the same process' if int(pid) == started.pid else 'two processes'}")  # a virtual one
        with pytest.raises(ValueError, match="is not haides's backend"):     # a program with no bell
            other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])  # this test's own
            try:
                await WinBackendEnd(Clock()).end(other.pid, lambda: True, FakeControlFile())  # refused
            finally:
                assert other.poll() is None                                  # it goes on
                other.kill()                                                 # by this test
        begun = time.monotonic()                                             # now
        assert await WinBackendEnd(Clock()).end(int(pid), lambda: True, FakeControlFile()) is True  # waited for
        print(f"ended by its bell after {time.monotonic() - begun:.2f} s")   # said in the report
        assert said.read_text() == "a clean end" and not process.alive(int(pid))  # it had the time; it is gone
    asyncio.run(run())


def test_a_bell_is_one_processs_own():
    # Catches: a number left by an earlier call read as «the name was taken», or a taken name waited for.
    name = signals.BELL.format(pid=f"{os.getpid()}-made-up")                 # nobody's
    ctypes.set_last_error(winapi.ERROR_ALREADY_EXISTS)                       # an earlier call's
    bell = signals._bell(name)                                               # a new one
    assert bell and signals._bell(name) is None                              # its maker's alone
    winapi.CloseHandle(bell)                                                 # gone with its last handle
    assert signals.ring(f"{os.getpid()}-made-up") is False                   # as with its process


def test_the_windows_lines_are_read_while_programs_run(tmp_path):
    # Catches: a read of standard input that holds up every program the backend starts, a request not heard, an end not
    # heard (the backend would stay after its window), or an exit that waits for the reading thread.
    line = [sys.executable, "-c", PARENT, str(ROOT)]                         # the window's child
    child = subprocess.Popen(line, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)  # its pipes
    said = [child.stdout.readline().strip() for _ in range(3)]               # its first lines
    assert said == ["readable True", "ADDRESS http://127.0.0.1:1/first", "ran b'1'"], said  # with the thread waiting
    child.stdin.write("address\n"), child.stdin.flush()                      # the window asks
    assert child.stdout.readline().strip() == "ADDRESS http://127.0.0.1:1/0"  # answered
    begun = time.monotonic()                                                 # now
    rest, _ = child.communicate(timeout=20)                                  # the window leaves
    print(f"ended {time.monotonic() - begun:.2f} s after its window left")   # said in the report
    assert rest.split() == ["ended"] and child.returncode == 0               # cleanly
    null = subprocess.run(line, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    print("with no input at all:", json.dumps(null.stdout.splitlines()))     # what the contract calls unreadable
