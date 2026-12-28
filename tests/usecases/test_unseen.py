"""`usecases/unseen`: a terminal on a session that nobody sees, for one line."""
import asyncio                                                               # the clock moves while it opens
from types import SimpleNamespace                                            # a source with one line

import pytest                                                                # a refusal is awaited

from ade.model import palette
from ade.model.claude.input_line import unsent
from ade.model.command_line import CommandLine
from ade.usecases.unseen import OPENS_S, SETTLES_S, TAKES_S, WHOLE_S, NotOpened, Unseen
from tests.fakes.clock import FakeClock
from tests.fakes.log import FakeLog
from tests.fakes.pty_bridge import FakePty
from tests.usecases.lead_rig import row
from tests.usecases.rig import Rig                                          # Claude Code as a source

ATTACHING = "\x1b[?2004h\r\n  \x1b[2mAttaching…\x1b[0m\r\n".encode()          # what Claude Code says first
SCREEN = "\x1b[?2004hscreen\r\n❯\u00a0\r\n\x1b[38;5;244m────────\x1b[0m".encode()  # and its session's own, with its line
SOURCE = SimpleNamespace(source=SimpleNamespace(id=""), open_line=lambda _row: CommandLine(("show", "it"), "/work"), open_environment=lambda _row: {"A": "1"})


def opened(act, source=SOURCE, shown=row()):
    """`act(clock, pty)` while a terminal is on its way; what came of it, and the events."""
    async def body():
        clock, pty, events = FakeClock(), FakePty(), []

        async def use():
            unseen = Unseen(lambda: pty, clock, FakeLog(), lambda: palette.BUILTIN["dark"])
            async with unseen.on(source, shown, (90, 30), unsent) as (view, screen):
                events.append((clock.monotonic(), screen()))
                view.type_line("x")
            events.append(clock.monotonic())
        task = asyncio.create_task(use())
        await act(clock, pty)
        await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), 2)
        return task, events, pty
    return asyncio.run(body())


async def _steps(clock, *seconds):
    """Time passes, each piece after what was started has run."""
    for one in seconds:
        for _ in range(5):
            await asyncio.sleep(0)
        await clock.advance(one)
    for _ in range(5):
        await asyncio.sleep(0)


def test_it_waits_for_the_screen_then_a_moment_and_closes_after_the_line():
    # Catches: keys typed before the program takes any; a terminal closed on the line, which is then lost.
    async def act(clock, pty):
        await _steps(clock, 0)
        pty.emit(SCREEN)
        await _steps(clock, SETTLES_S, TAKES_S)
    task, events, pty = opened(act)
    assert task.exception() is None and events[0][1] == SCREEN
    assert events[1] - events[0][0] == pytest.approx(TAKES_S) and pty.closed


@pytest.mark.parametrize("pid, given", [(7, "1"), (None, None)], ids=["runs", "does not run"])
def test_only_a_running_session_is_opened_with_links_by_their_text(tmp_path, pid, given):
    # Catches: the variable on an attach that wakes the session, which may start Claude Code's service with it.
    async def act(clock, pty):
        await _steps(clock, 0)
        pty.emit(SCREEN)
        await _steps(clock, SETTLES_S, TAKES_S)
    _task, _events, pty = opened(act, Rig(tmp_path).backend.sources.of(""), row("0000000a", pid=pid))
    assert pty.opened.argv == ("claude", "attach", "0000000a") and pty.opened.env.get("FORCE_HYPERLINK") == given


def test_the_words_before_the_sessions_own_screen_are_not_taken_for_it():
    # Catches: a look at «Attaching…», which has no line to type on: on Windows the chat comes half a second later, and
    # each of 117 looks was over before it.
    async def act(clock, pty):
        await _steps(clock, 0)
        pty.emit(ATTACHING)
        await _steps(clock, SETTLES_S, 0.9)                                  # longer than the old wait
        pty.emit(SCREEN)
        await _steps(clock, SETTLES_S, TAKES_S)
    task, events, pty = opened(act)
    assert task.exception() is None and events[0][1] == ATTACHING + SCREEN and pty.closed


def test_a_menu_in_place_of_the_line_is_waited_for_only_so_long():
    # Catches: a terminal that stays open on a menu for ever, and keeps the person's pane out.
    async def act(clock, pty):
        await _steps(clock, 0)
        pty.emit(ATTACHING + "❯\u00a01. Yes".encode())
        await _steps(clock, WHOLE_S, SETTLES_S, TAKES_S)
    task, events, pty = opened(act)
    assert task.exception() is None and unsent(events[0][1]) is None and pty.closed


@pytest.mark.parametrize("fault", ["late", "ended", "ended before the line"])
def test_a_session_that_does_not_show_is_no_terminal(fault):
    # Catches: a wait without an end; a program left behind.
    async def act(clock, pty):
        await _steps(clock, 0)
        if fault == "ended before the line":
            pty.emit(ATTACHING)
        if fault != "late":
            pty.end(1)
        await _steps(clock, OPENS_S, 1)
    task, events, pty = opened(act)
    assert isinstance(task.exception(), NotOpened) and events == [] and pty.closed
