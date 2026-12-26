"""Where a CLI lets one terminal alone show a session, as Claude Code does on Windows, the terminal that HAIDES opens for
a line of its own ends the pane's. The pane is given the session again once that one is closed (`AttachRule.beside`); no
end of another kind is undone. Nor does the pane open the session meanwhile, whoever asks for it: its terminal would end
that one between a line and its Enter, and the line would stand there unsent."""
from __future__ import annotations

import asyncio

import pytest

from ade.adapters.host import WINDOWS
from ade.model import pane
from ade.model.settings import REST_BEFORE_ATTACH_MS
from ade.usecases.attach_rule import LATE_S
from ade.usecases.commands.table import PAGE_CALLER
from ade.usecases.terminal_types import NOTE_ENDED
from ade.usecases.unseen import SETTLES_S, TAKES_S
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.rig import Rig, entry

A, B = "0000000a", "0000000b"                                                # two live sessions
READY = "\x1b[?2004hscreen\r\n❯\u00a0\r\n\x1b[38;5;244m────────\x1b[0m".encode()  # its first screen: it takes keys, on its line
RUNS = ("attach", True, None, None)                                          # the session, drawn
WAITS = (None, False, None, pane.ATTACHING)                                  # its terminal ended: said as at any opening
DEAD = ("attach", False, NOTE_ENDED, None)                                   # as where a person's own terminal took it


async def shown(tmp_path, host=None):
    """The session A in the pane, opened by a press, and words in it that were not sent."""
    rig = Rig(tmp_path, [entry(A), entry(B)], host=host)
    await rig.sessions.poll_once()
    page, _ = rig.join()
    await press(rig, A)
    rig.pty.emit(b"the session")
    rig.terminal.report(page, "input", True)                                 # the page takes the keys
    rig.terminal.send_input(page, b"dear ")
    assert said(rig) == RUNS and attached(rig) == [A]
    return rig


async def press(rig, key: str) -> None:
    """On its row."""
    await rig.table.call("select", {"session": key, "open": True}, PAGE_CALLER)
    await rig.settle()


async def looks(rig) -> "asyncio.Task[bool]":
    """HAIDES reads the input line in a terminal that nobody sees, open from now on; its CLI may end the pane's."""
    look = asyncio.create_task(rig.backend.unsent.waits(rig.row(A)))
    await rig.settle()
    assert attached(rig) == [A, A]
    return look


async def closes(rig, look) -> None:
    """That terminal draws, is read and is closed."""
    rig.ptys[1].emit(READY)
    await rig.settle()
    await rig.clock.advance(SETTLES_S)
    await rig.settle()
    await rig.clock.advance(TAKES_S)
    await rig.settle()
    await look
    await rig.clock.advance(0.0)                                             # at the clock's next turn
    await rig.settle()
    assert rig.ptys[1].closed


def said(rig) -> tuple:
    """What the pane says: what it runs, whether that lives, the note, the card's kind."""
    now = rig.hub.state()["terminal"]
    return now["kind"], now["alive"], now["note"], now["card"] and now["card"]["kind"]


def attached(rig) -> "list[str]":
    """The session that each terminal was opened on."""
    return [pty.opened.argv[2] for pty in rig.ptys if pty.opened and pty.opened.argv[1] == "attach"]


@on_a_loop
async def test_the_pane_is_given_its_session_again(tmp_path):
    """Seen on 25 December: an order's answer was told to the session that leads, and its pane stayed dead."""
    rig = await shown(tmp_path)
    look = await looks(rig)
    rig.ptys[0].emit(b"opened in another window")                            # its CLI's last words
    rig.ptys[0].end(0)                                                       # one alone may show it
    assert said(rig)[2:] == WAITS[2:]                                        # never «the attach ended»
    await rig.clock.advance(0.0)
    await rig.settle()
    assert said(rig) == WAITS and rig.hub.state()["terminal"]["session"] == A  # and those words are gone
    await rig.clock.advance(pane.LOADER_MAX_S)                               # however long that takes
    await rig.sessions.poll_once()
    await rig.settle()
    assert said(rig) == WAITS and attached(rig) == [A, A]
    await closes(rig, look)
    assert attached(rig) == [A, A, A] and said(rig) == ("attach", True, None, pane.ATTACHING)
    rig.pty.emit(b"the session")
    assert said(rig) == RUNS


@on_a_loop
async def test_a_pane_that_lives_on_beside_it_is_left_alone(tmp_path):
    """As with Claude Code on Linux: both show it."""
    rig = await shown(tmp_path)
    await closes(rig, await looks(rig))
    assert attached(rig) == [A, A] and said(rig) == RUNS and not rig.ptys[0].closed


@pytest.mark.parametrize("late, back", ((LATE_S - 0.1, True), (LATE_S + 0.1, False)), ids=("soon", "later"))
@on_a_loop
async def test_an_end_that_comes_a_moment_after_it_is_still_its_doing(tmp_path, late, back):
    """A slow computer; one that comes later is somebody else's: a terminal of the person's own took the session, and
    HAIDES never takes it back by itself."""
    rig = await shown(tmp_path)
    await closes(rig, await looks(rig))
    await rig.clock.advance(late)
    rig.ptys[0].end(0)
    await rig.clock.advance(0.0)
    await rig.settle()
    assert (attached(rig), said(rig)) == (([A, A, A], ("attach", True, None, pane.ATTACHING)) if back else ([A, A], DEAD))


@on_a_loop
async def test_a_pane_that_was_dead_before_stays_so(tmp_path):
    """The person had left it: only their own press opens it."""
    rig = await shown(tmp_path)
    rig.ptys[0].end(0)
    assert said(rig) == DEAD
    await closes(rig, await looks(rig))
    assert attached(rig) == [A, A] and said(rig) == DEAD


