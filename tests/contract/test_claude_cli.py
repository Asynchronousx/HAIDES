"""Contract of `adapters.claude.cli`: every command line exactly, with its working
directory. The real `claude` is never run: a stand-in named `claude` in a folder that is the whole PATH records each
call and prints the fixture, or fails with a message and a code."""
import asyncio                                                               # the adapter's coroutines
import json                                                                  # the fixture
import os                                                                    # ending a holder process
import signal                                                                # SIGKILL
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised cases

from ade.adapters import _process                                            # the background drains
from ade.adapters.claude import cli as cli_module                            # its bounds, patched per test
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.command_line import CliError, CommandLine, ListShapeError     # a line; its two failures
from ade.model.settings import LAUNCH_SETTINGS                               # the inline launch settings
from tests.contract.standins import calls, gone, standin, wait_until         # stand-in programs
from tests.fakes.claude_cli import FIXTURE, FakeClaudeCli                    # the fake, same lines

DARK = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'             # LAUNCH_SETTINGS["dark"], compact
LIGHT = '{"worktree":{"bgIsolation":"none"},"theme":"light-ansi"}'           # LAUNCH_SETTINGS["light"], compact
WATCHED = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "VTE_VERSION", "TERM", "COLORTERM", "CLAUDE_CONFIG_DIR")


@pytest.fixture
def world(tmp_path):
    """A stand-in folder (the whole PATH of the runs), a session folder, a home, a record, and the real adapter
    over a made-up environment that carries names the pty environment must drop."""
    project, home = tmp_path / "project-1", tmp_path / "home"                # a session's cwd; the list's folder
    project.mkdir(), home.mkdir()                                            # both exist
    env = Env({"PATH": str(tmp_path / "bin"), "HOME": str(home), "CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s",
               "VTE_VERSION": "7600", "TERM": "dumb", "CLAUDE_CONFIG_DIR": str(tmp_path / "config")})
    return {"bin": tmp_path / "bin", "project": str(project.resolve()), "home": str(home.resolve()),
            "record": tmp_path / "record.jsonl", "cli": ClaudeCli(env), "config": str(tmp_path / "config")}


def claude(world, **rule) -> None:
    """Write the stand-in `claude` with one behaviour for every call."""
    standin(world["bin"], "claude", record=world["record"], env_names=WATCHED, **rule)  # records each call


@pytest.mark.parametrize("which", ["real", "fake"])
def test_lines_are_exact_and_carry_their_folder(which):
    """The launch and attach lines, exactly, each with its folder; no `--session-id`; the model and the effort before
    the settings (`tests/contract/test_claude_cli_model.py`); the prompt after a bare `--`. Would catch: a
    line that drifted from the one written here, a prompt read as a flag, or a fake that builds another line."""
    cli = ClaudeCli(env=None) if which == "real" else FakeClaudeCli()        # the builders read no environment
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], "haiku", "low") == CommandLine(
        ("claude", "--bg", "--model", "haiku", "--effort", "low", "--settings", DARK), "/p/one")
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["light"], "haiku", "low", "--fix the bug") == CommandLine(
        ("claude", "--bg", "--model", "haiku", "--effort", "low", "--settings", LIGHT, "--", "--fix the bug"),
        "/p/one")                                                            # the prompt stays one argument
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], "haiku", "low", "") == CommandLine(
        ("claude", "--bg", "--model", "haiku", "--effort", "low", "--settings", DARK), "/p/one")
    assert cli.attach_argv("00000001", "/p/two") == CommandLine(("claude", "attach", "00000001"), "/p/two")
    for bad in ("", "-x", "--help"):                                         # not an id
        with pytest.raises(ValueError):                                      # refused before any line exists
            cli.attach_argv(bad, "/p/two")
    with pytest.raises(ValueError):                                          # a line with no folder
        cli.attach_argv("00000001", "")


def test_every_run_is_its_exact_line_in_its_folder_with_the_pty_environment(world):
    """list, launch, stop, rm, respawn and logs each run their exact line, in the folder given, with the
    launcher's session and terminal names removed; the fake records the very same lines. Would catch: a command
    run from the backend's own folder (a respawn then answers «not trusted»), or a session variable leaking."""
    claude(world, stdout="[]")                                               # a harmless answer to everything
    cli, fake, project = world["cli"], FakeClaudeCli(), world["project"]     # both sides
    launch = cli.launch_argv(project, LAUNCH_SETTINGS["dark"], "haiku", "low", "made-up prompt")  # either start

    async def run(target):
        """The same sequence on either side."""
        await target.list_raw(world["home"])                                 # the list, from home
        await target.run_launch(launch)                                      # the start
        for name in ("stop", "remove", "respawn", "logs"):                   # the four session commands
            await getattr(target, name)("00000002", project)                 # in the session's folder

    asyncio.run(run(cli))                                                    # the real adapter
    asyncio.run(run(fake))                                                   # the fake
    expected = [(["agents", "--json", "--all"], world["home"]),
                (["--bg", "--model", "haiku", "--effort", "low", "--settings", DARK, "--", "made-up prompt"], project),
                (["stop", "00000002"], project), (["rm", "00000002"], project), (["respawn", "00000002"], project),
                (["logs", "00000002"], project)]                             # written out
    recorded = calls(world["record"])                                        # what the stand-in received
    assert [(c["argv"], c["cwd"]) for c in recorded] == expected             # exact lines, each in its folder
    assert [(list(line.argv[1:]), line.cwd) for line in fake.lines] == expected  # the fake's are the same
    assert all(c["env"] == {"CLAUDECODE": None, "CLAUDE_CODE_SESSION_ID": None, "VTE_VERSION": None,
                            "TERM": "xterm-256color", "COLORTERM": "truecolor", "CLAUDE_CONFIG_DIR": world["config"]}
               for c in recorded)                                            # the pty environment, every time


