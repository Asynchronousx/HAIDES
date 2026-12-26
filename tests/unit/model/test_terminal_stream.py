"""The control sequences of a terminal's bytes (`model/terminal/stream`). Would catch: a sequence lost or read twice
because of where a piece was cut, a report cut short by a byte of ordinary text, a program that makes the reader's
memory or its work grow, and a sequence given that a terminal would not have carried out.

`by_hand` reads the same grammar one byte at a time and was written apart from the module: on hostile input the two must
agree, which is worth more than any list of cases.
"""
import random                                                                # hostile bytes, from fixed seeds

import pytest                                                                # the tables

from ade.model.terminal.stream import CSI, DCS, ESC, LONGEST, OSC, Sequence, read  # under test

DRAWS = set(b"@ABCDEFGHIJKLMNOPQRSTUVWXYZ`abdefgm")                          # the finals passed over, written out


def by_hand(data: bytes) -> "list[tuple[str, bytes]]":
    """The kinds and bodies in `data`, one byte at a time."""
    given, at = [], 0                                                        # what was found; where the reading is
    while at < len(data):                                                    # to the end
        start, at = at, at + 1                                               # one byte on, whatever happens
        if data[start] != 0x1B or at == len(data):                           # text, or an ESC with nothing after it
            continue                                                         # no sequence starts here
        opener, end = data[at:at + 1], at + 1                                # what the ESC is followed by
        if opener in (b"]", b"P"):                                           # a string: up to its end
            stops = b"\x07\x18\x1a\x1b" if opener == b"]" else b"\x18\x1a\x1b"  # what no string of this kind holds
            while end < len(data) and data[end] not in stops:                # its text
                end += 1
            tail = 1 if data[end:end + 1] == b"\x07" else 2 if data[end:end + 2] == b"\x1b\\" else 0  # its own end
            kind, body = (OSC if opener == b"]" else DCS), data[at + 1:end]  # a string's body leaves its opener out
        else:                                                                # a CSI, or an ESC and a letter
            if opener == b"[":                                               # its numbers
                end += data[end:end + 1] in (b"<", b"=", b">", b"?")         # one private mark at most
                while data[end:end + 1] and data[end] in b"0123456789:;":    # digits and their separators
                    end += 1
            else:                                                            # nothing stands between
                end = at                                                     # the marks start at once
            while data[end:end + 1] and 0x20 <= data[end] <= 0x2F:           # the marks before the final
                end += 1
            low = 0x40 if opener == b"[" else 0x30                           # the first byte that can be a final
            tail = 1 if data[end:end + 1] and low <= data[end] <= 0x7E else 0  # the final itself
            kind, body = (CSI, data[at + 1:end + 1]) if opener == b"[" else (ESC, data[at:end + 1])
            if kind == ESC and body in (b"P", b"X", b"[", b"\\", b"]", b"^", b"_"):  # openers, and the lone end of one
                tail = 0                                                     # no sequence of this kind
        if tail and end + tail - start <= LONGEST:                           # whole, and within the bound
            if not (kind == CSI and body[0] not in b"<=>? !\"#$%&'()*+,-./" and body[-1] in DRAWS
                    and not any(0x20 <= byte <= 0x2F for byte in body)):     # not one that only draws
                given.append((kind, body))                                   # given
            at = end + tail                                                  # the reading goes on after it
    return given


def pieces(data: bytes, cuts: "list[int]") -> "tuple[list[Sequence], bytes, int]":
    """What `data` gives when it arrives cut at `cuts`: the sequences, what is still held, the most ever held."""
    given, held, most = [], b"", 0                                           # nothing yet
    for start, end in zip([0, *cuts], [*cuts, len(data)]):                   # each piece
        found, held = read(held, data[start:end])                            # read as it arrives
        given += found                                                       # in order
        most = max(most, len(held))                                          # the memory between two pieces
    return given, held, most


