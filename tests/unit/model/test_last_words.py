"""The line that says why a program ended (`model/terminal/last_words`). The bytes are those that the real CLIs printed on
25 December, each run into a failure of its own; the folders in them are made up."""
import pytest                                                                # one case a CLI

from ade.model.terminal.last_words import KEPT, LastWords, reason            # under test


def why(*pieces: bytes) -> str:
    """Of a program that printed these, one after another."""
    words = LastWords()
    for piece in pieces:
        words.read(piece)
    return words.why


SWITCH = ("\x1b[90m┌\x1b[39m  Switch account\r\n\x1b[90m│\x1b[39m\r\n\x1b[31m■\x1b[39m  No stored credentials found\r\n"
          "\x1b[90m│\x1b[39m\r\n\x1b[90m└\x1b[39m  Failed\r\n\r\n")          # OpenCode 2.6.7, `auth switch` with none
LEFT = ("\x1b[36m└\x1b[39m\x1b[999D\x1b[17A\x1b[1B\x1b[J\x1b[31m■\x1b[39m  Select integration\r\n\x1b[90m│\x1b[39m"
        "\x1b[9m\x1b[2m\x1b[22m\x1b[29m\r\n\x1b[?25h\x1b[90m└\x1b[39m  Cancelled\r\n\r\n")  # its login, left
FLAG = ("  \x1b[36mserve\x1b[0m   Start the server\r\n\x1b[0m\x1b[31m\r\n\x1b[1m\x1b[31mERROR\x1b[0m\r\n"
        "  Unrecognized flag: --nosuch in command opencode\x1b[0m\x1b[0m\r\n")
CONFIG = ("Error: loading config.toml:\r\n/home/user/.codex/config.toml:1:9: string values must be quoted, expected "
          "literal string\r\n  |\r\n1 | model = \r\n  |         ^\r\n")      # Codex 0.180.0, its settings broken
OPTION = ("\x1b[1m\x1b[31merror:\x1b[0m unexpected argument '\x1b[33m--nosuch\x1b[0m' found\r\n\r\n  \x1b[32mtip:\x1b[0m "
          "to pass '--nosuch' as a value, use '-- --nosuch'\r\n\r\nUsage: codex [OPTIONS] [PROMPT]\r\n\r\n"
          "For more information, try '\x1b[1m--help\x1b[0m'.\r\n")
WARNED = ("\x1b[31mError: Unknown option: --nosuch\x1b[39m\r\n\x1b[33mWarning: No models available. Use /login. See:"
          "\x1b[39m\r\n\x1b[33m  /home/user/docs/models.md\x1b[39m\r\n")      # Pi


@pytest.mark.parametrize("printed, line", [
    (SWITCH, "No stored credentials found"), (LEFT, "Cancelled"),
    (FLAG, "Unrecognized flag: --nosuch in command opencode"),
    (CONFIG, "Error: loading config.toml: /home/user/.codex/config.toml:1:9: string values must be quoted, expected "
             "literal string"),
    (OPTION, "error: unexpected argument '--nosuch' found"), (WARNED, "Error: Unknown option: --nosuch"),
    ("error: unknown option '--nosuch'\r\n", "error: unknown option '--nosuch'"),  # Claude Code 2.1.358
    ("\x1b[2J\x1b[H│ Nobody is signed in │\x1b[2;1H│ run `madeup login` │\x1b[3;1H└────┘", "run `madeup login`"),
], ids=("opencode", "left", "flag", "codex settings", "codex option", "pi", "claude code", "a screen"))
def test_the_line_that_says_why_is_found_in_what_the_real_ones_print(printed, line):
    """Catches: «Failed» for the reason; half of one that goes on in the next line; `| ^`, or a hint, in its place; the
    frame around it; a screen drawn by places taken for one line."""
    assert why(printed.encode()) == line


def test_nothing_said_is_nothing_and_a_word_alone_is_told_when_there_is_no_other():
    assert (why(), why(b"\r\n\x1b[0m \xe2\x94\x82\r\n"), why(b"Failed\r\n"), reason(["", "Error:"])) == \
        ("", "", "Failed", "Error:")


def test_a_reason_is_heard_in_pieces_made_safe_and_no_longer_than_a_line():
    """A letter and a colour cut in two; marks that turn the text round; the end alone of a long output is kept, and a
    test's or a log's look at the object shows none of it."""
    drawn = "\x1b[31mGe\u202eht \x07nicht: für\x1b[0m mich\r\n".encode()
    assert why(*(drawn[at:at + 1] for at in range(len(drawn)))) == "Geht nicht: für mich"
    assert why(b"error: first\r\n" + b"x" * KEPT, b"\r\nerror: last\r\n") == "error: last"
    words = LastWords(); words.read(b"a secret")
    assert len(why(b"no " * 400)) == 200 and "secret" not in repr(words)
