"""A session that came from another account and has not been answered since is at rest, whatever a command of its CLI
makes its list say (`model/went`, `usecases/row_facts`)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from ade.model.conversation import LastTurn
from ade.usecases.carry import AtWork
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.same_rig import One
from tests.usecases.test_carry_same import HERE, THERE, begun, one_of_it

HOME = "one/"


def listed(rig, **fields) -> None:
    """What its CLI says of it from now on."""
    rig.two.rows = tuple(replace(row, **fields) for row in rig.two.rows)


async def compacted(rig) -> None:
    """`/compact` in a session that came: at work, and then listed as one that waits, with nothing named."""
    await rig.carry()
    listed(rig, state="working", status="busy")
    await rig.read()
    assert rig.drawn()[0].state == "working"
    listed(rig, state="blocked", status="idle")
    await rig.read()


@on_a_loop
async def test_a_command_without_an_answer_leaves_it_at_rest(tmp_path):
    """Its row is calm, after a new start of the app as well, and a move back asks nothing."""
    rig = await begun(tmp_path)
    await compacted(rig)
    assert rig.drawn()[0].state == "done"
    again = await One(tmp_path, rig).begin()
    assert again.drawn()[0].state == "done"
    await again.carry(to=HOME, key=THERE)
    one_of_it(again, HERE)


@pytest.mark.parametrize("says", ("an answer", "no time", "no read"))
@on_a_loop
async def test_one_that_may_be_asking_is_not_called_calm(tmp_path, says):
    """It answered here since, or nobody can tell: it reads «needs you», and a move asks before it cuts that short."""
    rig = await begun(tmp_path)
    await compacted(rig)
    history = rig.two.conversations
    history.answer = LastTurn(None if says == "no time" else int(rig.clock.now() * 1000) + 1, False)
    history.error = OSError("made-up") if says == "no read" else None
    await rig.read()
    assert rig.drawn()[0].state == "blocked"
    with pytest.raises(AtWork):
        await rig.carry(to=HOME, key=THERE)


@on_a_loop
async def test_a_text_that_was_not_read_in_time_is_calm_once_it_was(tmp_path):
    """Not known is no answer: nothing is forgotten meanwhile."""
    rig = await begun(tmp_path)
    await compacted(rig)
    rig.two.conversations.answer = LastTurn(None, False)
    await rig.read()
    rig.two.conversations.answer = LastTurn(0, False)
    await rig.read()
    assert rig.drawn()[0].state == "done"
