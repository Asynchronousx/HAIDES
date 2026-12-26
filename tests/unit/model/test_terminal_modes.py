"""What a page that comes back must be told about its terminal (`model/terminal/modes`). Would catch: a program whose
mouse, arrows or pasted text no longer work after the page came back; a page frozen by a frame begun and never ended; a
cursor still hidden, or a keyboard still changed, when the program has left; a title that writes into the replay.
"""
import random                                                                # made-up streams, from fixed seeds
from dataclasses import replace                                              # what a replay leaves out

import pytest                                                                # the tables

from ade.model.terminal.modes import Modes, apply, replay                    # under test
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences
from tests.unit.model.test_terminal_cuts import CUTS                         # what real programs sent


def after(text: str, modes: Modes = Modes()) -> Modes:
    """The modes after a program wrote `text`."""
    return apply(modes, read(b"", text.encode())[0])


@pytest.mark.parametrize("said, kept", [
    ("\x1b[?1h", Modes(switches=("?1h",))),                                  # the arrows, as vim and less want them
    ("\x1b[?66h", Modes(switches=("?66h",))),                                # the keypad
    ("\x1b=", Modes(switches=("?66h",))),                                    # the same, in its older form
    ("\x1b[?25l", Modes(switches=("?25l",))),                                # no cursor
    ("\x1b[?7l", Modes(switches=("?7l",))),                                  # a long line is not wrapped
    ("\x1b[?12l", Modes(switches=("?12l",))),                                # the cursor's blink: a page may have a
    ("\x1b[?12h", Modes(switches=("?12h",))),                                # setting of its own: both are said again
    ("\x1b[?1004h", Modes(switches=("?1004h",))),                            # the focus is told
    ("\x1b[?2004h", Modes(switches=("?2004h",))),                            # pasted text comes marked
    ("\x1b[?6h", Modes(switches=("?6h",))),                                  # lines counted inside the scrolled area
    ("\x1b[?45h", Modes(switches=("?45h",))),                                # back over the start of a line
    ("\x1b[4h", Modes(switches=("4h",))),                                    # what is typed moves the rest along
    ("\x1b[20h", Modes(switches=("20h",))),                                  # a line feed also goes to the first column
    ("\x1b[?1007h\x1b[?2027h\x1b[?2031h",                                    # three that the page does not know yet
     Modes(switches=("?1007h", "?2027h", "?2031h"))),
    ("\x1b[?1049h", Modes(alternate="?1049h")),                              # the second screen, by each of its names
    ("\x1b[?1047h", Modes(alternate="?1047h")),
    ("\x1b[?47h", Modes(alternate="?47h")),
    ("\x1b[?9h", Modes(mouse="?9h")),                                        # the mouse: a press
    ("\x1b[?1000h", Modes(mouse="?1000h")),                                  # and its release
    ("\x1b[?1002h", Modes(mouse="?1002h")),                                  # and a drag
    ("\x1b[?1003h", Modes(mouse="?1003h")),                                  # and every move
    ("\x1b[?1006h", Modes(mouse_form="?1006h")),                             # written in numbers
    ("\x1b[?1016h", Modes(mouse_form="?1016h")),                             # or in pixels
    ("\x1b[>7u", Modes(keys=(7,))),                                          # the kitty protocol's level
    ("\x1b[>4;2m", Modes(modify_other=">4;2m")),                             # xterm's
    ("\x1b[5 q", Modes(cursor="5 q")),                                       # a bar that blinks
    ("\x1b[05 q", Modes(cursor="5 q")),                                      # the same number
    ("\x1b]12;#ffffff\x07", Modes(cursor_colour="#ffffff")),                 # the cursor's colour
    ("\x1b]12;rgb:ff/80/00\x1b\\", Modes(cursor_colour="rgb:ff/80/00")),     # in the other spelling
    ("\x1b]0;a title\x07", Modes(title="a title")),                          # the window's title, by both numbers
    ("\x1b]2;⚑ 2; more\x1b\\", Modes(title="⚑ 2; more")),                    # any character, a semicolon too
])
def test_each_change_is_kept_and_a_new_terminal_ends_up_the_same(said, kept):
    # Catches: a mode that is not seen, or that the replay leaves out or spells so that it means something else.
    assert after(said) == kept                                               # what is in force
    assert replay(kept) != b"" and after(replay(kept).decode()) == kept      # sent again: the same


