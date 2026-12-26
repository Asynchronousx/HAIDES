"""`windows.run` and `windows.job` on the real system, with made-up programs (`programs.py`) named `claude.exe` and
`git.exe`: what a read leaves behind is ended, what a launch leaves goes on, also after this app was ended by force."""
import asyncio                                                               # the runs
import os                                                                    # this process's own PATH
import subprocess                                                            # an app of its own, ended by force
import sys                                                                   # this interpreter
import time                                                                  # how long a run took
from pathlib import Path                                                     # what a program wrote

import pytest                                                                # both kinds of a start

from ade.adapters import _process                                            # the pipes that are still held
from ade.adapters.windows import process, run                                # under test
from tests.windows.programs import program                                   # made-up programs

ROOT = Path(__file__).resolve().parents[2]                                   # where `ade` is imported from
READ, LAUNCH = ("claude", "agents", "--json", "--all"), ("claude", "--bg")   # a line that reads; one that starts
STAYS = "import time; time.sleep(60)"                                        # a program that stays
LEAVES = ("import pathlib, subprocess, sys\n"                                # it starts another that holds its output,
          "left = subprocess.Popen([sys.argv[0].replace('claude_script.py', '{name}.exe')], stdin=subprocess.DEVNULL,\n"
          "                        stdout=1, stderr=2, creationflags=0x200)\n"  # in a process group of its own
          "pathlib.Path(sys.argv[0]).with_name('left').write_text(str(left.pid))\n"  # says which, then ends
          "print('[]')\n")
APP = ("import asyncio, sys\nfrom ade.adapters.windows import run\n"         # an app that launches, then stays
       "got = asyncio.run(run.run(('claude', '--bg'), None, {'PATH': sys.argv[1]}, 30.0, 999))\n"
       "print(got.stdout.decode().strip(), got.code, flush=True)\nsys.stdin.read()\n")
SERVER = ("import asyncio, sys\nfrom ade.adapters import hosted\nfrom ade.adapters.cli_lines import CliLines\n"  # one that
          "from ade.model.command_line import CommandLine\n"                 # starts a CLI's own server, then stays
          "started = hosted.outlive(CliLines(hosted.run(), hosted.installed())).start(\n"
          "    CommandLine(('claude', 'service', 'start'), sys.argv[1]), {'PATH': sys.argv[1]}, 30.0, 'a server')\n"
          "got = asyncio.run(started)\n"
          "print(got.stdout.strip(), got.code, flush=True)\nsys.stdin.read()\n")


SERVES = ("import pathlib, subprocess, sys, time\n"                           # a question that starts its own server,
          "left = subprocess.Popen([sys.argv[0].replace('made_script.py', 'server.exe')], stdin=subprocess.DEVNULL,\n"
          "                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x200)\n"
          "pathlib.Path(sys.argv[0]).with_name('left').write_text(str(left.pid))\ntime.sleep(60)\n")  # and hangs


def ran(folder, line, timeout_s=30.0, whole=False):
    """(one run whose PATH is `folder` alone, how long it took)."""
    begun = time.monotonic()                                                 # from now
    got = asyncio.run(run.run(line, str(folder), {"PATH": str(folder)}, timeout_s, 9999, whole))  # no other variable
    return got, time.monotonic() - begun                                     # both


def there(pid: int) -> bool:
    """Whether the process `pid` runs."""
    held = process.held(pid)                                                 # none, or its handle
    if held is None:                                                         # no such process
        return False                                                         # gone
    with held:                                                               # given back
        return held.runs()                                                   # or a handle keeps its number


def end(pid: int) -> None:
    """End a process this file started."""
    if (held := process.held(pid, process.ASK | 1)) is not None:             # it is there
        with held:                                                           # given back
            held.end()                                                       # at once


def test_what_a_read_leaves_is_ended_and_its_answer_is_whole(tmp_path):
    # Catches: the reported fault: one `git.exe` more at each poll, and two seconds lost by each.
    program(tmp_path, "claude", LEAVES.format(name="git")), program(tmp_path, "git", STAYS)  # the fault, made up
    got, took = ran(tmp_path, READ)                                          # one read
    left = int((tmp_path / "left").read_text())                              # what it started
    print(f"a read that left a process behind took {took:.2f} s")            # said in the report
    assert (got.code, got.stdout.split()) == (0, [b"[]"]) and not _process.HELD  # whole, and no pipe is kept
    assert not there(left)                                                   # ended


