"""What a program said in one terminal, as the check of a coding CLI hears it (`model/cli_check/heard`), and how long it
is watched (`model/cli_check/rest`). Each report is made up; the app's own readers are what reads it.
"""
import base64                                                                # the free texts of the protocols
import hashlib                                                               # the checksum of a way back

import pytest                                                                # the tables

from ade.model.cli_check.heard import KEPT_MAX, Heard, Said, Terminal, after  # under test
from ade.model.cli_check.rest import BEGINS_S, READY_S, STANDS_S, TURN_S, over  # and how long it is watched
from ade.model.held.stands import SIGN_IN_S                                  # a sign-in that often passes by itself
from ade.model.terminal.last_words import visible                            # what can be read of what it drew
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences

TOKEN, NOW, PID = "dummy-token-replace-me", 1_800_000_000.0, 41              # of one terminal; an instant; its program
HERE = Terminal(TOKEN, NOW, lambda pid: pid == PID)                          # where it all is said


def b64(text: str) -> str:
    """A free text as the protocols carry it."""
    return base64.b64encode(text.encode()).decode()


def heard(*pieces: "str | bytes") -> Heard:
    """What is heard of these, one after another as reads of the terminal."""
    kept, cut = Heard(), b""
    for piece in pieces:
        data = piece if isinstance(piece, bytes) else piece.encode()
        found, left = read(cut, data)
        whole, cut = cut + data, left                                        # as `usecases/overheard` cuts them
        kept = after(kept, found, whole[:len(whole) - len(left)], HERE)
    return kept


def says(words: str) -> str:
    """A report of what it does."""
    return f"\x1b]7501;{words}\x1b\\"


def signed(token: str = TOKEN, **said: str) -> str:
    """A way back, right unless `said` has another word for one of its parts; an empty one leaves the part out."""
    parts = {"pid": str(PID), "time": str(int(NOW)), "argv": f"{b64('madeup')},{b64('--session')},{b64('ab12')}",
             "cwd": b64("/work"), **said}
    body = ":".join(f"{key}={value}" for key, value in parts.items() if value)
    return f"\x1b]7577;{body}:mac={hashlib.sha256(f'{body}:{token}'.encode()).hexdigest()}\x1b\\"


# ---- what it does ------------------------------------------------------------------------------------------------
def test_every_state_is_kept_in_its_order_where_a_row_keeps_the_last():
    """Said again is not said twice; what a part of it says is told apart; the title is the last one that was given."""
    # Catches: a check that knows only the last word, and so never sees that a turn began.
    found = heard(says("?"), says("state=idle"), says("state=working"), says(f"state=working:title={b64('Mend it')}"),
                  says("state=blocked:kind=permission"), says("id=x:state=working"), says("state=done"))
    assert found.asked and found.said == (
        Said("idle"), Said("working"), Said("blocked", "permission"), Said("working", id="x"), Said("done"))
    assert found.states == ("idle", "working", "blocked", "working", "done") and found.title == "Mend it"
    assert found.lost == () and not found.progress


def test_a_report_that_is_none_is_quoted():
    """A state of no such name: the app ignores it whole, and so the maker is told which it was."""
    # Catches: «it said nothing» to somebody whose program writes `state=busy` at every turn.
    found = heard(says("state=busy"), says("state=idle"), says("state=clear"), says("?:v=1:state=idle"))
    assert found.lost == ("state=busy",) and found.states == ("idle",)       # a word taken back is no slip, nor is
    assert not found.asked                                                   # the app's own answer a question


def test_a_progress_bar_is_told_apart_from_a_state():
    """It stands in for one as long as nothing else was said."""
    # Catches: a CLI that is told it says its state, when all it does is draw a bar.
    assert heard("\x1b]9;4;1;40\x07").progress and not heard("\x1b]9;4;1;40\x07").said
    assert not heard("\x1b]9;4;0\x07", "\x1b]9;hello\x07").progress          # the bar taken away; a notice


def test_a_program_that_never_stops_talking_is_kept_short():
    """Only the last words of one that says them without end."""
    # Catches: a check that eats the memory of the person's computer.
    turns = [says("state=working") + says("state=idle")] * KEPT_MAX
    assert len(heard(*turns).said) == KEPT_MAX


# ---- how it comes back -------------------------------------------------------------------------------------------
def test_a_right_way_back_counts_and_the_last_one_stands():
    """The same one again is one; one taken back is none."""
    # Catches: a maker told that a right line is wrong.
    one = heard(signed(), signed())
    assert [way.argv for way in one.ways] == [("madeup", "--session", "ab12")] and one.refused == ()
    assert heard(signed(), signed(argv="", cwd="", clear="1")).ways == ()


