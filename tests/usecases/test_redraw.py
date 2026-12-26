"""The sizes a program is told (`usecases/redraw`), over a made-up program that hears a size only when it looks, with a
clock of the tests. Would catch: a page that stays empty over a busy program; a program left a column too narrow; a size
told to a program that has ended; one held back that no program could mistake.
"""
import asyncio                                                               # the clock's callbacks

import pytest                                                                # the orders in which things happen

from ade.usecases.commands.table import PAGE_CALLER                          # a click
from ade.usecases.redraw import BOUND_S, Redraw                              # under test
from tests.fakes.clock import FakeClock                                      # a clock that waits
from tests.usecases.rig import Rig, entry                                   # the pane, over a line

A, B, C = (120, 40), (120, 36), (90, 30)                                     # the page's size, and two others
OFF = (119, 40)                                                              # one column off the first


class Busy:
    """A program at `A`, and the page's screen over it: how much of it was drawn since it was cleared."""

    def __init__(self):
        """It has drawn at `A`, and hears nothing until `looks`."""
        self.clock, self.sizes, self.drawn = FakeClock(), [], A
        self.rule = Redraw(self, self.clock)
        self.rule.opened(*A)
        self.rule.read(b"drawn")

    def resize(self, cols, rows):
        """Its terminal has another size."""
        self.sizes.append((cols, rows))

    def looks(self) -> bool:
        """It comes to look at its size, and draws a whole screen if that is another one than it had."""
        now = self.sizes[-1] if self.sizes else A
        if now == self.drawn:
            return False
        self.drawn = now
        self.rule.read(b"\x1b[H\x1b[J" + b"%dx%d" % now)
        return True

    def later(self, seconds):
        """Time passes."""
        asyncio.run(self.clock.advance(seconds))

    @property
    def waits(self) -> bool:
        """Something is waited for."""
        return self.rule._screen is not None or any(not one.cancelled for one in self.clock._timers)


@pytest.fixture
def busy():
    """A new one for each test."""
    return Busy()


def test_a_cleared_page_waits_for_a_whole_screen(busy):
    """One column off, for as long as it hears nothing; a sign that turns is no answer. Then the page's size, and the
    screen at that one ends the wait."""
    busy.rule.repaint(*A)
    busy.later(BOUND_S * 0.9)
    busy.rule.read(b"\x1b[2;3H|")
    assert busy.sizes == [OFF]
    assert busy.looks() and busy.sizes == [OFF, A] and busy.waits
    assert busy.looks() and busy.sizes == [OFF, A] and not busy.waits


def test_a_program_that_prints_lines_has_its_size_back_at_the_bound(busy):
    """It never draws a screen: one column off until the bound, and then no more is waited for than once again."""
    busy.rule.repaint(*A)
    busy.later(BOUND_S * 0.99)
    assert busy.sizes == [OFF]
    busy.later(BOUND_S * 0.02)
    assert busy.sizes == [OFF, A]
    busy.later(BOUND_S)
    assert busy.sizes == [OFF, A] and not busy.waits


def test_a_program_that_has_not_begun_to_draw(busy):
    """A page that comes, goes and comes again while it loads: it is told the size it has and no other, also when it has
    wiped a screen of its own. All that it draws comes to that page. Once it has begun, a page asks as ever."""
    # Catches: a program that reads the odd size at its start, is deaf to the next one and stays a column narrow: the
    # page after that is told to it as no news, and stays empty until the bound (Codex, 2 of 48 shows).
    busy.rule = Redraw(busy, busy.clock)
    busy.rule.opened(*A)
    for wrote in (b"", b"\x1b[?2004h\x1b[6n", b"\x1b[?1049h\x1b[H\x1b[J"):
        busy.rule.read(wrote)
        busy.rule.repaint(*A)
        busy.rule.let_go()
        busy.rule.repaint(*A)
    busy.later(BOUND_S * 3)
    assert set(busy.sizes) == {A} and not busy.waits
    busy.rule.read(b"\x1b[3;1Hits first text")
    busy.rule.repaint(*A)
    assert busy.sizes[-1] == OFF


def test_a_page_of_another_size_while_it_loads(busy):
    """Its size goes at once, as ever, and no odd one before it."""
    busy.rule = Redraw(busy, busy.clock)
    busy.rule.opened(*A)
    busy.rule.repaint(*C)
    assert busy.sizes == [C]
    busy.rule.read(b"\x1b[2Jdrawn")
    assert busy.sizes == [C] and not busy.waits


def test_a_program_that_nobody_reads_any_more(busy):
    """Its reading failed before it had drawn: it is asked for a screen all the same, and has its size at the bound."""
    # Catches: an empty page for ever over a session whose reading has failed.
    busy.rule = Redraw(busy, busy.clock)
    busy.rule.opened(*A)
    busy.rule.unread()
    busy.rule.repaint(*A)
    busy.later(BOUND_S)
    assert busy.sizes == [OFF, A]


def test_a_program_that_loads_and_misses_a_size(busy):
    """It has drawn a line, reads the size it was told at first, draws only after it was told the page's, and pays no heed to that one:
    it is asked once more, at a size it cannot have, and ends at the page's."""
    # Catches: a program that stays a column narrow after its start, and draws nothing for the next page (Codex).
    busy.rule.repaint(*A)
    busy.later(BOUND_S)
    assert busy.sizes == [OFF, A]
    busy.drawn = OFF                                                         # what it had read long before
    busy.rule.read(b"\x1b[H\x1b[J")
    assert busy.sizes == [OFF, A, (121, 40)]
    assert busy.looks() and busy.looks() and busy.drawn == A == busy.sizes[-1] and not busy.waits