@pytest.mark.parametrize("data, kind, body", [
    (b"\x1b[?1049h", CSI, b"?1049h"),                                        # a private mode
    (b"\x1b[>7u", CSI, b">7u"),                                              # a keyboard level
    (b"\x1b[<1u", CSI, b"<1u"),                                              # and one taken back
    (b"\x1b[=5;1u", CSI, b"=5;1u"),                                          # and one set
    (b"\x1b[?2026$p", CSI, b"?2026$p"),                                      # a question, with a mark before its final
    (b"\x1b[1 q", CSI, b"1 q"),                                              # the cursor's shape: a space before the q
    (b"\x1b[!p", CSI, b"!p"),                                                # the soft reset
    (b"\x1b[c", CSI, b"c"),                                                  # no number at all
    (b"\x1b]0;a title\x07", OSC, b"0;a title"),                              # an OSC ended by BEL
    (b"\x1b]0;a title\x1b\\", OSC, b"0;a title"),                            # and by ESC \
    (b"\x1b]0;\xe2\x9c\x93 done\x07", OSC, b"0;\xe2\x9c\x93 done"),          # 0x9C inside «✓» is no end
    (b"\x1b]\x07", OSC, b""),                                                # an empty one is one all the same
    (b"\x1bP+q4d73\x1b\\", DCS, b"+q4d73"),                                  # a DCS
    (b"\x1bPa\x07b\x1b\\", DCS, b"a\x07b"),                                  # BEL does not end a DCS
    (b"\x1bc", ESC, b"c"),                                                   # the full reset
    (b"\x1b=", ESC, b"="),                                                   # the keypad
    (b"\x1b(B", ESC, b"(B"),                                                 # a mark, then its final
])
def test_each_kind_is_given_whole(data, kind, body):
    # Catches: an opener or an end left in the body, an answer closed otherwise than its question, a size that a
    # report's limit would be measured wrongly by.
    end = b"" if kind in (CSI, ESC) else b"\x07" if data.endswith(b"\x07") else b"\x1b\\"  # a string's own
    found, held = read(b"", b"text " + data + b" text")                      # with text on both sides
    assert (found, held) == ([Sequence(kind, body, end)], b"") and found[0].size == len(data)


def test_a_csi_that_only_draws_is_passed_over_and_no_other():
    # Catches: a final added to the ones passed over that some reader needs, or one that a private mark makes different.
    for final in range(0x40, 0x7F):                                          # every final there is
        one = bytes((final,))
        given = [found.body for found in read(b"", b"\x1b[1;2" + one + b"\x1b[?1" + one + b"\x1b[1 " + one)[0]]
        plain = [] if final in DRAWS else [b"1;2" + one]                     # the plain form, unless it only draws
        assert given == plain + [b"?1" + one, b"1 " + one], one              # a mark before or after: always given


@pytest.mark.parametrize("data", [
    b"\x1b]0;broken off\x1b[?25h",                                           # an ESC of something else
    b"\x1b]0;broken off\x18\x1b[?25h",                                       # CAN
    b"\x1b]0;broken off\x1a\x1b[?25h",                                       # SUB
    b"\x1bPbroken off\x1b[?25h",                                             # a DCS the same
    b"\x1b[12\x1b[?25h",                                                     # numbers with no final
    b"\x1b[1?25l\x1b[?25h",                                                  # a private mark in the wrong place
    b"\x1b[1 2l\x1b[?25h",                                                   # a number after a mark
    b"\x1b[12\n5l\x1b[?25h",                                                 # a control character inside
    b"\x1b\x1b[?25h",                                                        # an ESC and nothing
    b"\x1b\\\x1b[?25h",                                                      # an end that ends nothing
    b"\x1b_Gi=1;x\x1b\\\x1bXabc\x1b\\\x1b^abc\x1b\\\x1b[?25h",               # APC, SOS and PM: strings no reader wants
])
def test_what_is_broken_is_dropped_and_the_next_one_is_read(data):
    # Catches: a broken sequence given, or one that takes the next with it.
    assert read(b"", data) == ([Sequence(CSI, b"?25h")], b"")                # only what is whole


