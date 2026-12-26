"""Never two programs in one conversation (`usecases/one_alive`), at each door that starts one: a pane, in the main
window or in a session's own, a restart, a resume, a trust, a terminal that nobody sees, and New session's list.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from ade.model.pane import ATTACHING, going_on
from ade.model.source import full_key
from ade.usecases.carry import AtWork
from ade.usecases.one_alive import RunsElsewhere
from tests.usecases.apart_rig import Window
from tests.usecases.carry_rig import WORK, on_a_loop
from tests.usecases.same_rig import One
from tests.usecases.test_carry_same import BROKEN, HERE, THERE, begun, refused


async def rests(tmp_path) -> One:
    """It went on in the other account and rests there; a program of nobody's app took it up in the first."""
    rig = await begun(tmp_path)
    await rig.carry()
    rig.two.rows = tuple(replace(row, pid=None, state="done") for row in rig.two.rows)
    await rig.read()
    rig.one.rows = tuple(replace(row, pid=41) for row in rig.one.rows)       # the app has not read this yet
    return rig


def opened(rig: One, since: int) -> list:
    """The terminals that opened after the first `since`."""
    return [pty for pty in rig.ptys[since:] if pty.opened]


@on_a_loop
async def test_the_pane_opens_none(tmp_path):
    """A click on the row: the card says where it runs."""
    rig = await rests(tmp_path)
    since = len(rig.ptys)
    await rig.terminal.attach_now(rig.drawn()[0])
    card = rig.hub.state()["terminal"]["card"]
    assert opened(rig, since) == [] and "just now: end it there first" in card["lines"][0]


@on_a_loop
async def test_a_window_of_its_own_opens_none(tmp_path):
    """It asks as the main one does."""
    rig = await begun(tmp_path)
    await rig.carry()
    await rig.backend.apart.out(rig.drawn()[0])
    window = Window(rig, THERE)                                              # its page is there
    await rig.clock.advance(1)
    rig.two.rows = tuple(replace(row, pid=None, state="done") for row in rig.two.rows)
    await rig.read()
    since, rig.one.rows = len(rig.ptys), tuple(replace(row, pid=41) for row in rig.one.rows)
    await rig.backend.apart.pane(THERE).attach_now(rig.drawn()[0])
    assert [pty.opened.argv for pty in opened(rig, since)] == []
    await window.shut()


@on_a_loop
async def test_a_restart_a_resume_and_a_typing_start_none(tmp_path):
    """Each says why, and runs nothing."""
    rig = await rests(tmp_path)
    lines, row = len(rig.two.lines), rig.drawn()[0]
    life = rig.backend.lifecycle
    for ran in (await life.restart(row), await life.resume(rig.talk, row.cwd, None, full_key(WORK, rig.talk))):
        assert ran.code == 1 and "just now" in ran.stderr
    with pytest.raises(RunsElsewhere):
        await life.one_alive.refuse(row.key, row.session_id)
    assert len(rig.two.lines) == lines and rig.twice == 0


async def silent(tmp_path) -> One:
    """It went to the other account and rests there; the first one, which has its text, gives no answer."""
    rig = await begun(tmp_path)
    await rig.carry()
    rig.two.rows = tuple(replace(row, pid=None, state="done") for row in rig.two.rows)
    await rig.read()
    rig.one.error = BROKEN
    return rig


@on_a_loop
async def test_an_account_that_does_not_answer_starts_none_until_its_person_asks_again(tmp_path):
    """The line says why and what to do; a second press within the usual time starts it, a late one asks again."""
    rig = await silent(tmp_path)
    life, row, lines = rig.backend.lifecycle, rig.drawn()[0], len(rig.two.acts)
    for wait in (0, 11):
        await rig.clock.advance(wait)
        said = (await life.restart(row, True)).stderr
        assert "does not answer" in said and "Open it again right now" in said and len(rig.two.acts) == lines
    assert (await life.restart(row, True)).code == 0 and len(rig.two.acts) > lines


