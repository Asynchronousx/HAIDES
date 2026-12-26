"""Text typed and not sent, and whether any was sent (`model/held/typed`): known from the kind of the keys. What a
terminal sends is written out here as xterm sends it. Would catch: a session closed with a person's words still in its
line, or with their work under way in a program that says nothing.
"""
import pytest                                                                # the tables

from ade.model.held.typed import CUT_MAX, Typed, after, begun, signed        # under test

PASTE = b"\x1b[200~first line\rsecond\x1b[201~"                              # two lines pasted as one text


def typed(*parts: bytes, works: bool = False) -> Typed:
    """What is known after these keys, each as one message of the page."""
    known = Typed()                                                          # a new terminal
    for part in parts:                                                       # one after the other
        known = after(known, part, works)
    return known


@pytest.mark.parametrize("parts", [
    (b"a",), (b"hello there",), ("è日".encode(),), (b" ",), (b"hello", b"\x7f"), (b"a", b"\x1b"), (b"a", b"\x03"),
    (b"\n",), (b"one\x1b\r",), (b"one\x1b\rtwo",), (b"one\r", b"two"),       # a line not sent; one more after Enter
    (PASTE,), (b"\x1b[200~x",), (b"\x1b[200~\r",), (b"\x1b[200~\x1b[31mred\x1b[201~",),  # pasted: its Enter is a line
    (b"a", b"\x1b[<0;10;10M"), (b"a", b"\x1b[A"), (b"a", b"\t"),             # and what says nothing takes nothing back
], ids=repr)
def test_something_waits(parts):
    """Text, a new line, a pasted text: until Enter, whatever else is pressed."""
    # Catches: an Enter inside a pasted text, or a click, taken for «sent».
    assert typed(*parts).waiting


@pytest.mark.parametrize("parts", [
    (), (b"\r",), (b"hello\r",), (b"hello", b"\r"), (PASTE, b"\r"), (PASTE + b"\r",), (b"a\x1b\rb", b"\r"),  # sent
    (b"\x1b[A",), (b"\x1bOA",), (b"\x1b[1;5C",), (b"\x1b[3~",), (b"\x1b",), (b"\x1bf",), (b"\x7f",), (b"\x03",),
    (b"\t",),                                                                # it completes what is there, if anything
    (b"\x1b[<64;10;10M",), (b"\x1b[<0;10;10m",), (b"\x1b[M !!",), (b"\x1b[M", b"abc"), (b"\x1b[I",), (b"\x1b[O",),
    (b"\x1b]11;rgb:00/00/00\x1b\\",), (b"\x1b[?62;22c",), (b"\x1b[1;1R",), (b"\x1bP1+r5463\x1b\\",),  # not typed at all
], ids=repr)
def test_nothing_waits(parts):
    """Sent, or never typed: the arrows, a control key, the mouse, the window in front, a terminal's own answer."""
    # Catches: a view that is never closed because the mouse went over it.
    assert not typed(*parts).waiting


@pytest.mark.parametrize("parts, sent", [
    ((b"hello\r",), True), ((b"hello", b"\r"), True), ((PASTE, b"\r"), True), ((b"a", b"\x1b[D", b"\r"), True),
    ((b"one\r", b"two"), True), ((b"one\r", b"\r"), True), ((b"one\r", b"\x1b[A"), True),  # it stays true
    ((), False), ((b"hello",), False), ((PASTE,), False), ((b"a\x1b\r",), False),  # typed, and not sent
    ((b"\r",), False), ((b"\x1b[B", b"\r"), False), ((b"\x1b[<0;10;10M", b"\r"), False),  # a line of its menu taken
], ids=repr)
def test_whether_anything_was_sent(parts, sent):
    """A line of theirs with something in it, once and for good; Enter alone chooses in a menu and sends nothing."""
    # Catches: a session named at every close because its folder was once trusted; a first message forgotten by the next.
    assert typed(*parts).sent is sent


@pytest.mark.parametrize("keys", [b"\x1b[200~a\rb\x1b[201~\r", b"\x1b[<0;10;10M\x1b[<0;10;10m", b"\x1b[1;5C\x1b[I",
                                  b"\x1b[200~a\x1b[201~", b"\x1b[M ab\r", b"\x1bOA"], ids=repr)
def test_a_key_cut_in_two_is_one_key(keys):
    """Cut at each byte, the same is known at the end; Escape alone is a key of its own, so not cut there."""
    # Catches: a large paste sent in two messages, whose end is missed: its view would never close again.
    for at in range(1, len(keys)):                                           # each place
        if keys[at - 1:at] != b"\x1b":                                       # behind Escape nothing is cut
            parts = typed(keys[:at], keys[at:])
            assert (parts.waiting, parts.sent, parts.pasting) == (
                typed(keys).waiting, typed(keys).sent, typed(keys).pasting), at


def test_what_is_kept_is_bounded_and_no_text():
    """Of all that was typed nothing is kept but the start of a cut key, and that is short."""
    # Catches: a prompt that stays in the memory of the app, or an endless half key that grows without bound.
    assert typed(b"a secret\x1b[20") == Typed(waiting=True, cut=b"\x1b[20", letters=8)
    long = typed(b"\x1b[" + b"1" * (CUT_MAX + 1))                            # no key is so long
    assert long.cut == b"" and len(repr(typed(b"x" * 10_000))) < 180


