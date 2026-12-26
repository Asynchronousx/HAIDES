"""A page over a program that is busy (`tests/programs/paints_ground.py`), or that is deaf while it starts
(`starts_deaf.py`), in a real terminal: the page was cleared, so a whole screen has to reach it, however late the
program looks at its size. The order of each step, with a clock of the
tests, is in `tests/usecases/test_redraw.py`.
"""
import asyncio                                                               # the terminals are read through the loop
import re                                                                    # which rows were painted
import sys                                                                   # the interpreter it runs with
from pathlib import Path                                                     # where the program is

import pytest                                                                # the moments

from ade.adapters.clock import Clock                                         # the real one
from ade.adapters.pty_bridge import Pty                                      # the real one
from ade.model.command_line import CommandLine                               # what is run
from ade.model.palette import BUILTIN, from_file                             # the colours it would be answered with
from ade.usecases.held_view import HeldView                                  # under test
from ade.usecases.redraw import BOUND_S                                      # what a page must not wait for
from tests.fakes.log import FakeLog                                          # what is said
from tests.usecases.held_rig import Page, until                              # a page on a view

PROGRAM = Path(__file__).parents[1] / "programs" / "paints_ground.py"
SIZE = (60, 12)                                                              # a small screen


def painted(got: bytes, cols: int, rows: int) -> bool:
    """The last of the drawings a page was given is whole, and for this size."""
    last = got.rfind(b"ground %dx%d" % (cols, rows))
    return last >= 0 and len(set(re.findall(rb"\x1b\[(\d+);1H", got[last:]))) == rows - 1


def busy(test, step_s: float) -> None:
    """Run `test(view)` over the program, which hears nothing for `step_s` seconds at a time."""
    async def run():
        view = HeldView("0a", Pty(), Clock(), FakeLog(), lambda: from_file(BUILTIN["haides"]), lambda: None)
        first = Page(view)
        view.on_output(first.draw)
        await view.start(CommandLine((sys.executable, str(PROGRAM)), "/"), {"GROUND_STEP_S": str(step_s)}, *SIZE)
        try:
            await until(lambda: painted(first.got, *SIZE))
            await view.close()
            await test(view)
        finally:
            await view.hang_up()
    asyncio.run(run())


@pytest.mark.parametrize("step_s", [0.2, 0.5, 1.0])
def test_a_page_over_a_busy_program_gets_a_whole_screen(step_s):
    """Shown three times, at any moment of its step."""
    # Catches: two sizes told within one step, which are none to the program: an empty pane, with a sign that turns.
    async def test(view):
        for wait in (0.0, step_s * 0.4, step_s * 0.8):
            await asyncio.sleep(wait)
            page = Page(view).come(*SIZE)
            await until(lambda: painted(page.got, *SIZE), 5.0)
            await view.close()
    busy(test, step_s)


def test_a_size_that_comes_back_over_a_busy_program():
    """The window grows a bar and loses it again while the program hears nothing: what the page has cut off is drawn."""
    # Catches: rows that stay empty at the foot of the screen after a bar has come and gone.
    async def test(view):
        page = Page(view).come(*SIZE)
        await until(lambda: painted(page.got, *SIZE), 5.0)
        await asyncio.sleep(1.2)                                             # at rest
        page.got = b""
        view.resize(SIZE[0], SIZE[1] - 4)
        await asyncio.sleep(0.05)
        view.resize(*SIZE)
        await until(lambda: painted(page.got, *SIZE), 5.0)
    busy(test, 0.5)


@pytest.mark.parametrize("moment", [0.0, 0.1, 0.35])
def test_a_page_over_a_program_that_is_deaf_while_it_starts(moment):
    """Shown before the program has read its size, or drawn: its first drawing is at the page's size, and the next page
    has a whole screen at once, long before the bound."""
    # Catches: an odd size told to a program that then keeps it: a column narrow from its start on, and nothing at all
    # for the next page until the bound of two seconds.
    async def run():
        view = HeldView("0a", Pty(), Clock(), FakeLog(), lambda: from_file(BUILTIN["haides"]), lambda: None)
        await view.start(CommandLine((sys.executable, str(PROGRAM.with_name("starts_deaf.py"))), "/"), {}, *SIZE)
        try:
            await asyncio.sleep(moment)
            first = Page(view).come(*SIZE)
            await until(lambda: b"ground" in first.got, 5.0)
            assert b"\x1b[1;1Hground %dx%d" % SIZE in first.got and b"ground %dx" % (SIZE[0] - 1) not in first.got
            await view.close()
            again = Page(view).come(*SIZE)
            await until(lambda: painted(again.got, *SIZE), BOUND_S / 2)
        finally:
            await view.hang_up()
    asyncio.run(run())
