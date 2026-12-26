"""The launch line says the model and the effort it is given: `claude --bg --model <m> --effort <e> --settings <inline
json> [-- <prompt>]`, built alike by the real adapter and the fake; each value checked against its list before a line
is built; still no `--session-id`. `None` writes no flag (`test_launch_line_flags.py`). Would catch: a launch without
the model or the effort it was given, the two flags after the prompt's `--` (read as the prompt), a value outside its
list put on the line, or a fake that builds another line.
"""
import pytest                                                                # parametrised sides, refusals

from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.model.command_line import CommandLine                               # a line and its folder
from ade.model.settings import LAUNCH_SETTINGS                               # the inline settings
from tests.fakes.claude_cli import FakeClaudeCli                             # follows the real one

DARK = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'             # written out


@pytest.mark.parametrize("which", ["real", "fake"])
def test_the_two_flags_come_before_the_settings_and_the_prompt(which):
    """Both values on the line, in that order, before `--settings`; the prompt after a bare `--`, one argument."""
    cli = ClaudeCli(env=None) if which == "real" else FakeClaudeCli()        # the builders read no environment
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], "opus", "high") == CommandLine(
        ("claude", "--bg", "--model", "opus", "--effort", "high", "--settings", DARK), "/p/one")
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], "haiku", "max", "--model sonnet") == CommandLine(
        ("claude", "--bg", "--model", "haiku", "--effort", "max", "--settings", DARK, "--", "--model sonnet"), "/p/one")
    line = cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], "fable", "xhigh", "made-up prompt")  # redacted for a log
    assert line.redacted() == ("claude", "--bg", "--model", "fable", "--effort", "xhigh", "--settings", DARK, "--",
                               "<prompt>")                                   # the two values stay, the prompt goes


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("model, effort, named", [
    ("claude-opus-5", "high", "model"), ("Opus", "high", "model"), ("", "high", "model"),
    ("opus", "ultra", "effort"), ("opus", "", "effort"), ("--settings", "low", "model"),
])
def test_a_value_outside_its_list_builds_no_line(which, model, effort, named):
    """A model or an effort that is not one of its list raises `ValueError` naming which, before a line exists."""
    cli = ClaudeCli(env=None) if which == "real" else FakeClaudeCli()        # either side
    with pytest.raises(ValueError, match=f"^the {named} must be one of "):    # refused, named
        cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], model, effort)    # no line built
