"""A program's words, safe to show beside the app's own (`model/terminal/safe_text`). Would catch: a title that adds a
second line, turns a name around, hides half of a command or pushes the rest of a row out of sight.
"""
import random                                                                # any text at all, from fixed seeds
import re                                                                    # what was written out, read back
import unicodedata                                                           # what each character is

import pytest                                                                # the tables

from ade.model.terminal.safe_text import escaped, one_line                   # under test

IGNORABLE = ((0xad, 0xad), (0x34f, 0x34f), (0x61c, 0x61c), (0x115f, 0x1160), (0x17b4, 0x17b5), (0x180b, 0x180f),
             (0x200b, 0x200f), (0x202a, 0x202e), (0x2060, 0x206f), (0x3164, 0x3164), (0xfe00, 0xfe0f), (0xfeff, 0xfeff),
             (0xffa0, 0xffa0), (0xfff0, 0xfff8), (0x1bca0, 0x1bca3), (0x1d173, 0x1d17a), (0xe0000, 0xe0fff))  # what
#                                                                              Unicode 17 says to draw as nothing
#                                                                              (Default_Ignorable_Code_Point)


@pytest.mark.parametrize("text, shown, written", [                           # as a title; as an argument to agree to
    ("Fix the build", "Fix the build", "Fix the build"),                     # as it is
    ("è ✓ 字 \U0001f389", "è ✓ 字 \U0001f389", "è ✓ 字 \U0001f389"),            # in any writing, also from the right
    ("\u05e9\u05dc\u05d5\u05dd", "\u05e9\u05dc\u05d5\u05dd", "\u05e9\u05dc\u05d5\u05dd"),
    ("C:\\x -c 'a; b' <i>", "C:\\x -c 'a; b' <i>", "C:\\x -c 'a; b' <i>"),   # signs mean nothing here: no shell or HTML
    # a second line, made to look like one of the app's own
    ("a\nb", "a b", "a\\u{a}b"), ("a\r\nb", "a b", "a\\u{d}\\u{a}b"), ("a\x0bb", "a b", "a\\u{b}b"),
    ("a\x0cb", "a b", "a\\u{c}b"), ("a\x85b", "a b", "a\\u{85}b"),           # breaks that few people know of
    ("a\u2028b", "a b", "a\\u{2028}b"), ("a\u2029b", "a b", "a\\u{2029}b"),
    # blanks that push the rest out of sight, or that nobody notices at the end of a name
    ("a      b", "a b", "a" + "\\u{20}" * 6 + "b"), (" a ", "a", "\\u{20}a\\u{20}"), ("a\tb", "a b", "a\\u{9}b"),
    ("a\u3000\u2003b", "a b", "a\\u{3000}\\u{2003}b"), ("a\u00a0b", "a b", "a\\u{a0}b"),
    # controls: a colour or a command where the text ends in another terminal, a bell, letters rubbed out, a text that
    # ends early for a program written in C
    ("\x1b[31mred", "[31mred", "\\u{1b}[31mred"), ("a\x9b31mb", "a31mb", "a\\u{9b}31mb"), ("a\x07b", "ab", "a\\u{7}b"),
    ("safe\x08\x08", "safe", "safe\\u{8}\\u{8}"), ("a\x00b", "ab", "a\\u{0}b"), ("a\x7fb", "ab", "a\\u{7f}b"),
    # a change of direction: `x\u202egnp.exe` is read as «xexe.png»
    ("x\u202egnp.exe", "xgnp.exe", "x\\u{202e}gnp.exe"), ("a\u2066b\u2069", "ab", "a\\u{2066}b\\u{2069}"),
    ("a\u200fb", "ab", "a\\u{200f}b"), ("a\u061cb", "ab", "a\\u{61c}b"),
    # signs nobody sees: two names that look the same and are not
    ("pay\u200bpal", "paypal", "pay\\u{200b}pal"), ("a\u200db", "ab", "a\\u{200d}b"), ("\ufeffa", "a", "\\u{feff}a"),
    ("a\u2060b", "ab", "a\\u{2060}b"), ("a\u00adb", "ab", "a\\u{ad}b"),
    # a whole text for a machine inside one for a person: tags, and selectors of a variant
    ("a\U000e0072\U000e006d", "a", "a\\u{e0072}\\u{e006d}"), ("a\ufe0f\U000e0101", "a", "a\\u{fe0f}\\u{e0101}"),
    # letters with no picture: a name that is not empty and looks so
    ("\u3164\u115f\u2800\uffa0", "", "\\u{3164}\\u{115f}\\u{2800}\\u{ffa0}"),
    # what shows as whatever a font has there: private and unknown characters
    ("a\ue0a0b", "ab", "a\\u{e0a0}b"), ("a\uffffb", "ab", "a\\u{ffff}b"), ("a\u0378b", "ab", "a\\u{378}b"),
    # half of a pair, which no page can be sent
    ("a\ud800b", "ab", "a\\u{d800}b"),
    # a pile of accents that draws over the lines above, one that strikes out the app's own word before it
    ("e" + "\u0301" * 6, "e" + "\u0301" * 4, "e" + "\u0301" * 4 + "\\u{301}" * 2),
    ("e" + "\u0301\u200d" * 6, "e" + "\u0301" * 4, "e" + "\u0301\\u{200d}" * 4 + "\\u{301}\\u{200d}" * 2),
    ("a" + "\u0489\u20dd" * 3, "a" + "\u0489\u20dd" * 2, "a" + "\u0489\u20dd" * 2 + "\\u{489}\\u{20dd}"),
    ("\u0336ab", "ab", "\\u{336}ab"), ("a \u0336b", "a b", "a \\u{336}b"),   # and none where there is no letter
    # but a letter that has two of them in its language, a Thai one and a Vietnamese one, stays whole
    ("\u0e17\u0e35\u0e48 e\u0323\u0302", "\u0e17\u0e35\u0e48 e\u0323\u0302", "\u0e17\u0e35\u0e48 e\u0323\u0302"),
    ("", "", ""),                                                            # nothing
])
def test_why_each_character_is_let_through_or_not(text, shown, written):
    # Catches: a character that means one thing to the program and another to the person who reads it.
    assert one_line(text) == shown                                           # left out, or a plain blank
    assert escaped(text) == written                                          # written out: nothing is hidden


