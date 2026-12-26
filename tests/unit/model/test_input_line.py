"""`model/claude/input_line`: what stands on Claude Code's input line. The screens are those of 2.1.357, 24 December 2026."""
import pytest                                                                # one test for each screen

from ade.model.claude.input_line import unsent

RULE = "\x1b[38;2;136;136;136m" + "─" * 20
MARK = "\x1b[39m❯\u00a0"


@pytest.mark.parametrize("line, stands", [
    ("", False),                                                             # empty
    ("\x1b[38;2;177;185;249m/tasks", True),                                  # typed, in a colour whose numbers hold a 2
    ("abc\x1b[13Gdef", True),                                                # two words
    ("\x1b[2mTry \"fix it\"\x1b[22m", False),                                # a suggestion, dim
    ("\x1b[7mT\x1b[0m\x1b[2mry this\x1b[22m", False),                        # the same, under the cursor
    ("\x1b[2mdim\x1b[22m plain", True),
    ("\r\x1b[2C\x1b[1Bsecond\x1b[10Gline", True),                            # its first line is empty
    ("\r\x1b[2C\x1b[1Bsecond\x1b[10Gpasted\r\x1b[2C\x1b[1Bthird", True),
    ("\r\x1b[2C\x1b[1B──────────── drawn by hand", True),                     # which looks like the rule under it
    ("\r\x1b[1B", False),                                                    # empty lines and nothing else
    ("\x1b[38;5;2mx", True)])                                                # a colour by its number, which is 2
def test_only_words_that_were_typed_stand_there(line, stands):
    # Catches: a suggestion taken for a draft, so that nothing is ever typed; a draft taken for a suggestion.
    screen = f"{RULE}\r\x1b[1B{MARK}older words\r\x1b[1B{RULE}\r\x1b[1B{MARK}{line}\r\x1b[1B{RULE}"
    assert unsent(screen.encode()) is stands


def test_a_screen_without_the_line_is_not_known():
    # Catches: a box that stands over the line read as an empty line.
    assert unsent(f"{RULE}\r\n Do you want to proceed?\r\n ❯ 1. Yes".encode()) is None


def test_a_line_whose_end_was_not_drawn_is_not_known():
    # Catches: half a screen, or a menu's last choice, read as an empty line.
    assert unsent(f"{RULE}\r\x1b[1B{MARK}".encode()) is None


# ---- on Windows: the same screen, drawn once more by the console that a background session runs in ------------------------
GREY = "38;2;136;136;136"                                                    # the rule's colour


def drawn_again(*rows) -> bytes:
    """`rows` as that console writes them, each a list of (text, colour, dim, under the cursor): the colour first, then the
    move, then the text, and what is left of the line erased. In the order of Microsoft's own source (v1.21,
    `src/renderer/vt`: `_RgbUpdateDrawingBrushes`, `_UpdateExtendedAttrs`, `_MoveCursor`, `_PaintUtf8BufferLine`)."""
    out, was = ["\x1b[?25l\x1b[2J\x1b[m\x1b[H"], ("", False, False)
    for number, row in enumerate(rows):
        for place, (text, colour, dim, under) in enumerate(row or [("", "", False, False)]):
            if colour != was[0]:
                out.append(f"\x1b[{colour}m")                                # "" puts everything back
                was = (colour, *was[1:]) if colour else ("", False, False)
            out.append("\x1b[22m" * (was[1] and not dim) + "\x1b[2m" * (dim and not was[1]))
            out.append("\x1b[7m" * (under and not was[2]) + "\x1b[27m" * (was[2] and not under))
            was = (colour, dim, under)
            out.append("\r\n" * (place == 0 and number > 0) + text)
        out.append("\x1b[K")
    return "".join([*out, "\x1b[3;3H\x1b[?25h"]).encode()


def plain(text, colour="", dim=False, under=False):
    return (text, colour, dim, under)


@pytest.mark.parametrize("line, stands", [
    ([[plain("❯\u00a0")]], False),                                           # empty: what every order waited for
    ([[plain("❯\u00a0"), plain(" ", under=True)]], False),                   # with the cursor that Claude Code draws
    ([[plain("❯\u00a0"), plain("y", under=True), plain("es, apply it", dim=True)]], False),  # its suggestion
    ([[plain("❯\u00a0fix it")]], True),
    ([[plain("❯\u00a0"), plain("/tasks", "38;2;177;185;249")]], True),
    ([[plain("❯\u00a0")], [plain("  second line")]], True),
    ([[plain("❯\u00a0")], [plain("  ──────────── drawn by hand")]], True),
    ([[plain("❯\u00a0"), plain("/tasks", "38;2;177;185;249")], [plain("  ────────────", GREY)]], True)])
def test_the_line_is_known_as_a_console_of_windows_draws_it_again(line, stands):
    # Catches: a rule looked for right behind its colour, so that no order ever reached a session on Windows.
    rule = [plain("─" * 20, GREY)]
    screen = drawn_again(rule, [plain("❯ older words", "38;2;255;255;255")], rule, *line, rule, [plain("  ? for help", dim=True)])
    assert unsent(screen) is stands


def test_a_menu_in_that_console_is_no_empty_line():
    # Catches: a choice of a menu read as the line, and the order's Enter taken for an answer.
    assert unsent(drawn_again([plain("─" * 20, GREY)], [plain("❯\u00a01. Yes")], [plain("  2. No")])) is None


def test_a_screen_that_only_says_it_attaches_is_not_known():
    # Catches: the words before the chat taken for the chat (`usecases/unseen` waits for it).
    assert unsent("\x1b[?1049h\x1b[2J\x1b[H\x1b[?2004h\r\n  \x1b[2mAttaching…\x1b[0m\r\n".encode()) is None
