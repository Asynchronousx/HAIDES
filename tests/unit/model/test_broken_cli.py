"""What a line that failed says of its CLI (`model/broken_cli`): the words of the systems and the shells for a program
that is not there, as each writes them, and the line that is worth reading."""
import pytest                                                                # one case a sentence

from ade.model.broken_cli import error_line, fails, lacks, last_line, silent  # under test
from ade.model.command_line import CliResult, CommandLine                    # how a line ended


def ended(code, stderr="", stdout="") -> CliResult:
    """How a check line ended."""
    return CliResult(CommandLine(("madeup", "--version"), "/home/user"), code, stdout, stderr)


@pytest.mark.parametrize("code, said, program", [
    (127, "/usr/bin/env: 'node': No such file or directory", "node"),        # coreutils
    (127, "/usr/bin/env: ‘node’: No such file or directory", "node"),        # with the quotes of a language
    (127, "env: node: No such file or directory", "node"),                   # the second system's
    (127, "env: can't execute 'node': No such file or directory", "node"),   # busybox
    (127, "/home/user/bin/madeup: line 3: node: command not found", "node"),  # bash
    (127, "/bin/sh: 1: node: not found", "node"),                            # dash
    (127, "zsh:1: command not found: node", "node"),                         # zsh
    (1, "'node' is not recognized as an internal or external command,\noperable program or batch file.", "node"),
    (1, "module not found", None), (127, "", None),                          # its own failure; nothing said
    (1, "/usr/bin/env: 'node': No such file or directory", None),            # said, but not why it ended
])
def test_the_program_it_runs_with_is_read_from_each_ones_sentence(code, said, program):
    # Catches: «does not work» with an exit code, where one word says what to install.
    assert lacks(ended(code, said)) == program


def test_the_line_worth_reading_is_the_error_not_the_end_of_its_trace():
    # Catches: «at Object.<anonymous>» told as the reason; control characters in the window.
    assert last_line(ended(1, "warning\nTypeError: made up\n    at main.js:1\n")) == "TypeError: made up"
    assert last_line(ended(1, "", "one\ntwo\x07\n\n")) == "two" and last_line(ended(1)) == ""
    assert error_line(ended(1, "cli.js:7\n  ^\nError: no network\x07\n    at main.js:1\n")) == "Error: no network"
    assert error_line(ended(1, "no network\nand more")) == "" == error_line(ended(1))   # then all of it is shown


def test_each_verdict_says_the_command_what_became_of_it_and_the_next_step():
    # Catches: a crash told as «exit code -11»; a card with no line to run.
    crashed = fails("madeup", "Made up", "madeup --version", ended(-11))
    assert crashed.lines == ("`madeup --version` was ended by the system (signal 11) and printed nothing.",
                             "To see the whole of it, run this in a terminal:", "madeup --version")
    lost = fails("madeup", "Made up", "madeup --version", ended(127, "env: node: No such file or directory"))
    assert (lost.kind, lost.title) == ("madeup-fails", "Made up cannot find node")
    assert lost.lines[2] == "Put node where this app finds it, or: to see the whole of it, run this in a terminal:"
    hangs = silent("madeup", "Made up", "madeup --version", 10.0)
    assert (hangs.kind, hangs.lines[-1]) == ("madeup-silent", "madeup --version") and "within 10 s" in hangs.lines[0]
