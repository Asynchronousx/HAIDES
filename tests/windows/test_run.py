"""`windows.run` on any host: which file a name stands for, how it is started, and that no job is ever put round a line
that is not one of the reads. The programs are scripts of this host named as that system's (`claude.exe`)."""
import asyncio                                                               # the runs
import errno                                                                 # a script refused
import os                                                                    # the PATH, a process that is there
import threading                                                             # which thread was told
from pathlib import Path                                                     # what a script wrote

import pytest                                                                # one case per line

from ade.adapters import _process                                            # the first host's runs, to compare with
from ade.adapters.windows import env, job, run                               # under test
from tests.windows import standins                                           # a call of that system, made up; its errors
from tests.windows.test_npm_script import NODE, NODE_12, PROGRAM, written    # scripts that npm wrote

FLAGS = 0x08000200                                                           # a group of its own, and no window
READS = [("claude", "agents", "--json", "--all"), ("claude", "--version"), ("claude", "auth", "status", "--json")]
PLAIN = [("claude", "--bg", "--", "agents --json --all"), ("claude", "--resume", "x", "--bg"), ("claude", "stop", "x"),
         ("claude", "rm", "x"), ("claude", "respawn", "x"), ("claude", "logs", "x"), ("claude", "attach", "x"),
         ("claude",), ("claude", "agents"), ("claude", "agents", "--json", "--all", "--bg"),
         ("claude", "auth", "login"), ("git", "status")]                     # none of them is one of the three reads
HOLDS = "sleep 60 & echo $! > left; echo read"                               # it leaves a child that holds its output


class Kept:
    """What stands in for a job: whom it was put round, whether it was asked to end what is left, and closed."""

    def __init__(self):
        """Nothing yet."""
        self.round, self.spared, self.closed = [], [], 0                     # numbers; whom to spare; how often

    def track(self, pid):
        """`job.track`."""
        self.round.append(pid)                                               # kept
        return self                                                          # the job itself

    def end_left(self, spared):
        """What the run left is ended: the process whose number it wrote."""
        self.spared.append(spared)                                           # kept
        os.kill(int(Path("left").read_text()), 9)                            # it lets the pipe go

    def close(self):
        """Forgotten."""
        self.closed += 1                                                     # counted


@pytest.fixture
def starts(monkeypatch, tmp_path):
    """Each start as it was asked for, then made on this host without the flags it does not have; the current folder is
    the test's own."""
    asked, plain = [], asyncio.base_events.BaseEventLoop.subprocess_exec     # kept; the real one
    modes = []                                                               # how each thread hears of a failed start

    async def start(self, protocol, *argv, **how):
        """One start."""
        if "start_new_session" in how:                                       # the first host's own, to compare with
            return await plain(self, protocol, *argv, **how)                 # as it is
        asked.append((argv, dict(how)))                                      # as the half asks
        assert modes[-1:] == [(threading.get_ident(), 0x0001, None)], "a failure would wait behind a box"  # this one
        modes.clear()                                                        # said again before the next
        assert how.pop("creationflags") == FLAGS and "shell" not in how      # each of them apart, and no shell
        return await plain(self, protocol, *argv, **how)                     # this host's
    monkeypatch.setattr(asyncio.base_events.BaseEventLoop, "subprocess_exec", start)  # found by the running loop
    standins.put(monkeypatch, SetThreadErrorMode=lambda *how: modes.append((threading.get_ident(), *how)))  # each time
    monkeypatch.chdir(tmp_path)                                              # where a program is never looked for
    return asked                                                             # to look at


@pytest.fixture
def kept(monkeypatch):
    """The jobs, made up."""
    made = Kept()                                                            # one for all
    monkeypatch.setattr(job, "track", made.track)                            # in the place of the system's
    return made                                                              # to look at


def put(folder, name, script="exit 0"):
    """The program `name` in `folder`: a script of this host. Its path."""
    folder.mkdir(exist_ok=True), (folder / name).write_text(f"#!/bin/sh\n{script}\n"), (folder / name).chmod(0o755)
    return str(folder / name)                                                # to compare with