@pytest.mark.parametrize("text", [
    b"\xe2\x9c\x93 done \xc3\x9c \xc5\x93\x9c",                              # 0x9C in UTF-8 letters, and alone
    b"\x9b?25h \x9d0;x\x9c \x90q\x9c",                                       # the eight-bit openers: text here
    b"\xc2\x9b?25h",                                                         # and the same written as UTF-8
    b"]0;no escape before it\x07 [?25h",                                     # the letters without their ESC
    b"",                                                                     # nothing at all
])
def test_text_is_no_sequence(text):
    # Catches: a byte of ordinary text taken for a control.
    assert read(b"", text) == ([], b"")


ALL = (b"a\x1b[?1049hb\x1b]0;\xe2\x9c\x93 one\x07c\x1b]7501;state=idle\x1b\\d\x1bP+q4d\x1b\\\x1b=\x1b(0\x1b[1 q"
       b"\x1b[31m\x1b_G\x1b\\\x1b]0;broken\x1b[>7ue\x1b[!p")                 # one of everything, with what is dropped
ALL_BODIES = [b"?1049h", b"0;\xe2\x9c\x93 one", b"7501;state=idle", b"+q4d", b"=", b"(0", b"1 q", b">7u", b"!p"]


def test_a_cut_at_every_place_changes_nothing():
    # Hostile: every way to cut the stream in two and in three. What must hold: the same sequences, nothing left held.
    whole, _ = read(b"", ALL)                                                # in one piece
    assert [found.body for found in whole] == ALL_BODIES                     # what it holds
    for first in range(len(ALL) + 1):                                        # the first cut
        for second in range(first, len(ALL) + 1):                            # and the second
            assert pieces(ALL, [first, second])[:2] == (whole, b""), (first, second)
    assert pieces(ALL, list(range(1, len(ALL))))[:2] == (whole, b"")         # one byte at a time


@pytest.mark.parametrize("cut, held", [
    (b"text\x1b", b"\x1b"),                                                  # an ESC alone
    (b"text\x1b[?10", b"\x1b[?10"),                                          # a CSI with no final yet
    (b"\x1b]0;tit", b"\x1b]0;tit"),                                          # an OSC with no end yet
    (b"\x1b]0;tit\x1b", b"\x1b]0;tit\x1b"),                                  # half of its end
    (b"\x1b[?25h\x1b", b"\x1b"),                                             # a whole one before it is not held again
    (b"\x1b(", b"\x1b("),                                                    # a mark with no final yet
    (b"\x1b[?25htext", b""),                                                 # nothing is open
    (b"\x1b_Gi=1", b""),                                                     # a string no reader wants
    (b"\x1b[12\n", b""),                                                     # one already broken
])
def test_only_an_open_sequence_is_held(cut, held):
    # Catches: a piece held whole, which would read its sequences twice; an open one forgotten.
    assert read(b"", cut)[1] == held                                         # what the next call is given


@pytest.mark.parametrize("size, given", [(LONGEST - 1, 1), (LONGEST, 1), (LONGEST + 1, 0), (LONGEST * 3, 0)])
@pytest.mark.parametrize("opener, end", [(b"\x1b]", b"\x1b\\"), (b"\x1b]", b"\x07"), (b"\x1bP", b"\x1b\\")])
def test_a_sequence_over_the_bound_is_dropped_the_same_in_pieces(opener, end, size, given):
    # Catches: a bound that counts only what is held, so that the same bytes are read or not by where they were cut.
    data = opener + b"x" * (size - len(opener) - len(end)) + end + b"\x1b[?25h"  # one of that size, another after it
    whole = read(b"", data)[0]                                               # in one piece
    assert [found.size for found in whole] == [size] * given + [6]           # given or dropped; the next is read
    for step in (1, 7, 1000, LONGEST - 1, LONGEST, LONGEST + 1):             # the same in pieces of any length
        found, held, most = pieces(data, list(range(step, len(data), step)))
        assert (found, held) == (whole, b"") and most <= LONGEST, step       # and never more than the bound held