def test_list_returns_the_entries_as_written(world):
    """The fixture's array comes back unchanged; `[]` only when Claude Code printed `[]`.
    Would catch: entries reshaped or dropped by the adapter."""
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))["data"]           # three entries of run P
    claude(world, stdout=json.dumps(data))                                   # printed as the real one prints
    assert asyncio.run(world["cli"].list_raw(world["home"])) == data         # as written
    claude(world, stdout="[]\n")                                             # none at all
    assert asyncio.run(world["cli"].list_raw(world["home"])) == []           # the outside said «none»


def test_a_failing_list_is_cli_error_with_the_raw_output(world):
    """A non-zero exit raises `CliError` (not a shape error) carrying both outputs as written.
    Would catch: a failure shown as an empty list of sessions."""
    claude(world, code=3, stdout="partial", stderr="made-up failure\nsecond line")  # fails
    with pytest.raises(CliError) as raised:                                  # never an empty list
        asyncio.run(world["cli"].list_raw(world["home"]))
    assert type(raised.value) is CliError and "exit code 3: made-up failure" in str(raised.value)
    assert (raised.value.result.code, raised.value.result.stdout, raised.value.result.stderr) == (
        3, "partial", "made-up failure\nsecond line")                        # the raw output travels


@pytest.mark.parametrize("printed", [{"stdout": ""}, {"stdout": "not json"}, {"stdout": '{"data": []}'},
                                     {"stdout": "[1, 2]"}, {"stdout": '[{"id": "1"}, "x"]'},
                                     {"stdout_hex": "5b22ff225d"}],
                         ids=["empty", "not-json", "object", "numbers", "mixed", "not-utf8"])
def test_a_changed_shape_is_list_shape_error_with_the_raw_output(world, printed):
    """Anything but a JSON array of objects, empty output included, raises `ListShapeError` with the raw output.
    Would catch: `json.loads(out or "[]")`, which shows an empty list when the shape changed."""
    claude(world, **printed)                                                 # exit 0, a changed shape
    with pytest.raises(ListShapeError) as raised:                            # never a silent empty list
        asyncio.run(world["cli"].list_raw(world["home"]))
    assert raised.value.result.code == 0 and raised.value.result.stdout == bytes.fromhex(
        printed.get("stdout_hex", "")).decode("utf-8", "replace") + printed.get("stdout", "")  # the raw text


def test_a_hanging_list_is_killed_reaped_and_reported(world, monkeypatch):
    """Past its deadline the command is killed and reaped; `CliError` says it did not answer, code None.
    Would catch: a poll that waits forever, or a killed process left a zombie."""
    monkeypatch.setattr(cli_module, "LIST_TIMEOUT_S", 0.5)                   # a short deadline for the test
    claude(world, sleep=60)                                                  # never answers in time
    with pytest.raises(CliError, match="did not answer within 0.5 s") as raised:
        asyncio.run(world["cli"].list_raw(world["home"]))
    assert raised.value.result.code is None                                  # «timed out»
    assert gone(calls(world["record"])[0]["pid"])                            # killed and reaped


def test_refusals_come_back_as_results_as_written(world):
    """`rm` refused and a launch in an untrusted folder are results, their text as written.
    Would catch: a refusal turned into an exception or rephrased (the app shows it as written)."""
    message = "Workspace not trusted. Run `claude` in the folder once and accept the trust prompt, then retry.\n"
    claude(world, code=1, stderr=message)                                    # both refuse the same way
    cli, project = world["cli"], world["project"]                            # the real adapter
    removed = asyncio.run(cli.remove("00000002", project))                   # a refused delete
    launched = asyncio.run(cli.run_launch(cli.launch_argv(project, LAUNCH_SETTINGS["dark"], "haiku", "low")))  # refused
    assert (removed.code, removed.stderr) == (launched.code, launched.stderr) == (1, message)  # as written


