"""An account that was taken out of the app is known still, as a place where a conversation may run (`usecases/places`),
and what stands in the list is never in the History, though an account that it came by is not there any more.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from ade.adapters.env import Env
from ade.adapters.sources_store import SourcesStore
from ade.model.carry import left_for
from ade.model.source import full_key
from ade.usecases.history import hidden, lives
from ade.usecases.one_alive import RunsElsewhere
from ade.usecases.places import PLACES_FILE, Places
from tests.fakes.clock import FakeClock
from tests.usecases.carry_rig import WORK, on_a_loop
from tests.usecases.same_rig import One, SameAccount
from tests.usecases.test_carry_same import BROKEN, HERE, THERE, begun

THIRD = "madeup@third"


async def left(tmp_path) -> One:
    """It went on in the other account, where it runs, and that account was taken out of the app."""
    rig = await begun(tmp_path)
    rig.two.source = replace(rig.two.source, home=str(tmp_path))
    await rig.carry()
    rig.backend.sources.remove(WORK)
    return rig


@on_a_loop
async def test_it_is_not_opened_beside_one_that_runs_there(tmp_path):
    """The words name that account; at rest there it opens; one that gives no answer is «not known»."""
    rig = await left(tmp_path)
    alive = rig.backend.lifecycle.one_alive
    with pytest.raises(RunsElsewhere, match="an account that is not in HAIDES any more: end it there first"):
        await alive.refuse(HERE, rig.talk, True)
    rows, rig.two.rows = rig.two.rows, tuple(replace(row, pid=None, state="done") for row in rig.two.rows)
    await alive.refuse(HERE, rig.talk)
    rig.two.rows, rig.two.error = rows, BROKEN
    with pytest.raises(RunsElsewhere, match="does not answer"):
        await alive.refuse(HERE, rig.talk, True)


@on_a_loop
async def test_one_that_is_added_again_is_an_account_like_any_other(tmp_path):
    """Not asked twice, and called as the others are."""
    rig = await left(tmp_path)
    assert rig.backend.places.of(rig.two.source.cli) == (rig.two,) and rig.backend.places.of("another") == ()
    rig.backend.sources.add(rig.two)
    assert rig.backend.places.of(rig.two.source.cli) == ()


class Maker:
    """Makes accounts of the CLI `madeup`, which run nothing."""
    cli = "madeup"

    def source(self, added, beside):
        """One, in its folder."""
        made = SameAccount(added.id)
        made.source = replace(made.source, cli=self.cli, home=added.home, number=added.number)
        return made


@on_a_loop
async def test_it_is_known_after_a_new_start(tmp_path):
    """Its name, its number and its folder; not one whose folder is gone, nor one of a CLI with no such accounts."""
    rig = await One(tmp_path).begin()
    store = SourcesStore(Env({"HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path / "data")}), PLACES_FILE)
    first = Places(rig.backend.sources, store, Maker(), FakeClock(), rig.log)
    for name, there in (("kept", True), ("gone", False)):
        one = SameAccount(f"madeup@{name}")
        one.source = replace(one.source, cli="madeup", home=str(tmp_path / name), account=name, number=3)
        there and (tmp_path / name).mkdir()
        rig.backend.sources.add(one)
        rig.backend.sources.remove(one.source.id)
        while first._tasks:
            await next(iter(first._tasks))
    again = Places(rig.backend.sources, store, Maker(), FakeClock(), rig.log)
    assert again.of("madeup") == ()
    await again.load()
    (one,) = again.of("madeup")
    assert (one.source.id, one.source.account, one.source.number) == ("madeup@kept", "kept", 3)
    assert [each.name for each in (tmp_path / "data").rglob("*.json")] == [PLACES_FILE]


@on_a_loop
async def test_what_stands_in_the_list_is_not_in_the_history_when_the_one_in_the_middle_is_gone(tmp_path):
    """From the first to the second and on to the third; nor is it ever forgotten by its first name."""
    rig = await begun(tmp_path)
    await rig.carry()
    third = SameAccount(THIRD)
    third.source = replace(third.source, cli=rig.one.source.cli, home=None)
    third.rows = tuple(replace(row, pid=5) for row in rig.two.rows)
    rig.backend.sources.add(third)
    here, there = full_key(THIRD, "0000000a"), full_key(THIRD, rig.talk)
    await rig.sessions.poll_once(here)
    rig.sessions.record_of(THERE).change(lambda record: left_for(record, rig.talk, THIRD, 0.0, True))
    rig.backend.sources.remove(WORK)
    assert lives(rig.sessions, full_key(rig.one.source.id, rig.talk)) == there
    assert hidden(rig.sessions) == ()
