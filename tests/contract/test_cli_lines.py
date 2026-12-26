"""`adapters/cli_lines`: a short line of a described CLI, run without a terminal, and where its program is. The programs
are stand-ins in a folder of the test's own.
"""
import asyncio                                                               # the run is a coroutine
import os                                                                    # what stands between two folders of a PATH
import signal                                                                # the end of what a line left
import time                                                                  # a bound, measured
from pathlib import Path                                                     # a program's folder

from ade.adapters import _process, cli_lines                                 # pipes still held; its bound, made small
from ade.adapters.cli_lines import CliLines                                  # under test
from ade.adapters._process import Ran                                        # what a host's run answers
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended
from tests.contract.standins import calls, gone, standin, wait_until         # stand-in programs, and their end


def run(argv, cwd, variables=None, timeout_s=10.0, within=(), whole=False):
    """One line, run to its end."""
    line = CommandLine(tuple(map(str, argv)), str(cwd))                      # as a source builds it
    return line, asyncio.run(CliLines().run(line, variables or {}, timeout_s, within, whole))


def test_a_line_runs_as_it_is_given(tmp_path):
    """Its arguments whole, in its folder, with the variables given and no other; what it printed and its code."""
    # Catches: a prompt split by a shell, a variable of the app's own handed on, an error text lost.
    record = tmp_path / "record.jsonl"                                       # what the stand-in was given
    program = standin(tmp_path / "bin", "madeup", record=record, env_names=("GIVEN", "HOME", "PATH"), stdout="yes à\n",
                      stderr="but\n", code=3)
    line, got = run([program, "a b", "$(x)", ""], tmp_path, {"GIVEN": "1"})  # words a shell would change
    assert got == CliResult(line, 3, "yes à\n", "but\n")                     # as written
    assert [(call["argv"], call["cwd"], call["env"]) for call in calls(record)] == [
        (["a b", "$(x)", ""], str(tmp_path), {"GIVEN": "1", "HOME": None, "PATH": None})]


def test_another_program_stands_before_it(tmp_path):
    """`within` runs, with the line behind it; the result tells the line alone."""
    # Catches: a message to the person that names a program they never heard of.
    record = tmp_path / "record.jsonl"
    outer = standin(tmp_path / "bin", "outer", record=record)                # stands before the line
    line, got = run(["/made/up", "x"], tmp_path, within=(str(outer), "--scope", "--"))
    assert got.line == line and got.code == 0                                # told without it
    assert [call["argv"] for call in calls(record)] == [["--scope", "--", "/made/up", "x"]]


def test_what_cannot_start_is_an_answer(tmp_path):
    """No such program, no right to run it, no such folder, an argument with a NUL: a code and words, no exception."""
    # Catches: an exception in the middle of a start, that leaves the window waiting.
    plain = tmp_path / "plain"                                               # a file that may not run
    plain.write_text("x", encoding="utf-8")
    program = standin(tmp_path / "bin", "madeup")                            # one that can
    assert [(got.code, got.stderr.split(":")[0]) for _, got in (
        run([tmp_path / "nothing"], tmp_path), run([plain], tmp_path), run([program], tmp_path / "gone"),
        run([program, "a\0b"], tmp_path))] == [
        (127, f"{tmp_path / 'nothing'} could not start in {tmp_path}"), (126, f"{plain} could not start in {tmp_path}"),
        (127, f"{program} could not start in {tmp_path / 'gone'}"), (126, f"{program} could not start")]


def test_a_line_that_hangs_is_ended(tmp_path):
    """Past its time it is ended; the code is None."""
    # Catches: a server's check that never answers, and a window that waits for it.
    program = standin(tmp_path / "bin", "madeup", sleep=30)                  # far past the bound
    began = time.monotonic()
    _, got = run([program], tmp_path, timeout_s=0.3)
    assert got.code is None and time.monotonic() - began < 8                 # ended long before its own end


