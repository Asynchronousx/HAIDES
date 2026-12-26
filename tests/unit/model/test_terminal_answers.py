"""What a program that asks its terminal something gets back (`model/terminal/answers`). Would catch: a program that
stays mute because nobody answered, words of a question typed into the program that asked, a terminal said to know what
it does not, answers in an order in which the last one no longer closes the others.
"""
import random                                                                # noise, from fixed seeds

import pytest                                                                # the tables

from ade.model.palette import BUILTIN, derive, from_file                     # the terminal's colours
from ade.model.terminal.answers import answer, answers                       # under test
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences
from tests.unit.model.test_terminal_cuts import CUTS                         # what real programs sent

PALETTE = derive(from_file(BUILTIN["haides"]))                               # text #d3dddd, ground #20282a
STATES = b"7501;?:states=idle,working,done,blocked,error:kinds=permission,question,auth"  # «Feature detection»
DEVICE = b"\x1b[?62;22c"                                                     # a VT220 with colours
SILENCE = b""                                                                # nothing is written


def back(data: bytes) -> bytes:
    """What the program that wrote `data` is sent."""
    return answers(read(b"", data)[0], PALETTE)


@pytest.mark.parametrize("asked, given", [                                   # every one of 64 recordings, and whose
    (b"\x1b]7501;?\x07", b"\x1b]" + STATES + b"\x07"),                       # `agy`: closed as it was asked
    (b"\x1b]7501;?\x1b\\", b"\x1b]" + STATES + b"\x1b\\"),                   # OpenCode
    (b"\x1b[c", b"\x1b[?62;22c"),                                            # the device: Codex, OpenCode
    (b"\x1b[6n", b"\x1b[1;1R"),                                              # the cursor: Codex, OpenCode
    (b"\x1b]10;?\x1b\\", b"\x1b]10;rgb:d3d3/dddd/dddd\x1b\\"),               # the text's colour: Codex
    (b"\x1b]10;?\x07", b"\x1b]10;rgb:d3d3/dddd/dddd\x07"),                   # OpenCode
    (b"\x1b]11;?\x1b\\", b"\x1b]11;rgb:2020/2828/2a2a\x1b\\"),               # the ground's: Codex
    (b"\x1b]11;?\x07", b"\x1b]11;rgb:2020/2828/2a2a\x07"),                   # `agy`, OpenCode
    (b"\x1b[?u", SILENCE),                                                   # the keyboard's level: all three
    (b"\x1b[8$p", SILENCE),                                                  # a mode, known or not: Codex
    (b"\x1b[?1007$p", SILENCE),                                              # the wheel as arrows: Codex
    (b"\x1b[?2026$p", SILENCE),                                              # whole frames: `agy`, OpenCode
    (b"\x1b[?2027$p", SILENCE),                                              # wide letters: `agy`, OpenCode
    (b"\x1b[?1004$p", SILENCE),                                              # the focus: OpenCode
    (b"\x1b[?1016$p", SILENCE),                                              # the mouse in pixels: OpenCode
    (b"\x1b[?2004$p", SILENCE),                                              # pasted text: OpenCode
    (b"\x1b[?2031$p", SILENCE),                                              # a change of colours: OpenCode
    (b"\x1b[>0q", SILENCE),                                                  # the terminal's name: OpenCode
    (b"\x1b[14t", SILENCE),                                                  # its size in pixels: OpenCode
    (b"\x1bP+q4d73\x1b\\", SILENCE),                                         # the clipboard: OpenCode
    (b"\x1b_Gi=31337,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\", SILENCE),             # pictures: OpenCode
    (b"\x1b]99;i=opentui-notifications:p=?;\x1b\\", SILENCE),                # notices: OpenCode
    (b"\x1b]1337;Capabilities\x1b\\", SILENCE),                              # another terminal's own: OpenCode
    (b"\x1b]66;w=1; \x1b\\", SILENCE),                                       # letters of two sizes, a probe each
    (b"\x1b]66;s=2; \x1b\\", SILENCE),                                       # OpenCode, with the cursor asked after it
])
def test_every_question_the_recordings_hold(asked, given):
    # Catches: a question three real CLIs ask that gets another answer than the one they were run with.
    assert back(b"text" + asked + b"text") == given                          # that, and nothing else
    (one,) = read(b"", asked)[0] or [None]                                   # what the reader makes of it, if anything
    assert one is None and given == SILENCE or answer(one, PALETTE) == (given or None)  # None says silence


@pytest.mark.parametrize("asked, given", [
    (b"\x1b[0c", b"\x1b[?62;22c"),                                           # the device, its default written out
    (b"\x1b]12;?\x07", b"\x1b]12;rgb:1010/b8b8/b8b8\x07"),                   # the cursor's colour
    (b"\x1b]4;0;?\x07", b"\x1b]4;0;rgb:2020/2828/2a2a\x07"),                 # the first of the sixteen
    (b"\x1b]4;15;?\x1b\\", b"\x1b]4;15;rgb:eeee/f4f4/f4f4\x1b\\"),           # and the last
])
def test_the_rest_of_the_table(asked, given):
    # Catches: a colour from the wrong place, or spelled in another way than a terminal does.
    assert back(asked) == given


@pytest.mark.parametrize("asked", [
    b"\x1b]4;16;?\x07", b"\x1b]4;255;?\x07",                                 # the palette holds sixteen
    b"\x1b]4;1;?;2;?\x07", b"\x1b]10;?;?\x07",                               # two in one: not in the table
    b"\x1b]4;01;?\x07", b"\x1b]4;-1;?\x07", b"\x1b]4;x;?\x07", b"\x1b]4;?\x07",  # no number of a colour
    b"\x1b]10;#ffffff\x07", b"\x1b]12;#ffffff\x1b\\", b"\x1b]112\x07",       # a colour set, not asked
    b"\x1b]13;?\x07", b"\x1b]17;?\x07", b"\x1b]52;c;?\x07",                  # other colours; the clipboard
    b"\x1b[>c", b"\x1b[>0c", b"\x1b[=c", b"\x1b[?c", b"\x1b[1c",             # other questions with the same letter
    b"\x1b[5n", b"\x1b[?6n", b"\x1b[0n", b"\x1b[?996n",                      # the state, another place, the theme
    b"\x1b[18t", b"\x1b[21t", b"\x1b[x", b"\x1b[?1$p", b"\x1bP$qm\x1b\\",    # its size, its title, its settings
    b"\x1b]7501;? \x07", b"\x1b]7501;?;\x07", b"\x1b]7501;\x07", b"\x1b]7577;?\x07",  # nearly ours
    b"\x1bP10;?\x1b\\", b"\x1bP7501;?\x1b\\", b"\x1bPc\x1b\\", b"\x1bc",       # the same words in another kind
    b"\x05", b"\x1bZ", b"\x1b[31m", b"\x1b[?25h", b"no question",            # and no sequence, or an old question
])
def test_everything_else_is_silence(asked):
    # Catches: an answer to a question of which nothing here knows the answer.
    assert back(asked) == SILENCE


def test_the_answers_to_one_read_are_one_piece_in_the_order_asked():
    # Catches: Codex's last question answered first, which would close the ones before it; a write for each answer.
    asked = (b"\x1b[?2004h\x1b[>4;0m\x1b[>7u\x1b[?1004h\x1b[?u\x1b[8$p\x1b[?1007$p\x1b[c\x1b[6n"
             b"\x1b]10;?\x1b\\\x1b]11;?\x1b\\")                              # Codex's first bytes, as recorded
    assert back(asked) == (b"\x1b[?62;22c\x1b[1;1R\x1b]10;rgb:d3d3/dddd/dddd\x1b\\"
                           b"\x1b]11;rgb:2020/2828/2a2a\x1b\\")              # four, one after the other
    assert back(b"\x1b[c" * 3) == b"\x1b[?62;22c" * 3                        # asked three times, answered three times


def test_claude_code_hears_the_status_first_and_at_once_wherever_a_read_ends():
    # Catches: a terminal that Claude Code does not believe, and then never tells a state to: the device's reply before
    # the status, the status held back until more has come, or sent before it was asked for.
    asks = CUTS["claude-code-asks"].encode()                                 # the status, then the device: 12 bytes
    status, whole = b"\x1b]" + STATES + b"\x07", asks.index(b"\x07") + 1      # and where the first question is over
    for at in range(len(asks) + 1):                                          # the first read ends after each byte
        found, held = read(b"", asks[:at])                                   # what it holds
        first, second = answers(found, PALETTE), answers(read(held, asks[at:])[0], PALETTE)  # one write for each
        assert first == b"" if at < whole else first.startswith(status)      # at once, and not before
        assert first + second == status + DEVICE                             # and in this order, whatever the cut
    written, held = [], b""                                                  # one byte at a time
    for at in range(len(asks)):
        found, held = read(held, asks[at:at + 1])                            # as slow as it can be
        written += [answers(found, PALETTE)] if found else []                # one write for each question
    assert written == [status, DEVICE]


@pytest.mark.parametrize("asked, given", [
    (b"\x1b]11;?\x07\x1b[c\x1b[>0q\x1b[?u\x1b]7501;?\x07\x1b[c",             # Claude Code's start: the device, twice
     [b"\x1b]" + STATES + b"\x07", b"\x1b]11;rgb:2020/2828/2a2a\x07", DEVICE, DEVICE]),
    (b"\x1b[c\x1b]7501;?\x1b\\", [b"\x1b]" + STATES + b"\x1b\\", DEVICE]),    # asked the other way round
    (b"\x1b[0c\x1b[6n\x1b]7501;?\x07", [b"\x1b]" + STATES + b"\x07", DEVICE, b"\x1b[1;1R"]),
    (b"\x1b[6n\x1b]7501;?\x07", [b"\x1b[1;1R", b"\x1b]" + STATES + b"\x07"]),  # no device: as asked
    (b"\x1b[6n\x1bc\x1b]7501;?\x07", [b"\x1b[1;1R", b"\x1b]" + STATES + b"\x07"]),  # a full reset is no question
    (b"\x1b[c\x1b[6n", [DEVICE, b"\x1b[1;1R"]),                              # no status: as asked
])
def test_the_status_goes_before_the_device_when_one_read_holds_both(asked, given):
    # Catches: the device's reply, which a program takes as the last word, in front of the status.
    assert back(asked) == b"".join(given)                                    # one piece


def test_no_answer_is_ever_a_question():
    # Hostile: a terminal line that echoes what it is sent. What must hold: our own answers, read back, get silence, so
    # that nothing goes round for ever.
    colours = b"".join(b"\x1b]%s;?\x07" % one for one in (b"10", b"11", b"12", b"4;7"))  # one of each
    everything = b"\x1b]7501;?\x07\x1b[c\x1b[6n" + colours                   # the whole table
    assert len(read(b"", back(everything))[0]) == 6                          # seven; the cursor's `R` is passed over
    assert back(back(everything)) == SILENCE                                 # not one of them asks


@pytest.mark.parametrize("seed", range(20))
def test_nothing_of_what_is_shown_is_ever_typed_back(seed):
    # Hostile: text made to be answered, with words in every place a question has. What must hold: whatever comes back
    # is put together from the table alone, so no word of the text reaches the program's input.
    chance = random.Random(seed)                                             # the same at every run
    parts = [b"\x1b[", b"\x1b]", b"\x1bP", b"4;", b"10;", b"11;", b"7501;", b"?", b"c", b"6n", b"\x07", b"\x1b\\", b";",
             b"7", b"rm -rf", b"\r", b"y", b"\n", b"$q", b"+q"]              # what matters, and what must not come back
    shown = b"".join(chance.choice(parts) for _ in range(3000)) + b"\x1b[c"  # at least one question at the end
    allowed = {given for one in range(16) for end in (b"\x07", b"\x1b\\") for given in (  # the whole table
        back(b"\x1b]4;%d;?" % one + end), back(b"\x1b]10;?" + end), back(b"\x1b]11;?" + end),
        back(b"\x1b]7501;?" + end), back(b"\x1b[c"), back(b"\x1b[6n"))}
    left = back(shown)                                                       # what would be typed
    assert left.endswith(b"\x1b[?62;22c")                                    # the last question was answered
    while left:                                                              # taken apart from the front
        left = next(left[len(one):] for one in allowed if left.startswith(one))  # each piece is one of the table's