@on_a_loop
async def test_nothing_starts_by_itself_beside_an_account_that_does_not_answer(tmp_path):
    """However often: only a person takes that on; and what was asked for the app counts for no press."""
    rig = await silent(tmp_path)
    life, row = rig.backend.lifecycle, rig.drawn()[0]
    for _ in range(3):
        assert "does not answer" in (await life.restart(row)).stderr
    assert "does not answer" in (await life.restart(row, True)).stderr


@on_a_loop
async def test_one_that_runs_here_is_shown_though_another_account_does_not_answer(tmp_path):
    """Its pane starts nothing; an account that has no text of it is not asked at all."""
    rig = await silent(tmp_path)
    alive = rig.backend.lifecycle.one_alive
    row = replace(rig.drawn()[0], pid=7)
    assert await alive.barred(row) is None and "does not answer" in await alive.barred(replace(row, pid=None))
    rig.one.same.texts.pop(rig.talk)
    assert await alive.barred(replace(row, pid=None)) is None


@on_a_loop
async def test_an_account_that_never_ends_its_answer_is_waited_for_with_an_end(tmp_path):
    """Ten seconds, then it is one that does not answer."""
    rig = await silent(tmp_path)

    async def never():
        """No answer."""
        await asyncio.get_running_loop().create_future()
    rig.one.error, rig.one.read_rows = None, never
    asked = asyncio.ensure_future(rig.backend.lifecycle.restart(rig.drawn()[0], True))
    assert "does not answer" in (await rig.until(asked, 12)).stderr


@on_a_loop
async def test_new_session_offers_none_that_runs_elsewhere(tmp_path):
    """Neither account's list has it."""
    rig = await rests(tmp_path)
    await rig.read()
    for key in (HERE, THERE):
        assert rig.talk in await rig.backend.lifecycle.one_alive.held(key)


@on_a_loop
async def test_what_lies_over_a_pane_gives_back_what_was_there(tmp_path):
    """After any number of steps; and not over the pane of another session."""
    rig = await begun(tmp_path)
    await rig.terminal.attach(rig.drawn()[0], explicit=True)
    await rig.clock.advance(4.0)
    for since in (1, 2):
        rig.terminal.cover((HERE,), going_on("another", since))
    card = rig.hub.state()["terminal"]["card"]
    assert (card["kind"], card["since"]) == (ATTACHING, 2)
    rig.terminal.uncover()
    assert rig.hub.state()["terminal"]["card"] is None
    rig.terminal.cover((THERE,), going_on("another", "three"))
    assert rig.hub.state()["terminal"]["card"] is None


@on_a_loop
async def test_one_that_a_pane_opened_a_moment_ago_does_not_move(tmp_path):
    """Its list says that it rests, and its terminal is not shown any more: a process may be on its way."""
    rig = await begun(tmp_path)
    rig.one.rows = tuple(replace(row, pid=None, state="done") for row in rig.one.rows)
    await rig.read()
    rig.backend.lifecycle.stops.opened(HERE)
    moves = asyncio.ensure_future(rig.carry())
    for _ in range(3):
        await rig.clock.advance(1)
    assert not moves.done() and rig.two.lines == []                          # waited for
    rig.one.rows = tuple(replace(row, pid=77, state="working", status="busy") for row in rig.one.rows)
    with pytest.raises(AtWork):                                              # it runs, and is asked about
        await moves
    assert rig.two.lines == [] and rig.twice == 0


@on_a_loop
async def test_one_that_its_own_window_opens_does_not_move_until_it_runs(tmp_path):
    """The window's terminal is asked, not the main one's; one that never says that it runs stays where it is."""
    rig = await begun(tmp_path)
    rig.one.rows = tuple(replace(row, pid=None, state="done") for row in rig.one.rows)
    await rig.read()
    await rig.backend.apart.out(rig.drawn()[0])
    window = Window(rig, HERE)
    await rig.clock.advance(1)
    while rig.backend.apart.pane(HERE).kind is None:                         # it is woken there
        await asyncio.sleep(0)
    rig.backend.apart.pane(HERE)._run.pty.pid = 4242                         # its attach lives
    rig.backend.lifecycle.stops.ended(HERE)                                  # the terminal alone says it
    assert "being opened just now" in await refused(rig)
    assert rig.two.lines == [] and [row.key for row in rig.drawn()] == [HERE]
    await window.shut()
