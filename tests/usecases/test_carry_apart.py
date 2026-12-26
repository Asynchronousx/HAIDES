"""A session that goes on with another account (`usecases/carry`) and the windows of a session's own (`usecases/apart`):
while a row moves no pane ever attaches it, in the main window or in one of its own, since an attach starts a stopped
session again and its conversation would be alive twice.
"""
import asyncio                                                               # a press at any moment

import pytest                                                                # the refusals

from ade.model.command_line import CliResult                                 # a line that brings nothing
from ade.model.source import full_key                                        # its row's key
from ade.usecases.commands.table import PAGE_CALLER                          # the person at the window
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program
from tests.usecases.apart_rig import Window, card, entry_of                                  # a page of such a window
from tests.usecases.carry_rig import FIRST, HOME_ONE, WORK, Two, on_a_loop   # two accounts and a session

OLD = full_key(HOME_ONE, FIRST)                                              # the session that moves
THERE = full_key(WORK, "")                                                   # the account it goes to


class Watched(Two):
    """The app, where every terminal that opens on a session that moves is kept."""

    def __init__(self, root):
        """None yet."""
        self.wrong: list[tuple] = []                                         # what must stay empty
        super().__init__(root)

    def _new_pty(self) -> FakePty:
        """One that says what it opens."""
        one, opens = super()._new_pty(), self.opens                          # the rig's own
        real = one.open                                                      # as it is

        async def open(argv, *rest) -> None:
            """Told first."""
            opens(argv)
            await real(argv, *rest)
        one.open = open
        return one

    def opens(self, argv) -> None:
        """Kept when that is the one that moves."""
        if FIRST in argv and self.sessions.record_of(OLD).moves.leaving:
            self.wrong.append(tuple(argv))

    async def begin(self) -> "Watched":
        """The main window there, the session in front of it."""
        await super().begin()
        self.page, self.sink = self.join()
        assert (await self.press("select", open=True))["ok"]
        return self

    async def press(self, name: str, **args) -> dict:
        """A person's press on the first session."""
        return await self.table.call(name, {"session": OLD, **args}, PAGE_CALLER)


async def _out(rig: "Watched") -> Window:
    """The session in a window of its own, attached there."""
    assert (await rig.press("out"))["ok"] and rig.backend.apart.is_out(OLD)
    window = Window(rig, OLD)                                                # its page is there
    await rig.clock.advance(1)
    assert not rig.ptys[-1].closed and FIRST in rig.ptys[-1].opened.argv
    return window


def _open(rig: "Watched", id: str) -> int:
    """How many terminals are open on the session of that id."""
    return [pty.closed for pty in rig.ptys if pty.opened and id in pty.opened.argv].count(False)


@on_a_loop
async def test_one_in_a_window_of_its_own_goes_on_in_that_window(tmp_path):
    """The window stays where it is, with the card in it from the press until it has drawn; its terminal lets go before
    the stop. The main window says all the while that it is over there."""
    rig = await Watched(tmp_path).begin()
    window, own, seen = await _out(rig), rig.ptys[-1], []
    acts, held, put = rig.one.act, [], rig.hub.put

    async def act(verb, row):
        """Whether its own window still held it."""
        held.append((verb, own.closed))
        return await acts(verb, row)
    rig.one.act = act
    outs = []                                                                # whether the row in front is out, always

    def told(part, value):
        """Every push."""
        outs.append(rig.backend.apart.is_out(rig.hub.view.selected))
        if part == "apart":
            seen.append(value)
        return put(part, value)
    rig.hub.put = told
    new = await rig.carry()
    assert held == [("stop", True)]                                          # let go of before it was stopped
    assert outs and all(outs)                                                # the main pane never takes it meanwhile
    assert seen and {len(value) for value in seen} == {1}                    # never gone, never two
    assert {value[0]["id"] for value in seen} == {OLD}                      # the same window
    cards = [value[0]["terminal"]["card"] for value in seen]
    assert {card["title"] for card in cards if card} == {f"Going on with {rig.two.source.label}…"}
    assert card(rig) == "apart" and rig.hub.view.selected == new.key         # the main window's
    assert not rig.backend.apart.is_out(OLD) and rig.backend.apart.is_out(new.key)
    assert rig.alive() == 1 and not rig.wrong
    assert window.pane is rig.backend.apart.pane(new.key) and _open(rig, new.id) == 1
    await rig.clock.advance(4)
    assert entry_of(rig, new.key)["terminal"]["card"] is None                # its terminal
    for _ in range(3):                                                       # and the lists move it nowhere
        await rig.read()
    assert rig.backend.apart.is_out(new.key) and _open(rig, new.id) == 1
    await window.shut()