@pytest.mark.parametrize("said", [
    "\x1b[?1h\x1b[?1l", "\x1b=\x1b>", "\x1b=\x1b[?66l", "\x1b[?25l\x1b[?25h", "\x1b[?7l\x1b[?7h", "\x1b[4h\x1b[4l",
    "\x1b[?1004h\x1b[?1004l", "\x1b[?2004h\x1b[?2004l", "\x1b[?6h\x1b[?6l", "\x1b[?45h\x1b[?45l", "\x1b[20h\x1b[20l",
    "\x1b[?1049h\x1b[?1049l", "\x1b[?47h\x1b[?1047l",                        # one screen under several names
    "\x1b[?1000h\x1b[?1002h\x1b[?1003h\x1b[?1003l",                          # the mouse: any of them off ends it
    "\x1b[?1003h\x1b[?1000l", "\x1b[?1006h\x1b[?1006l", "\x1b[?1016h\x1b[?1006l",
    "\x1b[>7u\x1b[<u", "\x1b[>7u\x1b[<1u", "\x1b[>1u\x1b[>5u\x1b[<2u", "\x1b[>7u\x1b[<9u", "\x1b[=5u\x1b[<u",
    "\x1b[>4;2m\x1b[>4m", "\x1b[>4;2m\x1b[>4;0m", "\x1b[>4;2m\x1b[>4;m", "\x1b[>4;2m\x1b[>m", "\x1b[>4;1m\x1b[>4n",
    "\x1b[5 q\x1b[0 q", "\x1b[5 q\x1b[ q", "\x1b[5 q\x1b[7 q",               # the cursor's shape, back to its own
    "\x1b]12;#ffffff\x07\x1b]112\x07", "\x1b]12;#ffffff\x07\x1b]112;\x1b\\",  # and its colour
    "\x1b]0;a title\x07\x1b]0;\x07", "\x1b]2;a\x07\x1b]2\x07",               # an empty title is none
    "\x1b[?1l\x1b[?7h\x1b[?25h\x1b[?2004l\x1b[?1049l\x1b[?1003l\x1b[<u",     # and what was never changed
])
def test_what_is_put_back_leaves_nothing_to_send(said):
    # Catches: a page told again what the program has already taken back, like a mouse caught by a shell.
    assert after(said) == Modes() and replay(after(said)) == b""             # as a new terminal


def test_the_mouse_has_one_word_and_one_form_at_a_time():
    # Catches: three modes sent again where the terminal knows one; they would add up to another one.
    all_three = after("\x1b[?1000h\x1b[?1002h\x1b[?1003h\x1b[?1016h\x1b[?1006h")  # as Codex and OpenCode ask
    assert (all_three.mouse, all_three.mouse_form) == ("?1003h", "?1006h")   # the last of each
    assert after("\x1b[?1000h", all_three).mouse == "?1000h"                 # also when it tells less


def test_several_changes_in_one_sequence():
    # Catches: only the first, or only the last, of a list; a number read with its zeros.
    assert after("\x1b[?1;1002;1006;0025;2004;h") == Modes(switches=("?1h", "?2004h"), mouse="?1002h",
                                                           mouse_form="?1006h")  # five, and an empty one
    assert after("\x1b[?1;0025;2004l") == Modes(switches=("?25l",))          # off: only the cursor was on
    assert after("\x1b[4;20h").switches == ("4h", "20h")                     # without the mark: other modes
    assert after("\x1b[1;25;1049h") == Modes()                               # and these are none of those


