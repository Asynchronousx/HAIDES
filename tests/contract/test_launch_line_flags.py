"""A launch line writes a flag only for a named value: `--model <m>` for a named model, `--effort <e>` for a named
effort, nothing for `None` (Claude Code's own default), the two flags in that order before `--settings`; built alike
by the real adapter and the fake. Would catch: `--model None`, an empty flag, a flag written for a value not given, the
flags after the prompt's `--`, or the word `auto` reaching the line.
"""
import pytest                                                                # parametrised sides and cases

from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.model.command_line import CommandLine                               # a line and its folder
from ade.model.settings import LAUNCH_SETTINGS                               # the inline settings
from tests.fakes.claude_cli import FakeClaudeCli                             # follows the real one

DARK = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'             # written out


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("model, effort, flags", [
    ("opus", "high", ("--model", "opus", "--effort", "high")),               # both named
    ("opus", None, ("--model", "opus")),                                     # the effort Claude Code's own
    (None, "high", ("--effort", "high")),                                    # the model Claude Code's own
    (None, None, ()),                                                        # both Claude Code's own
])
def test_each_flag_only_for_a_named_value(which, model, effort, flags):
    """The four combinations of a named value and `None`: the flags present and absent exactly, with and without a
    prompt."""
    cli = ClaudeCli(env=None) if which == "real" else FakeClaudeCli()        # the builders read no environment
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], model, effort) == CommandLine(
        ("claude", "--bg", *flags, "--settings", DARK), "/p/one")            # no prompt
    assert cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], model, effort, "made-up prompt") == CommandLine(
        ("claude", "--bg", *flags, "--settings", DARK, "--", "made-up prompt"), "/p/one")  # the prompt last


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("model, effort", [("auto", None), (None, "auto"), ("auto", "auto")])
def test_the_word_auto_builds_no_line(which, model, effort):
    """`auto` is the page's word for no value, turned to `None` before any adapter: here it is a value outside its
    list, refused before a line exists."""
    cli = ClaudeCli(env=None) if which == "real" else FakeClaudeCli()        # either side
    with pytest.raises(ValueError, match="must be one of "):                 # refused, named
        cli.launch_argv("/p/one", LAUNCH_SETTINGS["dark"], model, effort)    # no line built
