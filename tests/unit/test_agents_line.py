"""The agent view's command line: `ClaudeCli.agents_argv` builds `claude agents --settings <json>
[--model <m>] [--effort <e>]` in the folder, with the checks a launch line makes, and its fake builds the same line. Nothing is
run.
"""
import pytest                                                                # a refusal

from ade.adapters.claude.cli import ClaudeCli                                # the line's builder
from ade.model.command_line import CommandLine                               # a line and its folder
from tests.fakes.claude_cli import FakeClaudeCli                             # the twin

DARK = {"worktree": {"bgIsolation": "none"}, "theme": "dark-ansi"}           # a start's settings, dark palette
INLINE = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'           # as one argument, compact
FOLDER = "/home/user/project-1"                                              # a made-up folder


def test_the_line_names_the_view_its_settings_and_only_the_flags_given():
    # Catches: a prompt, `--cwd` (which limits the view to one folder), `--json` (which prints and exits), a flag
    # written for a value left out, or a line apart from its folder.
    cli = ClaudeCli(env=None)                                                # it reads no env to build a line
    assert cli.agents_argv(FOLDER, DARK) == CommandLine(("claude", "agents", "--settings", INLINE), FOLDER)
    assert cli.agents_argv(FOLDER, DARK, "opus", "high").argv[4:] == ("--model", "opus", "--effort", "high")
    assert cli.agents_argv(FOLDER, DARK, None, "low").argv[4:] == ("--effort", "low")  # the effort alone
    assert cli.agents_argv(FOLDER, DARK, "haiku").argv[4:] == ("--model", "haiku")      # the model alone


@pytest.mark.parametrize("args, words", [
    (("", DARK), "a claude command line needs its working directory"),      # no folder
    ((FOLDER, DARK, "--made-up"), "the model must be one of"),              # not one of the four aliases
    ((FOLDER, DARK, "opus", "huge"), "the effort must be one of"),          # not one of the five levels
])
def test_the_line_makes_the_checks_a_launch_line_makes(args, words):
    # Catches: a made-up value or a missing folder reaching Claude Code, read there as a flag or another folder.
    with pytest.raises(ValueError, match=words):                             # refused before a line exists
        ClaudeCli(env=None).agents_argv(*args)                               # nothing built


def test_the_fake_builds_the_real_line():
    # Catches: a fake line that differs from the real one, so that a use-case test passes on a line never run.
    assert FakeClaudeCli().agents_argv(FOLDER, DARK, "sonnet", "max") == ClaudeCli(env=None).agents_argv(
        FOLDER, DARK, "sonnet", "max")                                       # built by the same code