def test_no_claude_or_no_folder_is_a_typed_error(world, tmp_path):
    """No `claude` on the PATH, or a session folder that is gone: `CliError` with the shell's code 127 and a
    message naming what is missing. Would catch: an empty answer when nothing could run."""
    cli = world["cli"]                                                       # PATH holds no claude
    with pytest.raises(CliError, match="claude could not start") as raised:  # the program is missing
        asyncio.run(cli.stop("00000002", world["project"]))
    assert raised.value.result.code == 127
    claude(world, stdout="[]")                                               # now it is there
    with pytest.raises(CliError, match="gone-folder") as raised:             # but the folder is not
        asyncio.run(cli.list_raw(str(tmp_path / "gone-folder")))
    assert raised.value.result.code == 127 and calls(world["record"]) == []  # nothing ran


@pytest.mark.parametrize("which", ["real", "fake"])
def test_wrong_lines_and_ids_are_refused_before_running(world, which):
    """`run_launch` takes only a launch line; an empty or flag-like id is refused; nothing runs.
    Would catch: an attach line run without a pty, or `claude stop --help` reaching the CLI."""
    claude(world, stdout="[]")                                               # would record any call
    cli = world["cli"] if which == "real" else FakeClaudeCli()               # either side
    with pytest.raises(ValueError, match="not a launch line"):              # an attach line
        asyncio.run(cli.run_launch(CommandLine(("claude", "attach", "00000001"), world["project"])))
    for bad in ("", "-1", "--help"):                                         # not an id
        with pytest.raises(ValueError, match="not a session id"):            # refused
            asyncio.run(cli.stop(bad, world["project"]))
    assert calls(world["record"]) == [] and (which == "real" or cli.lines == [])  # nothing ran


def test_a_pipe_held_by_a_background_child_does_not_hang_the_call(world, monkeypatch, tmp_path):
    """`claude --bg` may leave a supervisor behind; if it kept the output pipe, the call still returns once the
    command ended, with what it printed, and the pipe is drained in the background (never blocked) until the
    holder lets go. Would catch: a successful launch reported as a timeout after two minutes."""
    monkeypatch.setattr(_process, "PIPE_GRACE_S", 0.3)                       # a short grace for the test
    pid_file = tmp_path / "holder.pid"                                       # the holder's pid
    claude(world, stdout="00000004\n", holder_pid_file=str(pid_file))        # prints the id, leaves a holder
    cli = world["cli"]                                                       # the real adapter

    async def run():
        try:
            result = await cli.run_launch(cli.launch_argv(world["project"], LAUNCH_SETTINGS["dark"], "haiku", "low"))
            assert (result.code, result.stdout) == (0, "00000004\n")         # the launch's own answer
            assert _process.HELD                                       # the holder's pipe is still drained
        finally:
            os.kill(int(pid_file.read_text()), signal.SIGKILL)               # the test ends its holder
        for _ in range(500):                                                 # the drains end with the holder's pipe
            if not _process.HELD:                                      # all ended
                break                                                        # done
            await asyncio.sleep(0.01)                                        # a little more
        assert not _process.HELD                                       # nothing left reading

    asyncio.run(run())                                                       # the whole exchange
    assert wait_until(lambda: gone(int(pid_file.read_text())))               # the holder is gone too


def test_a_cancelled_call_kills_and_reaps_its_process(world):
    """A caller that gives up (its task cancelled) leaves no `claude` running.
    Would catch: a poll cancelled on shutdown that leaves processes behind."""
    claude(world, sleep=60)                                                  # would run a minute

    async def run():
        task = asyncio.ensure_future(world["cli"].logs("00000002", world["project"]))  # started
        for _ in range(500):                                                 # until the stand-in recorded its start
            if calls(world["record"]):                                       # it runs
                break                                                        # now cancel
            await asyncio.sleep(0.01)                                        # a little more
        task.cancel()                                                        # the caller gives up
        with pytest.raises(asyncio.CancelledError):                          # the cancellation goes through
            await task

    asyncio.run(run())                                                       # the whole exchange
    assert gone(calls(world["record"])[0]["pid"])                            # killed and reaped


def test_fake_answers_as_scripted_and_raises_a_scripted_list_error():
    """The fake's scripted answers carry the line they answer; a scripted list error is raised as the real one.
    Would catch: a test unable to reach the refusal or the broken-list path."""
    fake = FakeClaudeCli(entries=[])                                         # no session
    fake.outcomes["remove"] = (1, "", "made-up refusal")                     # a refused delete
    result = asyncio.run(fake.remove("00000001", "/p/one"))                  # answered
    assert (result.line, result.code, result.stderr) == (CommandLine(("claude", "rm", "00000001"), "/p/one"), 1, "made-up refusal")
    fake.list_error = ListShapeError("made-up shape", result)                # the list changed shape
    with pytest.raises(ListShapeError):                                      # raised as the real one raises it
        asyncio.run(fake.list_raw("/home/user"))
    assert fake.calls == [("remove", "/p/one"), ("list_raw", "/home/user")]  # each with its folder
