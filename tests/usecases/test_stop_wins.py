"""A stop wins over whatever opens the session just then (`usecases/stop_wins`): `claude attach` starts a session that
does not run, so a pane that began to attach a moment before a stop used to wake what the person had just stopped.

The CLI of these tests does as Claude Code does: a program that attaches gets to its session after a moment; one that
finds no process there has it started, and that start goes on when the program itself is gone.
"""
import asyncio                                                               # a press while something opens
from dataclasses import replace                                              # a process that comes, or goes

import pytest                                                                # many moments

from ade.model.claude.input_line import unsent                               # the line where one types, as the app asks for it
from ade.usecases.unseen import NotOpened                                    # an order whose terminal did not open
from tests.usecases.apart_rig import Window                                  # a page of a window of its own
from tests.usecases.carry_rig import FIRST, WORK, on_a_loop                  # an account that keeps its sessions
from tests.usecases.test_carry_apart import OLD, Watched                     # the app, its page, the session in front

GETS_THERE_S, WAKES_S = 0.3, 2.0                                             # a program at its session; a start


class Wakes(Watched):
    """The app over a CLI whose attach wakes a session that does not run."""

    asks_s = GETS_THERE_S                                                    # when nothing takes the wish back any more
    woken = 0                                                                # how often it did

    def opens(self, argv) -> None:
        """A program is at its session after a moment, unless it was closed before it had asked for it."""
        if FIRST in argv:
            pty = self.ptys[-1]
            self.clock.call_later(self.asks_s, lambda: pty.closed or self.clock.call_later(
                GETS_THERE_S - self.asks_s, self.there))

    def there(self) -> None:
        """It finds no process: one is started."""
        if self.pid() is None:
            self.clock.call_later(WAKES_S, self.comes)

    def comes(self) -> None:
        """That one is there."""
        if self.pid() is None:
            self.woken += 1
            self.one.rows = tuple(replace(row, pid=9000 + self.woken, state="working", status="idle") for row in self.one.rows)

    def pid(self) -> "int | None":
        """The process of the session."""
        return self.one.rows[0].pid

    async def passes(self, seconds: float) -> None:
        """Time, with a read of the lists every second."""
        for _ in range(int(seconds)):
            await self.clock.advance(1.0)
            await self.read()


def pane(rig: Wakes) -> "tuple[str | None, bool]":
    """The title of the card in the main window, and whether a terminal is open there."""
    shown = rig.hub.state()["terminal"]
    return (shown["card"] or {}).get("title"), shown["alive"]


@pytest.mark.parametrize("asks_s", (GETS_THERE_S, 0.0))
@pytest.mark.parametrize("name", ("stop", "hide"))
@on_a_loop
async def test_a_stop_right_after_a_pane_began_to_attach_holds(tmp_path, name, asks_s):
    """At every moment from the click on, in the steps of the loop and in time: it sleeps, and its place says so."""
    for steps, seconds in [(n, 0.0) for n in range(0, 40, 3)] + [(40, s) for s in (0.05, 0.1, 0.25, 0.35, 1.0, 5.0)]:
        rig = Wakes(tmp_path / f"{steps}-{seconds}")
        rig.asks_s = asks_s
        await rig.begin()
        await rig.clock.advance(30)                                          # it runs, attached since long
        click = asyncio.ensure_future(rig.press("select", open=True))
        for _ in range(steps):
            await asyncio.sleep(0)
        await rig.clock.advance(seconds)
        answer = await rig.until(asyncio.ensure_future(rig.press(name)))
        assert answer["ok"], (steps, seconds, answer)
        await rig.until(click)
        await rig.passes(15)
        assert rig.pid() is None, (steps, seconds)
        if name == "stop":
            assert pane(rig) == ("Asleep", False), (steps, seconds)


@on_a_loop
async def test_it_holds_in_a_window_of_its_own_and_when_the_pane_shows_another_since(tmp_path):
    """Whatever pane opened it."""
    for asks_s, woken in ((GETS_THERE_S, 0), (0.0, 1)):                      # let go of in time; its CLI has the wish
        rig = Wakes(tmp_path / f"own-{woken}")
        rig.asks_s = asks_s
        await rig.begin()
        await rig.clock.advance(30)
        assert (await rig.press("out"))["ok"]
        window = Window(rig, OLD)
        before = len(rig.ptys)
        while rig.ptys[-1].closed or len(rig.ptys) == before:
            await rig.clock.advance(0.1)                                     # its page is there: it attaches
        await rig.clock.advance(0.05)
        rig.ptys[-1].emit(b"a line")                                         # and shows something already
        assert (await rig.press("stop"))["ok"]
        await rig.passes(15)
        assert rig.pid() is None and rig.woken == woken
        await window.shut()
    rig = Wakes(tmp_path / "left")
    rig.asks_s = 0.0                                                         # its CLI has the wish already
    await rig.begin()
    await rig.clock.advance(0.1)
    await rig.terminal.attach(None)                                          # another place of the window since
    assert (await rig.press("stop"))["ok"]
    await rig.passes(15)
    assert rig.pid() is None