def test_a_question_that_must_be_ended_leaves_nothing_behind(tmp_path):
    """What it started ends with it, in a session of its own too, also when who asked gives up; any other line leaves
    what it started alone: it may be a service that lives on."""
    # Catches: OpenCode's own server for one question, which stands still where the computer has no file watcher left,
    # and hears no polite signal: 150 MB for each look at New session (its version 2.6.7).
    async def given_up(line):
        asking = asyncio.create_task(CliLines().run(line, {}, 30, (), True))
        assert await asyncio.to_thread(wait_until, lambda: mark.exists() and mark.read_text())
        asking.cancel()                                                      # the app closes
        assert isinstance((await asyncio.gather(asking, return_exceptions=True))[0], asyncio.CancelledError)
    for way, stays in (("whole", False), ("given up", False), ("as it is", True)):
        mark = tmp_path / f"{way}.pid"                                       # the number of what it started
        program = standin(tmp_path / way, "madeup", sleep=30, holder_pid_file=str(mark))
        if way == "given up":
            asyncio.run(given_up(CommandLine((str(program),), str(tmp_path))))
        else:
            assert run([program], tmp_path, timeout_s=1.5, whole=way == "whole")[1].code is None
        left = int(mark.read_text())
        assert wait_until(lambda: gone(left), 0.5 if stays else 10) != stays, way
        if stays:
            os.kill(left, signal.SIGKILL), _process.HELD.clear()             # the test's own, and its pipes


def test_output_is_bounded_and_always_text(tmp_path, monkeypatch):
    """Bytes that are no text are replaced, what is past the bound is dropped."""
    # Catches: a list of sessions that fills the memory, a title in another encoding that fails the whole read.
    monkeypatch.setattr(cli_lines, "LONGEST", 4)                             # four bytes
    program = standin(tmp_path / "bin", "madeup", stdout_hex="61ff62636465")  # `a`, no text, `bcde`
    assert run([program], tmp_path)[1].stdout == "a\ufffdbc"


# Its program

def program(folder: Path, name: str = "madeup", mode: int = 0o755) -> str:
    """A file `name` in `folder` with `mode`; its path."""
    folder.mkdir(exist_ok=True)
    (folder / name).write_text("#!/bin/sh\n", encoding="utf-8")
    (folder / name).chmod(mode)
    return str(folder / name)


def found(name: str, variables: "dict[str, str]") -> "str | None":
    """Where it is."""
    return asyncio.run(CliLines().program(name, variables))


def test_the_first_on_the_path_that_can_run(tmp_path, monkeypatch):
    """In the PATH's order, past a file that may not run, a folder of that name and a relative entry."""
    # Catches: a file of the folder the app was started in, run in place of the program.
    program(tmp_path / "here"), monkeypatch.chdir(tmp_path / "here")         # one in the folder the app stands in
    program(tmp_path / "a", mode=0o644)                                      # no right to run
    (tmp_path / "b" / "madeup").mkdir(parents=True)                          # a folder of that name
    first, second = program(tmp_path / "c"), program(tmp_path / "d")         # two that can
    path = os.pathsep.join(["", ".", *(str(tmp_path / one) for one in "abcd")])
    assert found("madeup", {"PATH": path}) == first and first != second


def test_a_link_is_named_as_it_is(tmp_path):
    """The path of the link, not of what it leads to: a version manager's program reads the name it was called with."""
    # Catches: `mise` or `volta` run in place of the CLI, because its link was followed.
    program(tmp_path / "shims", "manager")                                   # what the links lead to
    link = tmp_path / "shims" / "madeup"
    link.symlink_to("manager")
    assert found("madeup", {"PATH": str(tmp_path / "shims")}) == str(link)


def test_not_installed(tmp_path):
    """Nowhere on the PATH, or no PATH that holds it: None."""
    # Catches: a source offered for a program that is not there.
    assert found("madeup", {"PATH": str(tmp_path)}) is None
    assert found("no-such-program-anywhere", {}) is None                     # the system's own path


def test_both_are_done_as_the_host_does_them(tmp_path):
    """The host's own functions, when they are given: a program there may be called otherwise, and starts otherwise."""
    # Catches: a CLI's server, its list and its sign-in, run on every system as on the first.
    asked = []

    async def run(*args) -> Ran:
        """The host's run."""
        asked.append(args)
        return Ran(3, b"out", b"err", False)
    lines = CliLines(run, lambda *args: asked.append(args) or "C:\\bin\\madeup.exe")
    line = CommandLine(("madeup", "list"), str(tmp_path))
    assert asyncio.run(lines.program("madeup", {"PATH": "C:\\bin"})) == "C:\\bin\\madeup.exe"
    assert asyncio.run(lines.run(line, {"A": "1"}, 5.0)) == CliResult(line, 3, "out", "err")
    assert asked == [("madeup", {"PATH": "C:\\bin"}, False),
                     (["madeup", "list"], str(tmp_path), {"A": "1"}, 5.0, cli_lines.LONGEST, False)]