def test_what_breaks_off_a_string_over_the_bound_is_read_wherever_it_is_cut():
    # Catches: the ESC that ends the dropped string forgotten with it, when a piece ends right after that ESC.
    data = b"\x1b]0;" + b"x" * LONGEST + b"\x1b[?25h"                        # never ended: a CSI breaks it off
    for cut in range(LONGEST, len(data) + 1):                                # every cut near the CSI and inside it
        assert pieces(data, [cut])[:2] == ([Sequence(CSI, b"?25h")], b""), cut  # always read


def test_a_long_run_of_numbers_is_bounded_too():
    # Hostile: a CSI of one digit repeated. What must hold: it is dropped, and the next one is read.
    data = b"\x1b[" + b"1" * (LONGEST * 2) + b"l\x1b[?25h"                   # over the bound, then an ordinary one
    for step in (1000, len(data)):                                           # in pieces, and whole
        found, _, most = pieces(data, list(range(step, len(data), step)))
        assert [one.body for one in found] == [b"?25h"] and most <= LONGEST  # one read, the bound kept


@pytest.mark.parametrize("opener", [b"\x1b]7501;state=", b"\x1bP", b"\x1b[", b"\x1b_", b""])
def test_ten_megabytes_with_no_end_are_never_kept(opener):
    # Hostile: ten megabytes that never end. What must hold: nothing given, no more than the bound held at any moment,
    # and the first sequence after them is read.
    held, piece = b"", b"1" * 65536                                          # a pipe's usual piece
    for one in [opener, *[piece] * 160]:                                     # ten megabytes of it
        found, held = read(held, one)                                        # as they arrive
        assert found == [] and len(held) <= LONGEST                          # never more
    assert read(held, b"\x1b[?25h") == ([Sequence(CSI, b"?25h")], b"")       # and the reader goes on


MATTER = [b"\x1b", b"\x1b[", b"\x1b]", b"\x1bP", b"\x1b\\", b"\x07", b"\x18", b"\x1a"] * 3  # what opens and what ends
MATTER += [b"[", b"]", b"P", b"\\", b"X", b"_", b"\x9c", b"\x9b", b"\xe2\x9c\x93", b"\n", b"\x00", b"\x7f"]  # what not
MATTER += [b"?", b">", b"=", b"<", b"!", b" ", b"$", b"(", b";", b":", b"0", b"1", b"25", b"7501;"]  # numbers and marks
MATTER += [b"h", b"l", b"m", b"p", b"q", b"u", b"c", b"x"]                   # finals


@pytest.mark.parametrize("seed", range(40))
def test_random_bytes_give_what_a_reading_by_hand_gives(seed):
    # Hostile: noise, half of it made of the bytes that matter. What must hold: no error, the sequences that `by_hand`
    # finds and no others, the same for any cut, and the bound on what is held.
    chance = random.Random(seed)                                             # the same noise at every run
    data = b"".join(chance.choice(MATTER) for _ in range(1500)) if seed % 2 else chance.randbytes(20000)
    whole, held = read(b"", data)                                            # in one piece
    assert [(found.kind, found.body) for found in whole] == by_hand(data)    # as read by hand
    assert len(whole) >= (40 if seed % 2 else 5)                             # and the noise did hold some
    cuts = sorted(chance.sample(range(len(data)), 200))                      # two hundred places
    found, rest, most = pieces(data, cuts)                                   # cut there
    assert (found, rest) == (whole, held) and most <= LONGEST                # the same, and bounded


def test_the_bytes_read_are_the_bytes_given():
    # Catches: a body cleaned or changed on the way: a report's checksum is taken over the bytes as they came.
    body = bytes(set(range(256)) - {0x07, 0x18, 0x1A, 0x1B}) * 3             # every byte an OSC can hold
    assert read(b"", b"\x1b]" + body + b"\x07")[0] == [Sequence(OSC, body, b"\x07")]