@on_a_loop
async def test_who_moved_on_meanwhile_is_not_brought_back(tmp_path):
    """The pane shows what was pressed since."""
    rig = await shown(tmp_path)
    look = await looks(rig)
    rig.ptys[0].end(0)
    await press(rig, B)
    await closes(rig, look)
    assert attached(rig) == [A, A, B] and rig.hub.view.selected == B and said(rig)[:2] == ("attach", True)


@on_a_loop
async def test_a_session_that_was_stopped_meanwhile_is_not_woken(tmp_path):
    """An attach would start it again."""
    rig = await shown(tmp_path)
    look = await looks(rig)
    rig.ptys[0].end(0)
    rig.cli.entries = [entry(A, pid=None, state="stopped"), entry(B)]
    await closes(rig, look)
    assert attached(rig) == [A, A] and said(rig) == (None, False, None, pane.ASLEEP)


# ---- the pane opens none meanwhile ------------------------------------------------------------------------------------
async def rests(rig, polls: int = 1) -> None:
    """The list is read, as the rule that types does before each key, and a selection has rested since."""
    for _ in range(polls):
        await rig.sessions.poll_once()
        await rig.settle()
    await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000)
    await rig.settle()


@pytest.mark.parametrize("alone", (True, False), ids=("as on Windows", "as on Linux"))
@pytest.mark.parametrize("before", (A, B), ids=("shown already", "from another session"))
@on_a_loop
async def test_a_press_on_its_row_waits_where_one_alone_may_show_it(tmp_path, before, alone):
    """Seen on Windows on 26 December: a press on the leader's row, while an answer was written into it, left that
    answer unsent. Where both may show it nobody waits."""
    rig = await shown(tmp_path)
    await press(rig, before)
    had = attached(rig)
    async with rig.terminal.beside(A, alone):
        await press(rig, A)
        await rests(rig)
        assert attached(rig) == (had if alone else [*had, A])
        assert said(rig) == (WAITS if alone else ("attach", True, None, pane.ATTACHING))
    await rig.clock.advance(0.0)
    await rig.settle()
    assert attached(rig) == [*had, A] and said(rig) == ("attach", True, None, pane.ATTACHING)


@on_a_loop
async def test_on_windows_it_is_known_that_one_alone_may_show_it(tmp_path):
    """By the real wiring: a press while HAIDES has its own terminal open there."""
    rig = await shown(tmp_path, host=WINDOWS)
    look = await looks(rig)
    rig.ptys[0].end(0)
    await press(rig, A)
    assert attached(rig) == [A, A] and said(rig) == WAITS
    await closes(rig, look)
    assert attached(rig) == [A, A, A] and said(rig) == ("attach", True, None, pane.ATTACHING)


@on_a_loop
async def test_one_that_a_press_woke_is_never_called_asleep_when_it_is_pushed_out(tmp_path):
    """The pane was given its row as it was listed before the press woke it. The next read of the list brought the
    pane back while an answer was being typed, and that answer stood there unsent."""
    rig = Rig(tmp_path, [entry(A, pid=None, state="stopped"), entry(B)])
    await rig.sessions.poll_once()
    rig.join()
    await press(rig, A)
    rig.pty.emit(b"the session")
    rig.cli.entries = [entry(A), entry(B)]                                   # it runs since
    await rests(rig)
    async with rig.terminal.beside(A, True):
        rig.ptys[0].end(0)
        await rig.clock.advance(0.0)
        await rig.settle()
        assert said(rig) == WAITS
        await rests(rig, polls=2)
        assert said(rig) == WAITS and attached(rig) == [A]
    await rig.clock.advance(0.0)
    await rig.settle()
    assert attached(rig) == [A, A] and said(rig) == ("attach", True, None, pane.ATTACHING)


@on_a_loop
async def test_a_selected_one_that_an_order_wakes_is_opened_after_the_order(tmp_path):
    """It slept, and the pane said so: HAIDES's own terminal wakes it, and the next read of the list shows that."""
    rig = Rig(tmp_path, [entry(A, pid=None, state="stopped"), entry(B)])
    await rig.sessions.poll_once()
    rig.join()
    await rig.table.call("select", {"session": A}, PAGE_CALLER)
    await rests(rig)
    assert said(rig) == (None, False, None, pane.ASLEEP)
    async with rig.terminal.beside(A, True):
        rig.cli.entries = [entry(A), entry(B)]
        await rests(rig, polls=2)
        assert attached(rig) == [] and said(rig) == WAITS
    await rig.clock.advance(0.0)
    await rig.settle()
    assert attached(rig) == [A]


@on_a_loop
async def test_who_goes_on_while_it_waits_is_not_brought_back(tmp_path):
    """The pane shows what was pressed last."""
    rig = await shown(tmp_path)
    async with rig.terminal.beside(A, True):
        await press(rig, A)
        await press(rig, B)
    await rig.clock.advance(0.0)
    await rig.settle()
    assert attached(rig) == [A, B] and rig.hub.view.selected == B


@on_a_loop
async def test_it_waits_for_the_last_of_two(tmp_path):
    """An order and an answer, one after the other."""
    rig = await shown(tmp_path)
    async with rig.terminal.beside(A, True):
        async with rig.terminal.beside(A, True):
            await press(rig, A)
        await rig.clock.advance(0.0)
        await rig.settle()
        assert attached(rig) == [A] and said(rig) == WAITS
    await rig.clock.advance(0.0)
    await rig.settle()
    assert attached(rig) == [A, A]