def ran(argv, folder, timeout_s=20.0, most=999, cwd=None, whole=False, **names):
    """The end of one run whose PATH is `folder`, then this host's own."""
    path = os.pathsep.join([str(folder), "/usr/bin", "/bin"])                # what the scripts themselves use
    return asyncio.run(run.run(argv, cwd, {"Path": path, **names}, timeout_s, most, whole))  # as that system spells it


def test_a_program_is_the_first_file_of_its_name_on_the_given_path(tmp_path, monkeypatch):
    # Catches: a program found in the current folder (a checkout with a `git.exe` of its own), in a folder that is not
    # absolute, or in an order that is not the person's.
    put(tmp_path, "git.exe"), put(tmp_path / "two", "git.exe")               # in the current folder, and below it
    one, three = put(tmp_path / "one", "git.exe"), put(tmp_path / "three", "git.exe")  # where they are looked for
    monkeypatch.chdir(tmp_path)                                              # as a checkout is
    path = os.pathsep.join(["", ".", "two", str(tmp_path / "none"), f'"{tmp_path / "one"}"', str(tmp_path / "three")])
    assert run.program("git", {"PATH": path}) == one                         # in quotes, as some write a folder
    assert run.program("git.exe", {"PATH": str(tmp_path / "three")}) == three  # its whole name
    assert run.program("/made/git", {}) == "/made/git"                       # a path is taken as it is
    with pytest.raises(FileNotFoundError) as said:                           # nowhere on it
        run.program("git", {"PATH": os.pathsep.join(["", ".", "two"])})      # though it is in the current folder
    assert said.value.filename == "git"                                      # its name, which callers look at


@pytest.mark.parametrize("end", [".cmd", ".bat", ".ps1"])
def test_a_script_of_that_name_is_refused_and_a_program_behind_it_found(tmp_path, end):
    # Catches: a prompt run as commands by the batch file npm installs, or a real program not found because a script
    # stands before it.
    script = put(tmp_path / "npm", "claude" + end)                           # what npm writes, or its like
    with pytest.raises(PermissionError) as said:                             # as a shell says «cannot be executed»
        run.program("claude", {"PATH": str(tmp_path / "npm")})               # nothing else is there
    assert (said.value.errno, said.value.strerror, said.value.filename) == (errno.EACCES, run.SCRIPT, script)  # why
    real = put(tmp_path / "bin", "claude.exe")                               # the program, further on
    assert run.program("claude", {"PATH": f"{tmp_path / 'npm'}{os.pathsep}{tmp_path / 'bin'}"}) == real  # it runs


