"""Contract of `ClaudeCli.resume`: the one line that continues a conversation here in the background,
`claude --resume <session-id> --bg --settings <inline json>`, run in the session's folder with no pty, bounded as a
launch is; no model, no effort, no prompt; with the app's label of the conversation, `--name
<label>` after `--bg`, and with none no name at all. The real `claude` is never run: the stand-in of
`test_claude_cli.py` records each call."""
import asyncio                                                               # the adapter's coroutines

import pytest                                                                # parametrised cases

from ade.adapters.claude import cli as cli_module                            # its bounds
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.model.command_line import CliError                                  # the typed failure
from ade.model.settings import LAUNCH_SETTINGS                               # the inline launch settings
from tests.contract.standins import calls                                    # what the stand-in received
from tests.contract.test_claude_cli import DARK, LIGHT, claude, world        # noqa: F401 — the fixture and the stand-in
from tests.fakes.claude_cli import FakeClaudeCli                             # the fake, same line

SID = "00000000-0000-4000-8000-0000000000b1"                                 # a made-up conversation id


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("label, named", [(None, []), ("my parser", ["--name", "my parser"])], ids=["none", "label"])
def test_the_resume_line_is_exact_in_its_folder(world, which, label, named):
    # Catches: a resume that drifted from the measured line (a `--model`, an `--effort`, a prompt, or a name with no
    # label, that would start something else than the conversation as it was), a label lost on the way (the woken
    # session named as Claude Code named it), run from the backend's folder, or a fake that runs
    # another line than the real one.
    claude(world, stdout="backgrounded · 0000abcd (idle — send a prompt to start)\n")  # as measured
    cli = world["cli"] if which == "real" else FakeClaudeCli()               # both sides
    result = asyncio.run(cli.resume(SID, world["project"], LAUNCH_SETTINGS["dark"], label))  # in its folder
    expected = ["--resume", SID, "--bg", *named, "--settings", DARK]         # written out
    line = result.line                                                       # what ran, and where
    assert (list(line.argv), line.cwd) == (["claude", *expected], world["project"])  # the line and its folder
    if which == "real":                                                      # the stand-in received it
        assert [(c["argv"], c["cwd"]) for c in calls(world["record"])] == [(expected, world["project"])]
        assert (result.code, result.stdout) == (0, "backgrounded · 0000abcd (idle — send a prompt to start)\n")
    else:                                                                    # the fake recorded the same
        assert [(list(x.argv), x.cwd) for x in cli.lines] == [(["claude", *expected], world["project"])]
    light = asyncio.run(cli.resume(SID, world["project"], LAUNCH_SETTINGS["light"], label))  # the other palette kind
    assert list(light.line.argv) == ["claude", "--resume", SID, "--bg", *named, "--settings", LIGHT]


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("bad", ["", "-x", "--help", "a\0b"])
def test_an_id_that_reads_as_a_flag_is_refused_before_anything_runs(world, which, bad):
    # Catches: an id `claude` would read as a flag (a stray `--help`, or worse), or no id at all, reaching the line.
    claude(world)                                                            # anything would answer 0
    cli = world["cli"] if which == "real" else FakeClaudeCli()               # both sides
    with pytest.raises(ValueError):                                          # refused before any line runs
        asyncio.run(cli.resume(bad, world["project"], LAUNCH_SETTINGS["dark"]))
    assert calls(world["record"]) == [] and (which == "real" or cli.lines == [])  # nothing ran
    with pytest.raises(ValueError):                                          # a line with no folder
        asyncio.run(cli.resume(SID, "", LAUNCH_SETTINGS["dark"]))


def test_a_failed_resume_comes_back_as_written_and_a_hang_is_bounded(world, monkeypatch):
    # Catches: Claude Code's own words rephrased or lost (the card says them as written), or a resume that never
    # answers holding the bring for good (bounded as a launch: `RUN_TIMEOUT_S`).
    claude(world, code=1, stderr="made-up refusal of the resume\n")          # a failure with words
    result = asyncio.run(world["cli"].resume(SID, world["project"], LAUNCH_SETTINGS["dark"]))
    assert (result.code, result.stderr) == (1, "made-up refusal of the resume\n")  # a result, as written
    monkeypatch.setattr(cli_module, "RUN_TIMEOUT_S", 0.5)                    # a short bound for the test
    claude(world, sleep=60)                                                  # never answers in time
    assert asyncio.run(world["cli"].resume(SID, world["project"], LAUNCH_SETTINGS["dark"])).code is None  # timed out


def test_the_fake_resume_is_scripted_through_outcomes():
    # Catches: a fake that cannot give the three answers the bring's tests need (the same id listed, another id
    # listed, a failure with words), or one that changes how the existing commands answer.
    fake = FakeClaudeCli(entries=[])                                         # nothing listed
    entry = {"id": "0000abcd", "kind": "background", "cwd": "/p", "startedAt": 1, "state": "blocked",
             "sessionId": SID}                                               # what the resume lists afterwards
    fake.outcomes["resume"] = (0, "backgrounded · 0000abcd\n", "", entry)    # the same id, listed by the next read
    assert asyncio.run(fake.resume(SID, "/p", LAUNCH_SETTINGS["dark"])).code == 0
    assert asyncio.run(fake.list_raw("/home")) == [entry]                    # listed from now on
    fake.outcomes["resume"] = (1, "", "made-up words\n")                     # a failure with words, nothing listed
    failed = asyncio.run(fake.resume(SID, "/p", LAUNCH_SETTINGS["dark"]))
    assert (failed.code, failed.stderr) == (1, "made-up words\n") and asyncio.run(fake.list_raw("/home")) == [entry]
    fake.outcomes["resume"] = CliError("claude could not start in /p", failed)  # a program that cannot start
    with pytest.raises(CliError):
        asyncio.run(fake.resume(SID, "/p", LAUNCH_SETTINGS["dark"]))
    assert [c[0] for c in fake.calls] == ["resume", "list_raw", "resume", "list_raw", "resume"]  # each recorded


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("bad", ["", "-x", "--help", "a\0b", "two\nlines"])
def test_a_label_that_reads_as_a_flag_is_refused_before_anything_runs(world, which, bad):
    # Catches: a label `claude` would read as an option, or one that breaks the line, on `--name`.
    claude(world)                                                            # anything would answer 0
    cli = world["cli"] if which == "real" else FakeClaudeCli()               # both sides
    with pytest.raises(ValueError):                                          # refused before any line runs
        asyncio.run(cli.resume(SID, world["project"], LAUNCH_SETTINGS["dark"], bad))
    assert calls(world["record"]) == [] and (which == "real" or cli.lines == [])  # nothing ran
