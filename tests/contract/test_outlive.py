"""`adapters/outlive`: a CLI's server started in a unit of its own, or in a session of its own where no unit is to be
had. `systemd-run` is a stand-in that does what the real one does with a line: it runs it and gives its code back.
"""
import asyncio                                                               # the start is a coroutine
import os                                                                    # the stand-in's rights; a signal
import signal                                                                # how the made-up app is ended
import subprocess                                                            # the made-up app
import sys                                                                   # this interpreter
from pathlib import Path                                                     # folders

import pytest                                                                # three systems

from ade.adapters.cli_lines import CliLines                                  # what runs a line
from ade.adapters import host, hosted                                        # who does it on each system
from ade.adapters.outlive import Outlive                                     # under test
from ade.model.command_line import CommandLine                               # a line
from tests.contract.standins import calls, gone, standin, wait_until         # stand-in programs, waits

SYSTEMD = """#!{python} -I
import json, os, sys
args = sys.argv[1:]
with open({record!r}, "a", encoding="utf-8") as f:
    f.write(json.dumps({{"argv": args}}) + "\\n")
if any(a.split("=")[0] in {refused!r} for a in args[:args.index("--")]) or {code}:
    sys.stderr.write("systemd-run: no\\n"); sys.exit(1)
line = args[args.index("--") + 1:]
os.execvp(line[0], line)
"""                                                                          # its options, `--`, the line
NEW, OLD = [], ["--expand-environment"]                                      # what a version does not know
APP = """
import asyncio, os, signal, sys
from ade.adapters.cli_lines import CliLines
from ade.adapters.outlive import Outlive
from ade.model.command_line import CommandLine
os.setpgid(0, 0)
asyncio.run(Outlive(CliLines()).start(CommandLine(("/bin/sh", sys.argv[1]), "/"), {"PATH": "/nowhere"}, 10, "x"))
os.killpg(0, signal.SIGKILL)
"""                                                                          # starts one, is ended with its group


def systemd(tmp_path: Path, refused: "list[str]" = NEW, code: int = 0) -> Path:
    """A `systemd-run` in the PATH's one folder; `code`: it has no session bus. Its record."""
    record, folder = tmp_path / "systemd.jsonl", tmp_path / "bin"            # what it was asked
    folder.mkdir(exist_ok=True)
    path = folder / "systemd-run"
    text = SYSTEMD.format(python=sys.executable, record=str(record), refused=refused, code=code)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
    (folder / "true").symlink_to("/usr/bin/true")                            # what the trial runs
    return record


def server(tmp_path: Path, **rule) -> "tuple[CommandLine, Path]":
    """A line that starts a made-up server, and the record of its runs."""
    record = tmp_path / "server.jsonl"
    program = standin(tmp_path / "bin", "madeup", record=record, env_names=("A", "HOME"), **rule)
    return CommandLine((str(program), "server", "$A"), str(tmp_path)), record  # a `$` that nobody may read


def variables(tmp_path: Path) -> "dict[str, str]":
    """The PATH's one folder, and a variable."""
    return {"PATH": str(tmp_path / "bin"), "A": "1"}


@pytest.mark.parametrize("refused, words", [(NEW, ["--expand-environment=no"]), (OLD, [])], ids=["newer", "older"])
def test_a_server_starts_in_a_unit_of_its_own(tmp_path, refused, words):
    """Its line behind `systemd-run`, whole, with the variables given; the answer is the line's own. An older version
    refuses the word that keeps a newer one from reading `$`, and is asked without it."""
    # Catches: a server ended with the app's own group of processes, a `$` in a line taken for a variable.
    record, (line, started) = systemd(tmp_path, refused), server(tmp_path, stdout="started\n", code=0)
    outlive = Outlive(CliLines())
    got = asyncio.run(outlive.start(line, variables(tmp_path), 10, "The server of Made up"))
    assert (got.line, got.code, got.stdout) == (line, 0, "started\n")        # told as if it had been run alone
    unit = ["--user", "--scope", "--quiet", "--collect", *words]             # as this version takes it
    assert calls(record)[-1]["argv"] == [*unit, "--description=The server of Made up", "--", *line.argv]
    assert [(call["argv"], call["cwd"], call["env"]) for call in calls(started)] == [
        (["server", "$A"], str(tmp_path), {"A": "1", "HOME": None})]         # its words as written, its variables
    tries = len(calls(record))                                               # the trial, and this one
    asyncio.run(outlive.start(line, variables(tmp_path), 10, "Another"))
    assert len(calls(record)) == tries + 1                                   # not tried again for the second server


@pytest.mark.parametrize("there", [True, False], ids=["no session bus", "no such program"])
def test_without_units_a_session_of_its_own(tmp_path, there):
    """`systemd-run` fails, or is not there: the line runs all the same, once, in a session of its own."""
    # Catches: a machine with no systemd, or a container, where no server would ever start.
    if there:                                                                # it is, and can do nothing
        systemd(tmp_path, code=1)
    line, started = server(tmp_path, stdout="started\n")
    got = asyncio.run(Outlive(CliLines()).start(line, variables(tmp_path), 10, "x"))
    assert (got.code, got.stdout) == (0, "started\n") and len(calls(started)) == 1


def test_a_refusal_of_the_cli_is_its_own_words(tmp_path):
    """The line fails in its unit: its code and its words come back, and it is not run a second time without one."""
    # Catches: «not signed in» said as a failure of the system's, or a server started twice.
    systemd(tmp_path)
    line, started = server(tmp_path, stderr="not signed in\n", code=1)
    got = asyncio.run(Outlive(CliLines()).start(line, variables(tmp_path), 10, "x"))
    assert (got.code, got.stderr) == (1, "not signed in\n") and len(calls(started)) == 1


def test_a_server_goes_on_after_the_app_is_ended_with_its_group(tmp_path):
    """A made-up app starts a server and is ended with every process of its own group: the server still runs."""
    # Catches: a force-quit of the app that takes the sessions of every CLI with it.
    left, script = tmp_path / "left.pid", tmp_path / "server.sh"             # the server's process; its start
    script.write_text(f"/usr/bin/sleep 60 </dev/null >/dev/null 2>&1 &\necho $! > {left}\n", encoding="utf-8")
    root = str(Path(__file__).resolve().parents[2])                          # where `ade` is
    ended = subprocess.run([sys.executable, "-c", APP, str(script)], env={**os.environ, "PYTHONPATH": root}, timeout=60)
    pid = int(left.read_text())                                              # written before the app was ended
    try:
        assert ended.returncode == -signal.SIGKILL and not gone(pid)         # the app went, the server did not
    finally:
        os.kill(pid, signal.SIGTERM)                                         # this test's own process
    assert wait_until(lambda: gone(pid))                                     # nothing is left of it


def test_every_system_starts_one():
    """`tests/windows/real_run.py` shows on a real Windows that it goes on when the app is ended by force."""
    # Catches: OpenCode and Antigravity on Windows, where no session of theirs could be opened without a terminal.
    assert all(type(hosted.outlive(CliLines(), one)) is Outlive for one in (host.LINUX, host.MACOS, host.WINDOWS))