@pytest.mark.parametrize("text, longest, shown", [
    ("12345", 5, "12345"), ("123456", 5, "1234…"), ("1234 6789", 6, "1234…"),  # the mark counts; no blank before it
    ("a\u200b" * 5, 5, "aaaaa"),                                             # counted once cleaned
    ("x" * 3000, 200, "x" * 199 + "…"), ("ab", 1, "…"),                      # a row and a notice have an end
])
def test_a_line_has_a_length_and_says_when_it_was_cut(text, longest, shown):
    # Catches: a message of two thousand letters in a row of the list; one that was cut and looks whole.
    assert one_line(text, longest) == shown and len(shown) <= longest
    assert one_line("x" * 201) == "x" * 199 + "…"                            # the length when none is said


def test_nothing_that_unicode_says_to_draw_as_nothing_is_let_through():
    # Hostile: a character nobody thought of. What must hold: the whole of Unicode's own list is held, not a choice.
    points = [point for first, last in IGNORABLE for point in range(first, last + 1)]  # each of them
    assert len(points) == 4174                                               # as many as in its file
    assert [hex(point) for point in points if one_line(f"a{chr(point)}b") != "ab"] == []  # none in a title
    assert [hex(point) for point in points if chr(point) in escaped(f"a{chr(point)}b")] == []  # none in an argument


def test_an_argument_is_never_cut():
    # Hostile: a command whose dangerous end is far to the right. What must hold: it is all there to be read.
    assert escaped("x" * 5000 + "; rm -rf ~") == "x" * 5000 + "; rm -rf ~"


@pytest.mark.parametrize("seed", range(20))
def test_whatever_a_program_writes(seed):
    # Hostile: any characters at all. What must hold: a title is one line of characters that are seen, which can be
    # sent to a page and does not change when cleaned again; an argument can be read back, so nothing was lost.
    chance = random.Random(seed)                                             # the same at every run
    odd = [*range(0x00, 0xb0), *range(0x300, 0x310), *range(0x2000, 0x2070), 0xd800, 0xe000, 0xe0041, 0xfe0f, 0x3164,
           0x489]                                                            # what the table above is about
    for _ in range(200):                                                     # many short texts
        text = "".join(chr(chance.choice([chance.choice(odd), chance.randrange(0x110000)])) for _ in range(30))
        line = one_line(text, 20)                                            # as a title
        assert len(line) <= 20 and line == one_line(line, 20) and line.encode() is not None  # sent, and steady
        assert not any(unicodedata.category(letter)[0] == "C" or letter.isspace() and letter != " " for letter in line)
        shown = escaped(text)                                                # as an argument
        assert re.sub(r"\\u\{([0-9a-f]+)\}", lambda one: chr(int(one[1], 16)), shown) == text  # all of it
        assert not any(unicodedata.category(letter)[0] == "C" for letter in shown)
