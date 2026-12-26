"""A session that goes on with another account (`usecases/carry`), as the session that leads finds it: nothing is typed
into it on its way, nor into the copy before a person's first prompt there, of which its CLI has no record yet."""
from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace

import pytest

from ade.model.record import Origin, Record, marked, visible_rows
from ade.model.rest import Rest, rest_of
from ade.usecases.carry import NotMoved
from tests.usecases.carry_rig import HOME_ONE, WORK, Two, on_a_loop
from tests.usecases.lead_rig import row
from tests.usecases.test_carry_same import HERE, THERE, begun


@on_a_loop
async def test_nothing_is_typed_while_it_moves(tmp_path):
    """At each moment of the move the row says so."""
    # Catches: an order that starts the first session again, beside the one that came.
    rig = await Two(tmp_path).begin()
    going, seen = asyncio.ensure_future(rig.carry()), []
    for _ in range(400):
        await asyncio.sleep(0)
        seen += [rest_of(row) for row in rig.drawn() if row.moving]
        await rig.clock.advance(0.05)
        if going.done():
            break
    await going
    assert seen and set(seen) == {Rest(False, True, "it is on its way to another account")}


def test_the_copy_waits_for_a_persons_prompt():
    """It rests in the list, and an order for it waits, with the reason. Its CLI lists it as it lists any session that
    waits for its first prompt."""
    # Catches: an order that looks each second for a record that is not there, with no word of why.
    listed = row(state="blocked", status="idle", has_prompt=False)
    kept = marked(Record(None, {}), [listed], 1.0)
    kept = replace(kept, entries={id: replace(one, origin=Origin("c0", "/one/c0.jsonl")) for id, one in kept.entries.items()})
    [drawn] = visible_rows(kept, [listed])
    assert drawn.state == "done"
    assert rest_of(drawn) == Rest(False, True, "it has had no prompt yet: a person gives it the first one")


def leading(rig, account) -> None:
    """The setting is on, and `account` says whose its calls are."""
    account.source = replace(account.source, variable="MADE_UP_ID", can=replace(account.source.can, leads=True))
    rig.backend.lead._setting = lambda: "on"


async def led(rig) -> str | None:
    """Which session leads, once what is under way has settled."""
    for _ in range(3):
        await rig.read()
        await rig.clock.advance(1.0)
    now = rig.hub.state()["lead"]
    return None if now is None or now["stopped"] else now["session"]


@on_a_loop
async def test_the_control_goes_along_there_and_back(tmp_path):
    """The same conversation: its calls are known by the same id, and a start of the app names the new row."""
    rig = await begun(tmp_path)
    for account in (rig.one, rig.two):
        leading(rig, account)
    await rig.backend.lead.lead_on(rig.drawn()[0])
    for to, at in ((WORK, THERE), (HOME_ONE, HERE)):
        await rig.carry(to=to)
        assert await led(rig) == at and rig.adapters.lead.kept[0] == at
        assert rig.backend.lead.is_lead(SimpleNamespace(ids={"MADE_UP_ID": rig.talk}))


@on_a_loop
async def test_a_move_that_is_taken_back_leaves_it_leading_here(tmp_path):
    """It was stopped and started again."""
    rig = await begun(tmp_path)
    for account in (rig.one, rig.two):
        leading(rig, account)
    await rig.backend.lead.lead_on(rig.drawn()[0])
    rig.two.copies = True                                                    # what comes there is another one
    with pytest.raises(NotMoved):
        await rig.carry()
    assert await led(rig) == HERE


@on_a_loop
async def test_one_that_goes_on_under_another_id_leads_no_more_and_says_so(tmp_path):
    """A CLI whose accounts share no text: what goes on is a copy."""
    rig = await Two(tmp_path).begin()
    for account in (rig.one, rig.two):
        leading(rig, account)
    await rig.backend.lead.lead_on(rig.drawn()[0])
    new = await rig.carry()
    assert await led(rig) is None and "leads the others no more" in rig.terminal.kept[new.key]
