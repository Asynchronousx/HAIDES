"""Every command line `ClaudeCli` builds or runs, frozen: argv, folder and bound, method by method, each written out
here. A change of the code behind the adapter must leave every one as it is.

The real `claude` is never run: a stand-in of that name, alone on the PATH, records what it received. Would catch: a
flag, an order, a folder or a bound that moved with the code, or a method added with no line written here.
"""
import asyncio                                                               # the adapter's coroutines
import inspect                                                               # its public methods

import pytest                                                                # one case a line

from ade.adapters import _process                                            # the runs' bounds, read as given
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.settings import LAUNCH_SETTINGS                               # the inline settings
from tests.contract.standins import calls, standin                           # the stand-in and its record

DARK = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'             # the dark palette's settings, compact
LIGHT = '{"worktree":{"bgIsolation":"none"},"theme":"light-ansi"}'           # the light one's
ID, SID, IN = "0000000a", "00000000-0000-4000-8000-0000000000a1", "/p/one"   # a short id, a conversation, a folder
NIGHT, DAY = LAUNCH_SETTINGS["dark"], LAUNCH_SETTINGS["light"]               # what a start passes
BUILT = [                                                                    # (method, its arguments, the whole argv)
    ("launch_argv", (IN, NIGHT, None, None), ("claude", "--bg", "--settings", DARK)),
    ("launch_argv", (IN, DAY, "opus", None, "do it"),
     ("claude", "--bg", "--model", "opus", "--settings", LIGHT, "--", "do it")),
    ("launch_argv", (IN, NIGHT, None, "max", ""), ("claude", "--bg", "--effort", "max", "--settings", DARK)),
    ("launch_argv", (IN, NIGHT, "fable", "low", "--not a flag"),
     ("claude", "--bg", "--model", "fable", "--effort", "low", "--settings", DARK, "--", "--not a flag")),
    ("attach_argv", (ID, IN), ("claude", "attach", ID)),
    ("agents_argv", (IN, NIGHT), ("claude", "agents", "--settings", DARK)),
    ("agents_argv", (IN, DAY, "haiku", "high"),
     ("claude", "agents", "--settings", LIGHT, "--model", "haiku", "--effort", "high")),
    ("resume_argv", (SID, IN, NIGHT), ("claude", "--resume", SID, "--bg", "--settings", DARK)),
    ("resume_argv", (SID, IN, DAY, "made-up label"),
     ("claude", "--resume", SID, "--bg", "--name", "made-up label", "--settings", LIGHT)),
    ("carry_argv", ("/of/a/x.jsonl", IN, NIGHT),                             # another account's conversation, whole
     ("claude", "--bg", "--resume", "/of/a/x.jsonl", "--fork-session", "--settings", DARK)),
    ("carry_argv", ("/of/a/x.jsonl", IN, DAY, "a label"),
     ("claude", "--bg", "--resume", "/of/a/x.jsonl", "--fork-session", "--name", "a label", "--settings", LIGHT)),
    ("carry_argv", ("/of/a/x.jsonl", IN, DAY, "a label", "plan", "low"),     # as the conversation stands there
     ("claude", "--bg", "--resume", "/of/a/x.jsonl", "--fork-session", "--permission-mode", "plan", "--effort", "low",
      "--name", "a label", "--settings", LIGHT)),
    ("go_on_argv", (SID, IN), ("claude", "--bg", "--resume", SID)),          # another word would make a copy
    ("go_on_argv", (SID, IN, DAY, "a label", "plan", "haiku", "low"),        # the same conversation, as it stands
     ("claude", "--bg", "--resume", SID, "--permission-mode", "plan", "--model", "haiku", "--effort", "low",
      "--name", "a label", "--settings", LIGHT)),
    ("restart_argv", (ID, IN), ("claude", "respawn", ID)),
    ("login_argv", (IN,), ("claude", "auth", "login")),
    ("logout_argv", (IN,), ("claude", "auth", "logout")),
]
RUN = [                                                                      # (method, arguments before the folder,
    ("list_raw", (), (), ["agents", "--json", "--all"], 30.0),               # after it, what `claude` gets, the bound)
    ("resume", (SID,), (NIGHT,), ["--resume", SID, "--bg", "--settings", DARK], 120.0),
    ("resume", (SID,), (NIGHT, "a label"), ["--resume", SID, "--bg", "--name", "a label", "--settings", DARK], 120.0),
    ("stop", (ID,), (), ["stop", ID], 120.0),
    ("remove", (ID,), (), ["rm", ID], 120.0),
    ("respawn", (ID,), (), ["respawn", ID], 120.0),
    ("logs", (ID,), (), ["logs", ID], 120.0),
    ("logout", (), (), ["auth", "logout"], 120.0),
    ("version", (), (), ["--version"], 10.0),
    ("login", (), (), ["auth", "status", "--json"], 10.0),
    ("standing", (), (), ["auth", "status", "--json"], 10.0),                # `login`'s run, and the folder it names
    ("auth_status", (), (), ["auth", "status", "--json"], 10.0),
]
ELSEWHERE = {"run_launch", "run_resume", "installed_program"}                # the three with a check of their own below