def test_a_program_that_misses_the_pages_size(busy):
    """It drew a column off, and not at the page's size: asked again, and no more than twice."""
    busy.rule.repaint(*A)
    assert busy.looks()
    busy.later(BOUND_S)                                                      # it has not heard the second one
    assert busy.sizes[:2] == [OFF, A] and len(busy.sizes) == 3
    for _ in range(4):
        busy.rule.read(b"\x1b[2J")                                           # and so on, for ever
        busy.later(BOUND_S)
    assert busy.sizes[-1] == A and len(busy.sizes) == 6 and not busy.waits


def test_another_size_goes_at_once(busy):
    """No program can take it for the one it has: a page that comes with it, and a window that is dragged."""
    busy.rule.repaint(*C)
    assert busy.sizes == [C]
    busy.rule.resize(*B)
    assert busy.sizes == [C, B]


@pytest.mark.parametrize("heard", [False, True])
def test_a_size_that_comes_back(busy, heard):
    """There and back: at once where the program has drawn the other one, else once it has."""
    busy.rule.resize(*B)
    assert not heard or busy.looks()
    busy.rule.resize(*A)
    assert busy.sizes == ([B, A] if heard else [B])
    busy.looks()
    assert busy.sizes == [B, A] and busy.looks() == (not heard) and busy.drawn == A


def test_a_size_that_comes_back_past_a_third(busy):
    """It may have read any of those it was told: none of them is told again before it has drawn."""
    busy.rule.resize(*B)
    busy.rule.resize(*C)
    busy.rule.resize(*B)
    assert busy.sizes == [B, C]
    busy.looks()
    assert busy.sizes == [B, C, B] and busy.looks() and busy.drawn == B


def test_another_size_while_a_screen_is_waited_for(busy):
    """The person drags the window as the page comes: theirs at once, and the old one is told no more."""
    busy.rule.repaint(*A)
    busy.rule.resize(*C)
    assert busy.sizes == [OFF, C]
    busy.looks()
    busy.later(BOUND_S * 3)
    assert busy.sizes == [OFF, C] and busy.rule.size == C == busy.drawn


def test_the_page_cleared_again_before_the_answer(busy):
    """Half a screen may have gone to the page of before: the next one gets a size that the program cannot have."""
    busy.rule.repaint(*A)
    busy.rule.repaint(*A)
    assert busy.sizes == [OFF, (121, 40)]
    busy.looks()
    assert busy.sizes == [OFF, (121, 40), A] and busy.looks()


def test_a_page_that_leaves_and_one_that_comes(busy):
    """The program gets its size back at once and nothing is waited for; the next page has a screen all the same."""
    busy.rule.repaint(*A)
    busy.rule.let_go()
    assert busy.sizes == [OFF, A] and not busy.waits
    busy.rule.repaint(*A)
    assert busy.looks() and busy.looks() and busy.drawn == A and not busy.waits


def test_nothing_reaches_a_program_that_ended(busy):
    """Not at the bound, not for a page that comes, goes or changes."""
    busy.rule.repaint(*A)
    busy.rule.end()
    assert not busy.waits
    busy.later(BOUND_S * 3)
    busy.rule.resize(*C), busy.rule.repaint(*A), busy.rule.let_go(), busy.rule.read(b"\x1b[2J")
    assert busy.sizes == [OFF] and not busy.waits


def test_at_rest_nothing_is_read(busy):
    """No question is open: a reader would cost with every byte a program writes."""
    assert not busy.waits
    busy.rule.resize(*A)                                                     # the size it has
    assert not busy.waits and busy.sizes == [A]                              # which is no news to it


@pytest.mark.parametrize("size, beside", [((1, 40), (2, 40)), ((1000, 40), (999, 40)), ((80, 1), (79, 1))])
def test_the_size_beside(size, beside):
    """One that a terminal can have, at both ends."""
    world = Busy()
    world.rule.opened(*size)
    world.rule.read(b"drawn")
    world.rule.repaint(*size)
    assert world.sizes == [beside]


def test_a_page_whose_grid_was_cut_for_an_instant(tmp_path):
    """Its size is the one the program has, and it says so beside it: the program of a line is told one column off, and
    the size again once it has drawn. A page that does not own the size asks for nothing."""
    # Catches: a foot of the screen that stays empty after a bar has come and gone; another page's narrow window that
    # makes the program draw.
    async def test():
        rig = Rig(tmp_path, [entry("0000000a")])
        await rig.sessions.poll_once()
        page, _ = rig.join()
        await rig.table.call("select", {"session": "0000000a", "open": True}, PAGE_CALLER)
        await rig.clock.advance(BOUND_S)
        rig.terminal.report(page, "input", True)                             # it owns the size
        other, _ = rig.join(size=None)
        cols, rows = rig.terminal.size
        rig.pty.sizes.clear()
        rig.terminal.report(page, "cut", True)                               # nothing is drawn yet: nothing was cut
        assert set(rig.pty.sizes) == {(cols, rows)}
        rig.pty.emit(b"drawn")
        rig.pty.sizes.clear()
        rig.terminal.report(other, "cut", True)
        assert rig.pty.sizes == []
        rig.terminal.report(page, "cut", True)
        assert rig.pty.sizes == [(cols - 1, rows)]
        rig.pty.emit(b"\x1b[2J")
        assert rig.pty.sizes == [(cols - 1, rows), (cols, rows)]
        rig.pty.end(0)                                                       # its program goes
        await rig.clock.advance(BOUND_S * 3)
        rig.terminal.report(page, "cut", True)
        assert len(rig.pty.sizes) == 2
    asyncio.run(test())