@pytest.mark.parametrize("line, why", [
    (signed("another-dummy-token-altogether"), "its checksum is wrong"),     # signed with something else
    (signed(time=str(int(NOW) - 300)), "its time is 300 seconds off"),       # an old one, read again from a file
    (signed(time=""), "it has no time"),
    (signed(pid=""), "it names no process"),
    (signed(pid="77"), "it came from process 77"),                           # a command it runs, with its token
    (signed(argv=b64("./madeup")), "it is signed, and it is not whole"),     # it depends on the folder
])
def test_a_way_back_that_does_not_count_says_why(line, why):
    """Each of the things the app looks at, by its own words."""
    # Catches: a line that the app passes over in silence, and a maker who sees only that nothing happens.
    found = heard(line)
    assert found.ways == () and len(found.refused) == 1 and found.refused[0].startswith(why)


# ---- what a person sees ------------------------------------------------------------------------------------------
def test_only_what_can_be_read_is_counted():
    """Letters and digits, without the sequences around them; a blank where it went elsewhere on the screen."""
    # Catches: a program that only switches modes, or draws a frame around nothing, taken for one that shows something.
    found = heard("\x1b[?1049h\x1b[?25l", "\x1b[2;3H┌────┐", "\x1b[3;3H\x1b[1mMend\x1b[0m the\x1b[4;1Hbill 7")
    assert found.letters == 12 and found.screen.split() == ["┌────┐", "Mend", "the", "bill", "7"]
    assert heard("\x1b[?1049h", "\x1b]0;a title\x07", "──").letters == 0     # nothing to read
    assert visible(b"a\x1b[31mb\x1b[0mc\x1b[5Cd") == "abc d"                 # a colour parts no word


def test_a_sequence_that_two_reads_share_is_read_once_and_drawn_never():
    """Cut at each byte, the state is heard and no piece of it is counted as a letter."""
    # Catches: half a report counted as text on the screen, or lost.
    line = f"ab{says('state=idle')}cd".encode()
    for at in range(1, len(line)):
        found = heard(line[:at], line[at:])
        assert (found.states, found.letters) == (("idle",), 4), at


def test_a_prompt_is_found_on_a_screen_that_breaks_it():
    """Its first line that says something, wherever the program breaks it."""
    # Catches: «your prompt is not there», said of a narrow window.
    found = heard("\x1b[4;1H> Mend the\x1b[5;1H  bill, please")
    assert found.shows("\n  Mend the bill,\nand the rest") and not found.shows("Mend the roof")
    assert not found.shows("  \n")                                           # nothing to look for


# ---- how long it is watched --------------------------------------------------------------------------------------
IDLE, WORK, DONE, ASKS, SIGNS = (Heard(said=(Said(*word),), letters=9) for word in (
    ("idle",), ("working",), ("done",), ("blocked", "permission"), ("blocked", "auth")))
TURNED = Heard(said=(Said("idle"), Said("working"), Said("idle")), letters=9)  # and at rest after it


@pytest.mark.parametrize("found, state, prompted, says, enough", [
    (Heard(), "open", False, True, READY_S),                                 # nothing at all
    (Heard(letters=9), "open", False, True, READY_S),                        # a screen, and no word
    (Heard(letters=9), "open", False, False, STANDS_S),                      # one that is known to say none
    (Heard(said=(Said("idle"),)), "idle", False, True, READY_S),             # a word, and no screen
    (IDLE, "idle", False, True, STANDS_S),                                   # ready
    (IDLE, "idle", True, True, BEGINS_S),                                    # ready, and not at the prompt yet
    (TURNED, "idle", True, True, STANDS_S),                                  # the turn is over, told as a rest
    (DONE, "done", True, True, STANDS_S),
    (ASKS, "blocked", True, True, STANDS_S),                                 # nobody will answer it here
    (SIGNS, "idle", True, True, SIGN_IN_S),                                  # it often passes by itself
    (WORK, "working", True, True, TURN_S),
    (WORK, "working", False, True, STANDS_S),                                # it works at something of its own
    (Heard(letters=9, progress=True), "working", True, True, TURN_S),        # a turn told by a bar alone
])
def test_each_wait_has_an_end_and_none_ends_too_soon(found, state, prompted, says, enough):
    """A moment before it is watched still; from then on it is not."""
    # Catches: a turn cut in the middle, or a check that waits for ever for a word that never comes.
    assert not over(found, state, enough - 0.01, enough - 0.01, prompted, says)
    assert over(found, state, enough, enough, prompted, says)