@pytest.fixture
def world(tmp_path, monkeypatch):
    """The adapter over a PATH that holds the stand-in alone; the folder every case runs in; the stand-in's record;
    each run's bound, in order."""
    folder, bounds, run = tmp_path / "project", [], _process.run             # a session's folder; the bounds; the real run
    folder.mkdir()                                                           # a run needs it
    record = tmp_path / "record.jsonl"                                       # one line a call
    standin(tmp_path / "bin", "claude", record=record, stdout="[]")          # a harmless answer to everything

    async def bounded(argv, cwd, env, timeout_s, max_bytes):
        """The real run, its bound kept."""
        bounds.append(timeout_s)                                             # as the adapter gave it
        return await run(argv, cwd, env, timeout_s, max_bytes)               # nothing else changes
    monkeypatch.setattr(_process, "run", bounded)                            # for this test
    cli = ClaudeCli(Env({"PATH": str(tmp_path / "bin"), "HOME": str(tmp_path)}))  # nothing of the person's
    return cli, str(folder.resolve()), record, bounds                        # for the case


@pytest.mark.parametrize("method, args, argv", BUILT, ids=[f"{m}-{n}" for n, (m, _a, _v) in enumerate(BUILT)])
def test_a_built_line_is_as_frozen(method, args, argv):
    """The line handed out for the pane, whole, with its folder."""
    line = getattr(ClaudeCli(env=None), method)(*args)                       # the builders read no environment
    assert (line.argv, line.cwd) == (argv, IN)                               # word by word, in the folder given


@pytest.mark.parametrize("method, before, after, argv, bound", RUN, ids=[f"{r[0]}-{n}" for n, r in enumerate(RUN)])
def test_a_run_line_is_as_frozen(world, method, before, after, argv, bound):
    """What `claude` receives, where, and how long it may take: one run a call."""
    cli, folder, record, bounds = world                                      # the stand-in's world
    asyncio.run(getattr(cli, method)(*before, folder, *after))               # as a use case calls it
    assert [(c["argv"], c["cwd"]) for c in calls(record)] == [(argv, folder)]  # one run, word by word
    assert bounds == [bound]                                                 # its bound in seconds


def test_a_launch_runs_the_line_it_is_given_and_no_other(world):
    """`run_launch` runs a launch's line whole, prompt included, and refuses any other line before it runs."""
    cli, folder, record, bounds = world                                      # the stand-in's world
    asyncio.run(cli.run_launch(cli.launch_argv(folder, NIGHT, "opus", "high", "do it")))  # a caller's start
    with pytest.raises(ValueError, match="^not a launch line"):              # refused
        asyncio.run(cli.run_launch(cli.attach_argv(ID, folder)))             # the pane's line
    assert [(c["argv"], c["cwd"]) for c in calls(record)] == [
        (["--bg", "--model", "opus", "--effort", "high", "--settings", DARK, "--", "do it"], folder)]  # one run
    assert bounds == [120.0]                                                 # a launch's bound


def test_a_resume_runs_the_line_it_is_given_and_no_other(world):
    """`run_resume` runs a resume's line whole, as `resume` does, and refuses any other line before it runs."""
    cli, folder, record, bounds = world                                      # the stand-in's world
    asyncio.run(cli.run_resume(cli.resume_argv(SID, folder, NIGHT, "a label")))  # built first, run after
    with pytest.raises(ValueError, match="^not a resume line"):              # refused
        asyncio.run(cli.run_resume(cli.launch_argv(folder, NIGHT, None, None)))  # a start's line
    assert [(c["argv"], c["cwd"]) for c in calls(record)] == [
        (["--resume", SID, "--bg", "--name", "a label", "--settings", DARK], folder)]  # one run
    assert bounds == [120.0]                                                 # a resume's bound


def test_the_installed_program_is_looked_up_and_never_run(world, tmp_path):
    """`installed_program` answers the file a run would start, and starts nothing."""
    cli, _folder, record, bounds = world                                     # the stand-in's world
    assert asyncio.run(cli.installed_program()) == str((tmp_path / "bin" / "claude").resolve())  # the PATH's own
    assert calls(record) == [] and bounds == []                              # nothing ran


def test_every_public_method_has_a_frozen_line():
    """A method added to the adapter is written here too, or this fails."""
    public = {n for n, _ in inspect.getmembers(ClaudeCli, callable) if not n.startswith("_")}  # what use cases call
    assert public == {m for m, *_ in BUILT} | {m for m, *_ in RUN} | ELSEWHERE  # each frozen above
