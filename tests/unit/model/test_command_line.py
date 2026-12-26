"""The command line's neutral types (`model/command_line`): the prompt never reaches a log, a failure carries what was
printed, and Claude Code's adapter raises these classes and none of its own. Would catch: a prompt that follows the `--`
left in a logged line, or a second class of the same name that an `except` would miss.
"""
import pytest                                                                # the lines, the failures

from ade.adapters.claude import cli                                          # what builds the lines
from ade.model import command_line                                           # under test
from ade.model.command_line import CliError, CliResult, CommandLine, ListShapeError, PROMPT_MARK


@pytest.mark.parametrize("argv, shown", [
    (("cli", "stop", "a1"), ("cli", "stop", "a1")),                          # no prompt: as it is
    (("cli", "--bg", "--", "a made-up secret"), ("cli", "--bg", "--", PROMPT_MARK)),  # the prompt marked
    (("cli", "--", "one", "--", "two"), ("cli", "--", PROMPT_MARK)),         # everything after the first `--`
    (("cli", "--"), ("cli", "--", PROMPT_MARK)),                             # nothing after it: marked all the same
])
def test_a_logged_line_never_holds_the_prompt(argv, shown):
    """What `redacted` gives to the log."""
    assert CommandLine(argv, "/p").redacted() == shown                       # never a word of it


@pytest.mark.parametrize("argv, prompts, shown", [
    (("cli", "start", "a made-up secret"), (2,), ("cli", "start", PROMPT_MARK)),  # an argument of its own
    (("cli", "--prompt=a secret", "--model", "x"), (1,), ("cli", PROMPT_MARK, "--model", "x")),  # inside another word
    (("cli", "start", "--"), (2,), ("cli", "start", PROMPT_MARK)),           # one that looks like the mark of the end
    (("cli", "--", "one", "two"), (2,), ("cli", "--", PROMPT_MARK)),         # behind a `--` it was never shown
])
def test_a_prompt_in_another_place_is_not_logged_either(argv, prompts, shown):
    """A CLI that a file describes takes its prompt where its own line has it: the line says where."""
    # Catches: a person's first prompt in the app's log, for every CLI whose line has no `--`.
    assert CommandLine(argv, "/p", prompts).redacted() == shown


def test_a_failure_carries_what_was_printed():
    """The message is the error's text; the whole outcome travels beside it, of the shape error too."""
    result = CliResult(CommandLine(("cli",), "/p"), 3, "out", "err")         # a made-up outcome
    error = ListShapeError("made-up words", result)                          # the narrower of the two
    assert isinstance(error, CliError) and str(error) == "made-up words" and error.result is result


@pytest.mark.parametrize("name", ["CommandLine", "CliResult", "CliError", "ListShapeError"])
def test_the_adapter_raises_the_shared_types(name):
    """An error raised there is caught wherever the shared one is."""
    assert getattr(cli, name) is getattr(command_line, name)                 # one object, two paths