@pytest.mark.parametrize("said, levels", [
    ("\x1b[>u", (0,)),                                                       # no number: plain, but one to take off
    ("\x1b[>1u\x1b[>5u", (1, 5)),                                            # one on top of the other
    ("\x1b[>1u\x1b[>5u\x1b[<u", (1,)),                                       # taken off: the one below is in force
    ("\x1b[>1u\x1b[>5u\x1b[<0u", (1, 5)),                                    # none is none, not all
    ("\x1b[>1u\x1b[>2u\x1b[>3u\x1b[>4u\x1b[<5u", ()),                         # and one more than there are is all
    ("\x1b[>1u\x1b[=4;2u", (5,)),                                            # changed: with these
    ("\x1b[>7u\x1b[=2;3u", (5,)),                                            # without these
    ("\x1b[>7u\x1b[=8u", (8,)), ("\x1b[>7u\x1b[=8;1u", (8,)),                # exactly these
    ("\x1b[=5;1u", (5,)), ("\x1b[=5;2u", (5,)), ("\x1b[=5;3u", (0,)),        # with none below it, as `agy` does
    ("\x1b[>7u\x1b[=1;9u", (7,)),                                            # no such change
    ("\x1b[>255u", (31,)),                                                   # the five there are
    ("".join(f"\x1b[>{n}u" for n in range(1, 12)), tuple(range(4, 12))),     # past eight the oldest goes
    ("\x1b[?u", ()), ("\x1b[u", ()), ("\x1b[s", ()), ("\x1b[>1;2;3u", ()),   # a question, the cursor's place, nothing
])
def test_the_keyboard_levels_are_a_pile(said, levels):
    # Catches: a program that leaves and takes its level off, and with it the one of the program that started it.
    assert after(said).keys == levels                                        # the last is in force


def test_each_screen_has_its_own_keyboard_levels():
    # Catches: levels sent to the screen that does not have them: a shell left with a keyboard it cannot read.
    second = after("\x1b[>7u\x1b[?1049h")                                    # Codex: first here, then there
    assert (second.keys, second.other_keys) == ((), (7,))                    # the second screen has none yet
    second = after("\x1b[>5u", second)                                       # it asks again, for this one
    assert replay(second) == b"\x1b[?1049h\x1b[>5u"                          # the screen first, then its own level
    first = after("\x1b[<u\x1b[?1049l", second)                              # and back
    assert (first.keys, first.other_keys) == ((7,), ())                      # where the first one still stands
    for again in ("\x1b[?1049h", "\x1b[?1047h"):                             # already there, by either name
        assert after(again, second) == second                                # nothing is exchanged


@pytest.mark.parametrize("said, title", [
    ("\x1b]2;mine\x07\x1b[22;0t\x1b]2;theirs\x07\x1b[23;0t", "mine"),        # put aside and taken back
    ("\x1b]2;mine\x07\x1b[22;2t\x1b]2;theirs\x07\x1b[23;2t", "mine"),
    ("\x1b]2;mine\x07\x1b[22;0;0t\x1b]2;theirs\x07\x1b[23;0;0t", "mine"),    # as terminfo spells it
    ("\x1b]2;mine\x07\x1b[22t\x1b]2;theirs\x07\x1b[23t", "mine"),            # both, by default
    ("\x1b]2;a\x07\x1b[22;0t\x1b]2;b\x07\x1b[22;0t\x1b]2;c\x07\x1b[23;0t", "b"),  # one inside the other: the last put
    ("\x1b]2;a\x07\x1b[22;0t\x1b]2;b\x07\x1b[22;0t\x1b]2;c\x07" + 3 * "\x1b[23;0t", "a"),  # aside, then the first
    ("\x1b[22;0t\x1b]2;theirs\x07\x1b[23;0t", ""),                           # there was none
    ("\x1b]2;theirs\x07\x1b[23;0t", "theirs"),                               # nothing was put aside
    ("\x1b]2;mine\x07\x1b[22;1t\x1b]2;theirs\x07\x1b[23;1t", "theirs"),      # an icon's name is not the title
    ("\x1b]2;mine\x07\x1b]1;an icon\x07", "mine"),
    ("\x1b]2;mine\x07\x1b[22;0t\x1b[14t\x1b[8;24;80t\x1b]2;theirs\x07", "theirs"),  # other words of the same letter
])
def test_a_title_can_be_put_aside_and_taken_back(said, title):
    # Catches: the title of a program that has left, still shown for the shell it came from.
    assert after(said).title == title


def test_no_title_is_in_a_repr():
    # Catches: what a conversation is about, in a log or an error text.
    modes = after("\x1b]2;a topic\x07\x1b[22;0t\x1b]2;another topic\x07")    # one in force, one put aside
    assert modes.titles == ("a topic",) and "topic" not in repr(modes)


def test_a_replay_says_the_title_and_not_the_ones_put_aside():
    # Catches: a page that flickers through old titles; a pile without a bound.
    many = after("".join(f"\x1b]2;{n}\x07\x1b[22;0t" for n in range(50)))    # a program that never takes one back
    assert many.titles == tuple(str(n) for n in range(40, 50))               # the last ten
    assert replay(many) == b"\x1b]2;49\x1b\\"                                # and one is said


