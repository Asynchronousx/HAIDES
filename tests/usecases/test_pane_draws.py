"""`usecases.pane_pty`: when a pty that shows something is heard, which ends the loader over it. One that its source
keeps open is heard once its program's first screen stands (`usecases.first_screen`); a line's own at its first bytes,
as ever.
"""
import asyncio                                                               # the clock's time passes in a loop

from ade.model import pane as rule                                           # how long it is to be quiet
from ade.model.driving import PtyKind                                        # what it runs
from ade.usecases.pages import Pages                                         # the pages that show the pane
from ade.usecases.pane_pty import PanePty                                    # under test
from tests.fakes.clock import FakeClock                                      # no time passes by itself

ASKS = (b"\x1b]7501;", b"?\x07\x1b[c", b"\x1b[?1049h\x1b[?2004h\x1b[0m")      # questions to its terminal, its modes
GROUND = b"\x1b[48;2;8;8;8m" + b"".join(b"\x1b[%d;1H" % row + b" " * 80 for row in range(1, 25))  # an empty picture
TABS = b"\x1b[1;4H\x1b[1mthe bill\x1b[1;33H+"                                 # one row, and no input yet
WHOLE = b"\x1b[3;6Hmend the bill\x1b[20;3H>\x1b[22;6Hmade up"                # its conversation, its input


class Shown:
    """What stands for a pty whose program began at `began`: its listeners, called by the test."""

    def __init__(self, began: float):
        """Nobody listens yet."""
        self.began = began

    def on_output(self, listener) -> None:
        """Kept."""
        self.emit = listener

    def on_exit(self, listener) -> None:
        """Kept too."""
        self.end = listener


class Rig:
    """A pane, and how often it was told that what it runs is heard."""

    def __init__(self, more={"held": True}, ran: float = 0.0):
        """Taken `ran` seconds after its program's start."""
        self.clock, self.ran, self.times = FakeClock(), ran, 0
        self.pane = PanePty(Pages((80, 24)), self, self.clock, self._heard, lambda code: None)
        self.shown = self.take(more)

    def _heard(self) -> None:
        self.times += 1

    def event(self, *_, **__) -> None:
        """The log's: nothing is kept."""

    def take(self, more={"held": True}) -> Shown:
        """Another one takes its place."""
        shown = Shown(self.clock.monotonic() - self.ran)
        self.pane.take(shown, PtyKind.ATTACH, None, more)
        return shown

    def passes(self, seconds: float) -> int:
        """How often it was told once so much time has gone by."""
        asyncio.run(self.clock.advance(seconds))
        return self.times

    def after(self, *pieces: bytes) -> "list[int]":
        """How often it was told, after each of these pieces."""
        counts = []
        for piece in pieces:
            self.shown.emit(piece)
            counts.append(self.times)
        return counts


def test_one_that_is_kept_open_is_heard_once_its_screen_stands():
    # Catches: a loader that ends at a program's first question, at an empty picture, or at a row of tabs: what the
    # person typed is given to it then, and it has no input yet and throws it away (OpenCode 2.6.7).
    assert Rig().after(*ASKS, GROUND, TABS, b"\x1b]2;the bill\x07", WHOLE, b"\x1b[0m") == [0, 0, 0, 0, 0, 0, 1, 2]


def test_a_short_screen_stands_once_no_other_row_has_come():
    # Catches: a CLI of somebody's own that prints one prompt, and has its loader for as long as a start may take.
    rig = Rig()
    assert rig.after(*ASKS, b"\x1b[1;1H> ") == [0, 0, 0, 0]
    assert rig.passes(rule.QUIET_S - 0.1) == 0
    assert rig.after(b"\x1b[2;1Hanother row") == [0]                         # it goes on: the time begins anew
    assert rig.passes(rule.QUIET_S - 0.1) == 0 and rig.passes(0.1) == 1
    assert rig.after(b"\x1b[0m") == [2]                                      # and from here on it is heard as any


def test_a_short_screen_that_is_never_quiet_stands_too():
    # Catches: a program that is busy, with a sign that turns in its one line, under a loader for fifteen seconds.
    rig = Rig()
    rig.after(*ASKS, b"\x1b[1;1H| busy")
    for sign in (b"/", b"-", b"\\", b"|") * 4:
        assert rig.after(b"\x1b[1;1H" + sign) == [0] and rig.passes(0.1) == 0
    assert rig.passes(rule.QUIET_S - 1.6) == 1


def test_a_page_that_is_cleared_begins_anew():
    # Catches: one line that a program prints before it takes a screen of its own, taken for all there is as it loads.
    rig = Rig()
    rig.after(*ASKS, b"loading", b"\x1b[?1049h", GROUND)
    assert rig.passes(60.0) == 0
    assert rig.after(b"\x1b[1;1H> ") == [0] and rig.passes(rule.QUIET_S) == 1


def test_without_a_text_no_quiet_is_enough():
    # Catches: a loader that goes over a program that has asked its questions and loads: the bound alone ends that.
    rig = Rig()
    assert rig.after(*ASKS, GROUND) == [0, 0, 0, 0] and rig.passes(60.0) == 0


def test_one_that_has_run_for_long_is_heard_at_its_first_text():
    # Catches: a session that is open already and waits two seconds at every press, for a screen of one line.
    assert Rig(ran=rule.STARTS_S).after(*ASKS, b"> ") == [0, 0, 0, 1]


def test_nobody_waits_for_a_screen_of_one_that_is_gone():
    # Catches: a quiet moment of the program before that ends the loader over the next one, or over none.
    for gone in (lambda rig: rig.take(), lambda rig: rig.pane.drop(), lambda rig: rig.shown.end(0)):
        rig = Rig()
        rig.after(TABS)
        gone(rig)
        assert rig.passes(60.0) == 0


def test_a_lines_own_is_heard_at_its_first_bytes():
    assert Rig(more=None).after(*ASKS, b"> ", b"\x1b[0m") == [1, 2, 3, 4, 5]