@on_a_loop
async def test_one_that_is_taken_back_has_its_window_still(tmp_path):
    """As it was: attached there again, and no card of the move."""
    rig = await Watched(tmp_path).begin()
    window = await _out(rig)

    async def no(line):
        """The other account starts nothing."""
        return CliResult(line, 1, "", "no")
    rig.two.run = no
    with pytest.raises(RuntimeError, match="as it was"):
        await rig.carry()
    await rig.clock.advance(4)
    assert rig.backend.apart.is_out(OLD) and entry_of(rig, OLD)["terminal"]["card"] is None
    assert rig.alive() == 1 and card(rig) == "apart" and rig.ptys[-1].opened.argv and not rig.ptys[-1].closed
    for _ in range(3):                                                       # followed by the lists again
        await rig.read()
    assert rig.backend.apart.is_out(OLD)
    assert (await rig.press("stop"))["ok"]
    for _ in range(3):
        await rig.read()
    assert not rig.backend.apart.is_out(OLD)                                 # nothing is there to show
    await window.shut()


@on_a_loop
async def test_one_whose_window_goes_in_the_middle_goes_on_in_the_main_one(tmp_path):
    """Shown in the main window again while it moves: the card is there, and then its terminal, once."""
    rig = await Watched(tmp_path).begin()
    window, rig.two.late = await _out(rig), 3
    task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], THERE, True))
    while not rig.drawn()[0].moving:
        await asyncio.sleep(0)
    await rig.backend.apart.back(OLD)
    assert rig.hub.state()["terminal"]["card"]["title"].startswith("Going on with ")
    new = await rig.until(task)
    await rig.clock.advance(4)
    assert not rig.backend.apart.is_out(new.key) and _open(rig, new.id) == 1
    assert card(rig) is None and rig.alive() == 1 and not rig.wrong
    await window.shut()


@on_a_loop
async def test_no_pane_attaches_a_row_that_moves_however_old_the_row_in_hand_is(tmp_path):
    """A press that read the list before the move began, answered in its middle."""
    rig = await Watched(tmp_path).begin()
    before = rig.drawn()[0]                                                  # it does not say that it moves
    rig.two.late = 5                                                         # the other one takes its time
    task = asyncio.ensure_future(rig.carrying.carry(before, THERE, True))
    while not rig.drawn()[0].moving:                                         # until it is on its way
        await asyncio.sleep(0)
    opened = len(rig.ptys)
    with pytest.raises(ValueError, match="is moving to another account"):
        await rig.backend.apart.out(before)
    assert "is moving to another account" in (await rig.press("out"))["error"]
    await rig.terminal.attach(before, explicit=True)                         # the main pane, by a click
    await rig.clock.advance(1)
    assert [FIRST in pty.opened.argv for pty in rig.ptys[opened:] if pty.opened] == []
    assert rig.hub.state()["terminal"]["card"]["title"].startswith("Going on with ") and not rig.backend.apart.is_out(OLD)
    await rig.until(task)
    assert rig.alive() == 1 and not rig.wrong


@pytest.mark.parametrize("name", ("out", "select"))
@on_a_loop
async def test_a_press_at_any_moment_of_the_move(tmp_path, name):
    """Out, or a click, after each number of steps of the loop: the old one is attached by nobody while it moves."""
    said = set()
    for steps in range(0, 90, 3):
        rig = await Watched(tmp_path / str(steps)).begin()
        rig.two.late = 2
        task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], THERE, True))
        for _ in range(steps):
            await asyncio.sleep(0)
        answer = await rig.until(asyncio.ensure_future(rig.press(name, **({"open": True} if name == "select" else {}))))
        said.add(answer["ok"])
        await rig.until(task)
        await rig.clock.advance(1)
        assert not rig.wrong and rig.alive() == 1 and len(rig.drawn()) == 1, steps
        assert not rig.backend.apart.is_out(OLD), steps
    assert said == ({True, False} if name == "out" else {True}), said        # some came before, some while it moved