@pytest.mark.parametrize("said", [
    "\x1b]12;?\x07", "\x1b]12;red\x07", "\x1b]12;#12345\x07", "\x1b]12;#gggggg\x07", "\x1b]12;\x07", "\x1b]12\x07",
    "\x1b]12;rgb:ff/f/ff\x07", "\x1b]12;rgb:fffff/fffff/fffff\x07", "\x1b]12;#fff;#000\x07", "\x1b]10;#ffffff\x07",
])
def test_what_the_page_does_not_take_for_the_cursors_colour_is_not_one(said):
    # Catches: a question, a name or a broken number that replaces the colour in force and is then sent again.
    assert after(said) == Modes()                                            # nothing
    assert after(said, Modes(cursor_colour="#fff")).cursor_colour == "#fff"  # and the last good one stays


CHANGED = ("\x1b[?1049h\x1b[?1;6;45;66;1004;2004;12;1007;2027;2031;1003;1006h\x1b[?7;25l\x1b[4;20h\x1b[>7u\x1b[>4;2m"
           "\x1b[3 q\x1b]12;#fff\x07\x1b]2;aside\x07\x1b[22;0t\x1b]2;title\x07")  # everything there is


def test_a_soft_reset_takes_back_what_the_page_does():
    # Catches: a page and a backend that disagree after `CSI ! p`: the page's widget keeps the screen and the mouse.
    assert after(CHANGED + "\x1b[!p") == Modes(
        alternate="?1049h", switches=("?12h", "?1007h", "?2027h", "?2031h", "20h"), mouse="?1003h", mouse_form="?1006h",
        cursor_colour="#fff", title="title", titles=("aside",))              # what it leaves
    assert after("\x1b[>7u\x1b[?1049h\x1b[!p").other_keys == ()              # the levels of both screens


def test_a_full_reset_takes_back_everything():
    # Catches: `reset`, typed after a program that crashed, that leaves the mouse on and the program's title.
    assert after(CHANGED) != Modes() and after(CHANGED + "\x1bc") == Modes()  # as a new terminal
    assert after("\x1b[?1h", after(CHANGED + "\x1bc")) == Modes(switches=("?1h",))  # which then goes on


@pytest.mark.parametrize("said", [
    "\x1b[?2026h",                                                           # a frame begun: it would freeze the page
    "\x1b[?3h", "\x1b[?1048h",                                               # done once: a size, the cursor's place
    "\x1b[?1005h", "\x1b[?1015h", "\x1b[?5h", "\x1b[?69h", "\x1b[?9999h", "\x1b[?h", "\x1b[2h", "\x1b[12h", "\x1b[h",
    "\x1b[>1h", "\x1b[?1$p", "\x1b[?1s", "\x1b[?1r", "\x1b[?4:1h",           # the same numbers in another sentence
    "\x1b[31m", "\x1b[5;9r", "\x1b[?5W", "\x1b[6n", "\x1b[>0q", "\x1b[>1;2m", "\x1b[>1n", "\x1b[8 q", "\x1b[55 q",
    "\x1b7", "\x1b8", "\x1b(0", "\x1bD", "\x1bP=\x1b\\", "\x1bPc\x1b\\", "\x1bP0;a\x1b\\", "?1h", "0;title",
    "\x1b]7501;state=working\x07", "\x1b]9;4;3\x07", "\x1b]133;A\x07", "\x1b]52;c;QQ==\x07", "\x1b]\x07", "\x1b];\x07",
])
def test_what_is_no_mode_leaves_nothing(said):
    # Catches: a page told of something it must not hear, or that means something else to it.
    assert after(said) == Modes() and after(said, after("\x1b[?1h")) == Modes(switches=("?1h",))


def test_a_frame_in_the_middle_is_not_sent_again():
    # Hostile: a page that comes back between the start and the end of a frame, as half of all moments are. What must
    # hold: nothing of the frame in the replay, and every other mode as before.
    drawing = after("\x1b[?2026h\x1b[?25l\x1b[?2026;1004h")                  # alone, and in a list
    assert replay(drawing) == b"\x1b[?25l\x1b[?1004h"