def test_a_cli_that_npm_installed_is_started_and_its_script_never_run(tmp_path, starts, kept):
    # Catches: «Codex is not on the PATH» in front of a person who installed it as most do; or its script run, which
    # would read `& del` in a prompt as a command.
    npm, says = tmp_path / "npm", 'for one in "$@"; do echo "[$one]"; done'  # what each stand-in prints: its words
    script, node = written(npm, NODE), put(tmp_path / "bin", "node.exe", says)  # as npm leaves it; Node.js further on
    codex, prompt = str(npm / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"), 'say "a  b" & del %PATH% ^'
    path = f"{npm}{os.pathsep}{tmp_path / 'bin'}"                            # the person's PATH
    for name in ("codex", script):                                           # by its name; by the path that was found
        got = ran((name, "exec", prompt), path)                              # started
        assert got.stdout.decode().splitlines() == [f"[{one}]" for one in (codex, "exec", prompt)], name  # whole
        assert starts[-1][0] == (node, codex, "exec", prompt), name          # Node.js itself, and nothing between
    beside = put(npm, "node.exe", says)                                      # the script looks there first
    written(npm, NODE_12)                                                    # and an update wrote another one
    ran(("codex", "x"), path)                                                # the next start
    assert starts[-1][0][0] == beside and starts[-1][0][1:3] == ("--no-warnings=DEP0040", "--max-old-space-size=8192")
    assert starts[-1][0][3:] == (str(npm / "node_modules" / "gem" / "bundle" / "gem.js"), "x")  # read again
    written(npm, PROGRAM, "opencode.cmd")                                    # a package that is a program
    own = put(tmp_path / "npm" / "node_modules", "opencode.exe", says)       # made where it belongs
    (npm / "node_modules" / "@opencode" / "cli" / "bin").mkdir(parents=True)
    os.rename(own, whole := str(npm / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe"))
    assert ran(("opencode", prompt), path).stdout.decode() == f"[{prompt}]\n" and starts[-1][0] == (whole, prompt)


def test_what_is_missing_behind_a_script_of_npms_is_named(tmp_path):
    # Catches: Node.js taken away, and the CLI said to be missing; or a script of the person's own run because it was
    # given by its path; or a later folder's program taken for the one the person's terminal starts.
    script = written(tmp_path / "npm", NODE)                                 # there; no Node.js anywhere
    environ = {"PATH": str(tmp_path / "npm")}                                # nothing else on it
    assert run.program("codex", environ) == script                           # it is installed
    with pytest.raises(FileNotFoundError) as said:                           # and does not run
        run.line(("codex", "x"), environ)
    assert said.value.filename == "node"                                     # what is missing
    other = written(tmp_path / "own", "@echo off\r\ncodex.exe %*\r\n")       # a person's
    both = {"PATH": f"{tmp_path / 'own'}{os.pathsep}{tmp_path / 'npm'}"}      # before npm's on the PATH
    for argv, given in (((other, "x"), environ), (("codex",), both)):        # by its path; by its name
        with pytest.raises(PermissionError) as said:                         # never run, whoever asks
            run.line(argv, given)
        assert (said.value.strerror, said.value.filename) == (run.SCRIPT, other)  # why, and which


def test_the_installed_program_is_the_one_a_run_starts_or_none(tmp_path):
    # Catches: «which one is installed» answered with another file than the one that runs, with a link of it instead of
    # the program, or an error where there is none.
    real = put(tmp_path / "versions", "1.2.3.exe")                           # where an installer keeps it
    (tmp_path / "bin").mkdir(), (tmp_path / "bin" / "claude.exe").symlink_to(real)  # its name on the PATH
    assert run.installed("claude", {"PATH": str(tmp_path / "bin")}) == real  # the program itself
    link = str(tmp_path / "bin" / "claude.exe")                              # what a version manager reads its name by
    assert run.installed("claude", {"PATH": str(tmp_path / "bin")}, False) == link != real  # as it was found
    script = written(tmp_path / "with", PROGRAM, "opencode.cmd")             # one that npm wrote
    environ = {"PATH": str(tmp_path / "with")}                               # where it is found
    assert run.installed("opencode", environ, False) == script               # what an update leaves where it is
    own = tmp_path / "with" / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe"  # what it starts now
    assert run.installed("opencode", environ) == str(own)                    # followed, as a link is
    put(tmp_path / "npm", "claude.cmd")                                      # another script alone
    for folder in ("npm", "none"):                                           # never run; nothing there
        assert run.installed("claude", {"PATH": str(tmp_path / folder)}) is None, folder


def test_a_run_answers_as_the_first_hosts_and_is_started_by_its_full_path(tmp_path, starts, kept):
    # Catches: an exit code, a stream or a bound that means something else there, or a name left to the system to find.
    script = 'echo "out $1 $(pwd)"; echo "err $MADE_UP" >&2; cat; exit 7'    # both streams, its input, its code
    path = put(tmp_path / "bin", "made.exe", script)                         # the program
    got = ran(("made", "a b"), tmp_path / "bin", cwd=str(tmp_path), MADE_UP="è")  # one argument with a blank
    assert (got.code, got.stdout.decode(), got.stderr.decode()) == (7, f"out a b {tmp_path}\n", "err è\n")  # its own
    first = asyncio.run(_process.run((path, "a b"), str(tmp_path), {"MADE_UP": "è", "PATH": "/usr/bin"}, 20.0, 999))
    assert first == got and starts[0][0] == (path, "a b")                    # the same answer; the whole path
    assert ran(("made", "x"), tmp_path / "bin", most=3).cut                  # its bound
    assert asyncio.run(run.run((path,), None, None, 20.0, 999)).code == 7 and starts[-1][1]["env"] is None  # inherited


def test_no_program_starts_without_the_systems_own_folder(tmp_path, starts, kept, monkeypatch):
    # Catches: a child that cannot load the network (`WinError 10106`), or one variable given twice in two spellings.
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")                          # as this process would have it there
    put(tmp_path / "bin", "made.exe", 'echo "$SYSTEMROOT $PATH"')            # what it was given
    got = ran(("made",), tmp_path / "bin")                                   # an environment with a PATH alone
    assert got.stdout.decode().startswith(f"C:\\Windows {tmp_path / 'bin'}")  # both are there
    assert sorted(starts[0][1]["env"]) == ["PATH", "SYSTEMROOT"]             # each once, in capitals


@pytest.mark.parametrize("line", PLAIN, ids=" ".join)
def test_a_launch_and_every_other_line_take_no_job(tmp_path, starts, kept, line):
    # Catches: the one mistake that would end every session of the person with this app: a launch or a resume put in a
    # job. The three reads, and nothing that begins like one, are tracked.
    put(tmp_path / "bin", line[0] + ".exe", "exit 0")                        # it does nothing
    assert ran(line, tmp_path / "bin").code == 0 and kept.round == []        # run, and no job made

    async def streamed():
        """The same line as a program that is read as it goes."""
        made = await run.stream(line, None, {"PATH": str(tmp_path / "bin")})  # started
        return await made.line(), await made.end()                           # to its end
    assert asyncio.run(streamed())[0] is None and kept.round == [] and len(starts) == 2  # neither


@pytest.mark.parametrize("line", READS, ids=" ".join)
def test_a_read_is_tracked_and_its_job_forgotten(tmp_path, starts, kept, line):
    # Catches: a job left open at every poll, or what a read started ended though it holds nothing.
    put(tmp_path / "bin", "claude.exe", "echo $$")                           # its own number
    got = ran(line, tmp_path / "bin")                                        # one read
    assert kept.round == [int(got.stdout)] and (kept.spared, kept.closed) == ([], 1)  # round it alone; nobody ended


def test_what_holds_a_reads_output_after_its_end_is_ended(tmp_path, starts, kept):
    # Catches: a poll that waits two seconds each time, and one more process and one more pipe kept by each.
    put(tmp_path / "bin", "claude.exe", HOLDS)                               # as the reported fault does
    got = ran(READS[0], tmp_path / "bin", cwd=str(tmp_path))                 # one read
    assert (got.code, got.stdout) == (0, b"read\n")                          # its answer is whole
    assert (kept.spared, kept.closed) == (["claude.exe"], 1)                 # never Claude Code's own program
    assert not _process.HELD                                                 # and no pipe is kept


def test_what_a_launch_leaves_is_never_touched(tmp_path, starts, kept):
    # Catches: a session's own program ended because it holds the launch's output for a while.
    put(tmp_path / "bin", "claude.exe", HOLDS)                               # what it starts stays
    got = ran(("claude", "--bg"), tmp_path / "bin", cwd=str(tmp_path))       # a launch
    pid = int((tmp_path / "left").read_text())                               # what it left
    try:
        assert got.stdout == b"read\n" and os.kill(pid, 0) is None           # it is there
        [held] = _process.HELD                                               # its pipe is read on, as on the first host
        assert kept.round == [] and held.get_protocol().out.closed           # and what comes now is dropped, not kept
    finally:
        os.kill(pid, 9), _process.HELD.clear()                               # the test's own process


def test_a_read_that_does_not_end_is_ended_with_what_it_started(tmp_path, starts, kept):
    # Catches: a poll that hangs, or a job left open by it.
    put(tmp_path / "bin", "claude.exe", "sleep 60 & echo $! > left; wait")   # it waits for its child
    got = ran(READS[1], tmp_path / "bin", timeout_s=0.3, cwd=str(tmp_path))  # one read, bounded
    assert got.code is None and (kept.spared, kept.closed) == (["claude.exe"], 1)  # «timed out»; both are gone


def test_another_clis_question_is_ended_with_what_it_started(tmp_path, starts, kept):
    """A line that only asks is tracked too: one that has to be ended takes along what it started, though that holds
    none of its pipes; one that answers ends nobody."""
    # Catches: a CLI's own server for one question, left behind at each look at New session by a slow computer.
    put(tmp_path / "bin", "made.exe", 'sleep 60 >/dev/null 2>&1 & echo $! > left; [ "$1" ] || wait')
    got = ran(("made",), tmp_path / "bin", timeout_s=0.5, cwd=str(tmp_path), whole=True)
    assert got.code is None and (len(kept.round), kept.spared, kept.closed) == (1, ["claude.exe"], 1)
    got = ran(("made", "x"), tmp_path / "bin", cwd=str(tmp_path), whole=True)
    os.kill(int((tmp_path / "left").read_text()), 9)                         # it is there: the test's own
    assert got.code == 0 and (len(kept.round), kept.spared, kept.closed) == (2, ["claude.exe"], 2)


def test_a_program_that_cannot_start_makes_no_job(tmp_path, starts, kept):
    # Catches: a job kept for a run that never was, or an error its callers do not know.
    for argv, error in ((READS[0], FileNotFoundError), ((str(tmp_path / "none"),), FileNotFoundError)):  # two ways
        with pytest.raises(error):                                           # as the first host's
            ran(argv, tmp_path)                                              # nothing there
    assert kept.round == []                                                  # nothing ran


@pytest.mark.parametrize("number", [193, 216, 1260])                         # not a program; another machine's; forbidden
def test_a_file_that_is_no_program_is_named_in_the_apps_own_words(tmp_path, starts, kept, monkeypatch, number):
    # Catches: «claude could not start: %1 is not a valid application», the system's sentence with a hole where the
    # file's name belongs, in front of a person; or another failure of the system whose own words are lost.
    path = put(tmp_path / "bin", "claude.exe")                               # a file with the right name

    async def refused(*_, **__):
        """The system does not start it."""
        raise standins.failure(number)                                       # its number, and its words
    monkeypatch.setattr(asyncio.base_events.BaseEventLoop, "subprocess_exec", refused)  # the one start there is
    for start in (lambda: ran(READS[0], tmp_path / "bin"), lambda: ran(("claude", "--bg"), tmp_path / "bin"),
                  lambda: asyncio.run(run.stream(["claude"], None, {"PATH": str(tmp_path / "bin")}))):  # each way
        with pytest.raises(OSError) as said:                                 # what the callers read
            start()                                                          # refused
        words = str(said.value), said.value.strerror                         # some say the one, some the other
        named = all(text.endswith(f"not a program this computer can run: {path}") for text in words)  # which file
        assert named if number != 1260 else words[1] == "the system's error 1260", words  # the rest in its own words
    assert kept.round == []                                                  # nothing ran


def test_a_streamed_program_is_read_line_by_line(tmp_path, starts):
    # Catches: a watcher's helper started with a window, or whose lines never come.
    put(tmp_path / "bin", "made.exe", "echo one; read line; echo $line; cat")  # it answers what it is told

    async def talked():
        """What it said, and how it ended."""
        made = await run.stream(("made",), None, {"PATH": f"{tmp_path / 'bin'}{os.pathsep}/usr/bin{os.pathsep}/bin"})
        first = await made.line()                                            # as it comes
        made._transport.get_pipe_transport(0).write(b"two\n")                # its input is open
        return first, await made.line(), await made.end()                    # until its input ends
    first, second, _code = asyncio.run(talked())                             # one loop
    assert (first, second) == (b"one", b"two") and env.complete({"a": "b"})["A"] == "b"  # both ways