@on_a_loop
async def test_nothing_opens_it_while_its_cli_is_stopping_it(tmp_path):
    """A stop takes a second: a click, or a read of the list, in the middle of it opens nothing, and the place says why."""
    rig = await Wakes(tmp_path).begin()
    acts = rig.one.act

    async def act(verb, row):
        """It takes its time."""
        await rig.carrying._s.sleep(1.0)
        return await acts(verb, row)
    rig.one.act = act
    stop, again = (asyncio.ensure_future(rig.press("stop")) for _ in range(2))
    await rig.clock.advance(0.2)
    opened = len(rig.ptys)
    assert (await rig.press("select", open=True))["ok"]
    await rig.read()
    await rig.clock.advance(0.5)
    assert len(rig.ptys) == opened and pane(rig) == ("Stopping it\u2026", False)
    assert (await rig.until(stop))["ok"] and (await rig.until(again))["ok"]
    assert [verb for verb, _ in rig.one.acts].count("stop") == 1           # two presses, one stop
    await rig.passes(3)
    assert pane(rig) == ("Asleep", False) and rig.woken == 0


@on_a_loop
async def test_one_that_a_person_opens_again_is_not_stopped_again(tmp_path):
    """By a click, or a restart, within the seconds in which one that came up by itself is."""
    for name, args in (("select", {"open": True}), ("restart", {})):
        rig = await Wakes(tmp_path / name).begin()
        await rig.clock.advance(0.1)
        assert (await rig.press("stop"))["ok"]
        await rig.passes(2)
        assert (await rig.press(name, **args))["ok"]
        await rig.passes(15)
        assert rig.pid() is not None and pane(rig)[1], name


@on_a_loop
async def test_a_stop_that_is_refused_gives_the_terminal_back(tmp_path):
    """The session runs on, attached again; nothing says that it is being stopped."""
    rig = await Wakes(tmp_path).begin()
    await rig.clock.advance(0.1)
    acts = rig.one.act

    async def act(verb, row):
        """Its CLI says no."""
        return replace(await acts("logs", row), code=1, stderr="no")
    rig.one.act = act
    assert not (await rig.press("stop"))["ok"]
    await rig.passes(5)
    assert rig.pid() is not None and pane(rig) == (None, True)


@on_a_loop
async def test_one_that_is_being_woken_is_waited_for_before_it_moves(tmp_path):
    """Its process would come up here after the move: two in one conversation."""
    rig = Wakes(tmp_path)
    rig.asks_s = 0.0
    await rig.begin()
    await rig.clock.advance(30)
    assert (await rig.press("stop"))["ok"]
    await rig.passes(12)
    assert (await rig.press("select", open=True))["ok"]                      # a click wakes it
    await rig.clock.advance(0.1)
    await rig.terminal.attach(None)                                          # and the person looks at another one
    seen, read = [], rig.count
    rig.one.watch = rig.two.watch = lambda: (seen.append(rig.alive()), read())
    new = await rig.carry(to=WORK, stop=True)
    await rig.passes(10)
    assert rig.woken == 1 and max(seen) == 1 and rig.pid() is None           # it came, and was stopped, and then moved
    assert new.key.startswith("two/") and rig.alive() == 1


@pytest.mark.parametrize("asks_s", (GETS_THERE_S, 0.0))
@pytest.mark.parametrize("name", ("stop", "hide"))
@on_a_loop
async def test_a_stop_holds_while_an_unseen_terminal_opens_for_an_order(tmp_path, name, asks_s):
    """At every moment, from before it is started until its screen would be there: it sleeps, and nothing is typed."""
    # Catches: a session that the person stopped, awake again half a second later, with the order done.
    for steps, seconds in [(n, 0.0) for n in range(0, 16, 3)] + [(20, s) for s in (0.05, 0.1, 0.25, 0.35, 1.0)]:
        rig = Wakes(tmp_path / f"{steps}-{seconds}")
        rig.asks_s = asks_s
        await rig.begin()
        await rig.clock.advance(30)
        await rig.terminal.attach(None)                                      # the person looks at another one
        typed, unseen = [], rig.backend.lead._parts.typist._unseen

        async def order():
            """What the typing rule does with it."""
            async with unseen.on(rig.one, rig.one.rows[0], (80, 24), unsent) as (view, _screen):
                view.type_line("an order\r")
                typed.append(seconds)
        going = asyncio.ensure_future(order())
        for _ in range(steps):
            await asyncio.sleep(0)
        await rig.clock.advance(seconds)
        assert (await rig.until(asyncio.ensure_future(rig.press(name))))["ok"]
        await rig.passes(16)
        assert isinstance(going.exception(), NotOpened) and not typed, (steps, seconds)
        assert rig.pid() is None, (steps, seconds)


@on_a_loop
async def test_no_unseen_terminal_opens_while_its_cli_is_stopping_it(tmp_path):
    """The stop takes a second: an order in the middle of it opens nothing."""
    rig = await Wakes(tmp_path).begin()
    await rig.clock.advance(30)
    await rig.terminal.attach(None)
    acts, count = rig.one.act, len(rig.ptys)

    async def act(verb, row):
        """It takes its time."""
        await rig.carrying._s.sleep(1.0)
        return await acts(verb, row)
    rig.one.act = act
    stop = asyncio.ensure_future(rig.press("stop"))
    await rig.clock.advance(0.2)
    with pytest.raises(NotOpened, match="it is being stopped"):
        async with rig.backend.lead._parts.typist._unseen.on(rig.one, rig.one.rows[0], (80, 24), unsent):
            pass
    assert (await rig.until(stop))["ok"] and all(pty.closed for pty in rig.ptys[count:]) and rig.woken == 0