@pytest.mark.parametrize("parts, goes_on", [
    ((b"hello\r",), False), ((b"hello there", b"\r"), False),                # a line of plain words is on its way
    ((b"fix @mod", b"\r"), True), ((b"/model\r",), True), ((b"use $sk\r",), True),  # a menu took it
    ((b"\r",), True), ((b"\x1b[A",), True), ((b"a", b"\x1b[B", b"\r"), True),
    ((b"/model\r", b"hello\r"), True),                                       # the first may stand open behind the second
], ids=repr)
def test_every_enter_may_have_taken_a_line_of_a_menu(parts, goes_on):
    """Until the program begins to work; work that was under way ends it for plain words alone."""
    # Catches: a file picked behind `@`, whose words stand there unsent and are sent with an order.
    known = typed(*parts)
    assert known.stirred and not begun(known, True).stirred and begun(known, False).stirred is goes_on
    assert not typed(b"hello").stirred and begun(typed(b"@a"), True).waiting  # what waits, stands


UP, DOWN, ESC = b"\x1b[A", b"\x1b[B", b"\x1b"                                # one step in the history, and back; Escape


@pytest.mark.parametrize("parts", [
    (b"\x1b[5~",), (b"\x1b[6;5~",), (ESC,), (ESC, ESC), (b"\x1b[C",), (b"\x1bOD",), (DOWN,), (b"\x1b[H",),
    (b"\x1b[4~",), (b"\x1b[Z",), (b"\x1b[3~",), (b"\x1b[<64;10;10M",), (b"\x1b[O",),          # they do nothing to an empty line
    (UP, DOWN), (UP, UP, DOWN, DOWN), (b"\x1bOA", b"\x1bOB"),                # an older prompt, and away again
    (b"\x14", ESC), (b"\t", ESC), (b"\r", ESC), (b"\x14", b"\r", ESC, ESC), (b"\x14", DOWN, ESC),  # opened, and closed
], ids=repr)
def test_a_key_that_types_nothing_stands_in_nobodys_way(parts):
    """In an empty line, and also while the program works."""
    # Catches: orders that stop without a word for good because a person turned a page.
    for works in (False, True):
        known = typed(*parts, works=works)
        assert (known.waiting, known.stirred, known.lasting, known.steers) == (False, False, False, 0), works


@pytest.mark.parametrize("parts", [
    (UP,), (UP, UP, DOWN), (UP, ESC), (UP, b"\r", ESC),                      # an older prompt stands there, or may
    (b"\x14",), (b"\x14", b"\r", ESC), (ESC, b"\t"),                       # more was opened than closed
    (b"see @mo", b"\r", ESC),                                               # the menu is gone, and the words are there
], ids=repr)
def test_what_may_be_in_the_line_holds_an_order_back(parts):
    """Until a turn begins: then it was sent, or is gone."""
    # Catches: an order typed behind the words of an older prompt, and both sent as one.
    known = typed(*parts)
    assert known.stirred and not begun(known, True).stirred


def test_an_escape_may_give_a_line_back_that_was_sent_over_the_work():
    """Some programs put what they had not taken yet into the line again when their turn is cut short."""
    # Catches: an order behind it; or a person's plain Escape at work that holds every order back.
    ran = begun(typed(b"hello\r"), True)                                     # its turn goes on
    assert not after(ran, ESC, True).stirred
    cut = after(begun(after(ran, b"and this\r", True), False), ESC, True)
    assert cut.stirred and begun(cut, False).stirred and not begun(cut, True).stirred
    assert not after(begun(cut, True), ESC, True).stirred                    # the next turn starts anew


@pytest.mark.parametrize("key", [b"\x1b[5~", b"\x1b[Z", ESC, UP, DOWN], ids=repr)
def test_words_stand_whatever_is_pressed_after_them(key):
    """Escape too: not every program empties its line with it."""
    # Catches: an order typed behind a half thought.
    assert typed(b"half a thought", key).waiting


@pytest.mark.parametrize("parts, steers", [
    ((b"hello\r",), 0), ((b"see src/app.py", b"\r"), 1), ((b"a/b\r", b"c/d\r"), 2), ((b"@mo\r", b"\r"), 1),
    ((b"@mo\r", b" please\r"), 1), ((b"a/b\r", b"hello\r"), 1),              # the second one opened nothing
    ((b"\r",), -1), ((b"\x1b[A", b"\r"), -1), ((b"a/b\r", b"\x1b[A"), -1), ((b"a", b"\x1b[D", b"\r"), -1),
    ((b"/", b"\x7f", b"hello\r"), 0),
], ids=repr)
def test_the_lines_that_the_record_has_to_show_are_counted(parts, steers):
    """While the program works; an Enter at rest is over with the turn that it begins."""
    # Catches: a count that a line of plain words, or an Enter in a menu, moves on.
    known = typed(*parts, works=True)
    assert known.steers == steers and begun(known, True).steers == 0 and typed(b"see a/b\r").steers == -1


def test_a_line_with_a_sign():
    """The same signs as in the keys."""
    # Catches: a prompt of the record that is counted for a line that was not.
    assert [signed(one) for one in ("and src/app.py", " /model", "?", "hello, you?", "")] == [True, True, True, False, False]

