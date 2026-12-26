"""A conversation that moves between two accounts is never lost and never alive twice (`usecases/carry`), whatever is
pressed, whatever fails and wherever the app ends: at every read of a list at most one session of it lives and one row
of it is drawn, and at the end there is one, alive when it was alive before.
"""
from __future__ import annotations

import asyncio
import random

import pytest

from ade.model.source import full_key
from ade.usecases.carry import NotMoved
from tests.usecases.carry_rig import HOME_ONE, WORK, Two, on_a_loop


async def _turns(rig: Two, count: int) -> None:
    """`count` turns of the loop, the clock going on a second at every eighth."""
    for turn in range(count):
        await asyncio.sleep(0)
        if turn % 8 == 7:
            await rig.clock.advance(1.0)


async def _killed(*mine: asyncio.Task) -> None:
    """The app ends as it is: nothing of it goes on, and nothing of it is told."""
    left = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    for task in left:
        task.cancel()
    await asyncio.gather(*left, *mine, return_exceptions=True)


def _sound(rig: Two) -> None:
    """At no read two alive, or two drawn."""
    assert all(alive <= 1 and drawn <= 1 for alive, drawn in rig.seen), rig.seen


async def _after(rig: Two, ran: bool) -> None:
    """The next run of the app, once all is quiet: one row, alive as it was; one that moved lives."""
    await _turns(rig, 1200)
    await rig.read()
    _sound(rig)
    assert len(rig.drawn()) == 1 and not rig.drawn()[0].moving
    assert rig.alive() == int(ran or rig.drawn()[0].key.startswith(WORK))
    assert rig.adapters.carry.kept.under is None


@pytest.mark.parametrize("ran", [True, False], ids=["alive", "at rest"])
@pytest.mark.parametrize("late", [0, 9], ids=["at once", "late"])
@on_a_loop
async def test_an_end_of_the_app_at_any_moment(tmp_path, ran, late):
    """The app ends after each number of turns of its loop, and starts again."""
    ends = set()
    for turns in range(0, 130):
        rig = await Two(tmp_path / f"{turns}", **({} if ran else {"pid": None, "status": None})).begin()
        rig.two.late = late
        disk = _Frozen(rig)
        task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(WORK, ""), False))
        await _turns(rig, turns)
        disk.stop()
        await _killed(task)
        disk.back()
        _sound(rig)
        again = await Two(tmp_path / f"{turns}-again", rig).begin()
        await _after(again, ran)
        ends.add(again.drawn()[0].key.split("/")[0])
    assert ends == {HOME_ONE, WORK}                                          # both: taken back, and ended


class _Frozen:
    """An app that is killed does nothing more: from `stop` on its accounts and its files refuse whatever its last
    handlers try, as if there were none."""

    def __init__(self, rig: Two):
        """Nothing frozen."""
        self._rig, self._held = rig, []

    def stop(self) -> None:
        """What it would still do has no effect."""
        async def nothing(*args, **fields):
            """The process is gone."""
            raise asyncio.CancelledError
        a = self._rig.adapters
        for thing, names in ((self._rig.one, ("run", "act", "read_rows")), (self._rig.two, ("run", "act", "read_rows")),
                             (a.carry, ("write",)), (a.record, ("write",)), (a.groups, ("write",))):
            for name in names:
                self._held.append((thing, name))
                setattr(thing, name, nothing)

    def back(self) -> None:
        """The next run finds them."""
        for thing, name in self._held:
            delattr(thing, name)


@pytest.mark.parametrize("seed", range(60))
@on_a_loop
async def test_any_presses_and_restarts(tmp_path, seed):
    """Presses on either account, some twice at once, steps that fail, and the app
    that ends: the conversation goes on in one session."""
    dice = random.Random(seed)
    rig = await Two(tmp_path / "0").begin()
    for step in range(10):
        for account in (rig.one, rig.two):
            account.outcomes = {verb: (1, "", "it fails") for verb in ("stop", "run", "restart")
                                if dice.random() < 0.15}
            account.late, account.silent = dice.choice((0, 0, 2, 4)), dice.random() < 0.3
        alive = rig.alive()
        tasks = [asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(dice.choice((HOME_ONE, WORK)), ""),
                                                          dice.random() < 0.5)) for _ in range(dice.choice((1, 1, 2, 3)))]
        await _turns(rig, dice.randrange(0, 400))
        if dice.random() < 0.4:                                              # the app ends, wherever it is
            disk = _Frozen(rig)
            disk.stop()
            await _killed(*tasks)
            disk.back()
            _sound(rig)
            rig = Two(tmp_path / f"{step + 1}", rig)
            rig.one.outcomes, rig.two.outcomes = {}, {}
            await rig.begin()
        await _turns(rig, 900)
        for task in tasks:
            assert task.done() and (task.cancelled() or isinstance(task.exception(), (NotMoved, type(None))))
        await rig.read()
        _sound(rig)
        assert len(rig.drawn()) == 1, (seed, step)
        assert rig.alive() <= alive                                          # a start that its CLI refused: at rest
        if not rig.alive():                                                  # as a click on it would do
            row = rig.drawn()[0]
            account = rig.one if row.key.startswith(HOME_ONE) else rig.two
            account.outcomes = {}
            await rig.lifecycle.restart(row)
            await rig.read()
            assert rig.alive() == 1