@pytest.mark.parametrize("name, kept", [
    ("agy-starts", Modes(switches=("?2004h",), keys=(5,), modify_other=">4;2m", titles=("",),
                         title="⚑ 2 need you · Antigravity CLI")),
    ("codex-starts", Modes(alternate="?1049h", switches=("?2004h", "?1004h", "?25l"), mouse="?1003h",
                           mouse_form="?1006h", keys=(7,), other_keys=(7,))),
    ("opencode-starts", Modes(alternate="?1049h", switches=("?2031h", "?25l", "?2027h", "?2004h", "?1004h"),
                              mouse="?1003h", mouse_form="?1006h", modify_other=">4;1m")),
    ("opencode-cursor", Modes(cursor="1 q", cursor_colour="#ffffff")),
    ("pi-starts", Modes(alternate="?1049h", switches=("?7l", "?1004h", "?2004h", "?25l", "?2031h"), mouse="?1003h",
                        mouse_form="?1006h", keys=(7,), modify_other=">4;2m", title="π - pi")),
    ("dcode-starts", Modes(alternate="?1049h", switches=("?25l", "?1004h", "?2004h", "?7l"), mouse="?1003h",
                           mouse_form="?1006h", keys=(25,), title="dcode", titles=("",))),
])
def test_what_five_real_programs_change(name, kept):
    # Catches: a mode that a real CLI uses and nobody thought of.
    assert after(CUTS[name]) == kept                                         # as recorded
    assert after(replay(kept).decode()) == replace(kept, other_keys=(), titles=())  # and a new page is told of it


def test_a_program_that_leaves_in_order_leaves_nothing():
    # Catches: one of Codex's fourteen words of farewell not understood: a shell with a mouse, or no cursor.
    working = after(CUTS["codex-starts"] + "\x1b]0;a title\x07")             # as it was
    assert after(CUTS["codex-leaves"], working) == Modes()                   # as if it had never been there


def anything(chance: random.Random) -> str:
    """One word of a made-up program: mostly a mode, sometimes text."""
    number = chance.choice(["1", "6", "7", "12", "25", "45", "47", "66", "1000", "1003", "1004", "1006", "1016", "1047",
                            "1049", "2004", "2026", "2031", "3", "9999", ""])  # with some that are none
    text = "".join(chance.choice("ab;✓\t\n\x1f\x7f\x85\x9b\x9c?[]25hl") for _ in range(8))  # a title, not all clean
    return chance.choice([f"\x1b[?{number};{number}h", f"\x1b[?{number}l", f"\x1b]2;{text}\x07", "\x1b[22;0t",
                          "\x1b[23;0t", "\x1b[!p", f"\x1b[>{number}u", f"\x1b[<{number}u", f"\x1b[={number};2u",
                          f"\x1b[{number} q", f"\x1b]12;#{number}\x07", "\x1b[>4;2m", "\x1b[4h", "\x1b=", "words",
                          "\x1bc"])


@pytest.mark.parametrize("seed", range(60))
def test_a_replay_leads_to_the_same_modes_and_holds_nothing_else(seed):
    # Hostile: made-up streams, titles full of controls. What must hold: a new terminal that hears the replay has the
    # same modes, what the page has no place for left out; the replay is made of our own sequences, no control inside.
    chance = random.Random(seed)                                             # the same at every run
    modes = after("".join(anything(chance) for _ in range(chance.randrange(1, 40))))  # whatever came of it
    again = replay(modes)                                                    # what a new page hears
    assert after(again.decode()) == replace(modes, other_keys=(), titles=())  # the same
    sequences, held = read(b"", again)                                       # what it is made of
    assert held == b"" and sum(one.size for one in sequences) == len(again)  # whole sequences, one after the other
    assert not any(code < 0x20 or 0x7f <= code < 0xa0 for one in sequences for code in map(ord, one.body.decode()))


def test_numbers_that_no_machine_can_hold():
    # Hostile: digits without an end. What must hold: no error, no change.
    huge = "9" * 6000                                                        # more than Python turns into a number
    for said in (f"\x1b[?{huge}h", f"\x1b[>{huge}u", f"\x1b[<{huge}u", f"\x1b[=1;{huge}u", f"\x1b[>4;{huge}m",
                 f"\x1b[{huge} q", f"\x1b[22;{huge}t", f"\x1b]{huge};x\x07"):
        assert after(said) == Modes()
    assert after(f"\x1b[?{'0' * 6000}25l") == Modes(switches=("?25l",))      # and zeros before one are just that