def test_claude_codes_own_program_is_never_ended(tmp_path):
    # Catches: the background service ended by a read of the list.
    program(tmp_path, "claude", LEAVES.format(name="claude2"))               # it leaves another of its own
    program(tmp_path / "own", "claude", STAYS)                               # one with the same name, elsewhere
    (tmp_path / "claude2.exe").write_bytes((tmp_path / "own" / "claude.exe").read_bytes())  # started under another,
    (tmp_path / "claude2.line").write_text((tmp_path / "own" / "claude.line").read_text())  # so this one is ended
    ran(tmp_path, READ)                                                      # one read
    assert not there(int((tmp_path / "left").read_text()))                   # the rule looks at the name of the file
    (tmp_path / "claude_script.py").write_text(LEAVES.format(name="own/claude"))  # now under Claude Code's name
    ran(tmp_path, READ)                                                      # one more
    left = int((tmp_path / "left").read_text())                              # what it started
    try:
        assert there(left)                                                   # it goes on
    finally:
        end(left)                                                            # this test's own


def test_another_clis_question_is_ended_with_what_it_started(tmp_path):
    # Catches: a CLI's own server for one question left behind each time it has to be ended.
    program(tmp_path, "made", SERVES), program(tmp_path, "server", STAYS)    # it holds none of the question's pipes
    got, took = ran(tmp_path, ("made",), timeout_s=5.0, whole=True)          # long enough to start both
    left = int((tmp_path / "left").read_text())                              # the server
    try:
        assert got.code is None and took < 10 and not there(left)            # both are gone
    finally:
        end(left)                                                            # this test's own


@pytest.mark.parametrize("own", [APP, SERVER], ids=["a launch", "a server"])
def test_a_launched_program_outlives_the_app_that_was_ended_by_force(tmp_path, own):
    # Catches: every session of the person ended with the app: the one thing no job may ever do.
    program(tmp_path, "claude", LEAVES.format(name="service")), program(tmp_path, "service", STAYS)  # what it starts
    app = subprocess.Popen([sys.executable, "-c", own, str(tmp_path)], cwd=ROOT, stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE, text=True)                # an app of its own
    assert app.stdout.readline().split() == ["[]", "0"]                      # it launched
    left = int((tmp_path / "left").read_text())                              # the session's own program
    app.kill(), app.communicate()                                            # ended by force
    time.sleep(0.5)                                                          # as long as the system would take
    try:
        assert there(left)                                                   # it goes on
    finally:
        end(left)                                                            # this test's own


def test_a_run_opens_no_window_and_is_bounded(tmp_path):
    # Catches: a console that flashes at every poll, or a read that hangs.
    program(tmp_path, "claude", "import ctypes, sys\nwindow = ctypes.windll.kernel32.GetConsoleWindow()\n"
            "print(ctypes.windll.user32.IsWindowVisible(window), sys.stdin.read() == '')\n")  # its window, its input
    got, _ = ran(tmp_path, READ)                                             # one read
    assert got.stdout.split() == [b"0", b"True"], got                        # no window, no input
    (tmp_path / "claude_script.py").write_text(STAYS)                        # one that hangs
    got, took = ran(tmp_path, READ, timeout_s=1.0)                           # bounded
    assert got.code is None and took < 5                                     # «timed out», soon


def test_a_program_for_another_processor_is_an_error_at_once(tmp_path):
    # Catches: the app standing still at every read of the list, behind a box of the system's until somebody answers it,
    # over a `claude.exe` that was made for another kind of machine.
    whole = bytearray(Path(sys.base_prefix, "python.exe").read_bytes())      # a real program
    at = int.from_bytes(whole[0x3C:0x40], "little") + 4                      # where it says which processor it is for
    whole[at:at + 2] = (0xAA64).to_bytes(2, "little")                        # `IMAGE_FILE_MACHINE_ARM64`
    (tmp_path / "claude.exe").write_bytes(whole)                             # the only one on the PATH
    begun = time.monotonic()                                                 # from now
    try:
        ran(tmp_path, READ)                                                  # one read
    except OSError as error:                                                 # as its callers read a failed start
        print(f"a program for another processor: said after {time.monotonic() - begun:.2f} s: {error}")
    else:
        raise AssertionError("started")                                      # it cannot have


def test_an_ordinary_program_is_found_and_a_bare_environment_is_enough(tmp_path):
    # Catches: `git` not found, or a child that cannot load the network (`WinError 10106`).
    environ = {"path": os.environ["PATH"]}                                   # nothing else, in small letters
    got = asyncio.run(run.run(("git", "--version"), None, environ, 30.0, 999))  # the machine's own, when it has one
    assert got.stdout.startswith(b"git version"), got                        # by its full path
    line = (sys.executable, "-c", "import asyncio; asyncio.run(asyncio.sleep(0)); print('loop')")  # it needs a socket
    assert asyncio.run(run.run(line, None, {}, 30.0, 999)).stdout.split() == [b"loop"]  # with nothing given
