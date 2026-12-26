"""The disk had no room for the last word of a move that was taken back: it is written as soon as there is, and a start
that finds the move there still leaves a session alone that runs where it was left (`usecases/carry_steps`, `carry_back`).
"""
from __future__ import annotations

from dataclasses import replace

from tests.usecases.carry_rig import on_a_loop
from tests.usecases.same_rig import One
from tests.usecases.test_carry_same import HERE, THERE, begun, one_of_it, refused

HOME = "one/"


async def taken_back(rig: One) -> object:
    """It was there and back once, so that a row of it rests there; the next move fails after its line, on a disk that
    is full by then. The move as the disk has it."""
    store, write = rig.adapters.carry, type(rig.adapters.carry).write
    await rig.carry()
    await rig.carry(to=HOME, key=THERE)

    async def full(kept):
        """Room for the move itself, none for its end."""
        if kept.under is None:
            raise OSError(28, "no space left")
        await write(store, kept)
    store.write = full
    rig.two.outcomes["run"] = (1, "", "no room")
    await refused(rig)
    assert store.kept.under is not None and rig.drawn()[0].pid
    return store


@on_a_loop
async def test_the_last_word_is_written_once_there_is_room(tmp_path):
    """After the next read of a list, and a move begun meanwhile is not written over."""
    rig = await begun(tmp_path)
    store = await taken_back(rig)
    await rig.read()
    assert store.kept.under is not None                                      # it is full still
    del store.write
    await rig.read()
    await rig.clock.advance(0.1)
    one_of_it(rig, HERE)
    count = len(store.writes)
    await rig.read()
    assert len(store.writes) == count                                        # once
    del rig.two.outcomes["run"]
    await rig.carry()
    one_of_it(rig, THERE)


@on_a_loop
async def test_a_start_that_finds_it_there_still_ends_nothing_that_runs(tmp_path):
    """The app was closed while the disk was full: the session that runs here stays, whatever rests there."""
    rig = await begun(tmp_path)
    store = await taken_back(rig)
    del store.write
    store.kept = replace(store.kept, under=replace(store.kept.under, known=(), at=0))  # this move made that row
    stops = len(rig.one.acts)
    again = await One(tmp_path, rig).begin()
    await again.until(again.carrying._keep(again.carrying._alone()))
    one_of_it(again, HERE)
    assert again.one.acts[stops:] == [] and any(row.session_id == rig.talk for row in again.two.rows)
