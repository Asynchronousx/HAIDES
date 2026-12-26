"""The History of a conversation that went on between two accounts (`usecases/history`, `usecases/hiding`): it stands
there once, opens where it is now, and is forgotten in both. And one that ran in a terminal stands in it whatever its
account.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from ade.model.carry import left_for
from ade.model.source import full_key
from ade.usecases.commands.table import PAGE_CALLER
from ade.usecases.history import hidden, history
from tests.usecases.carry_rig import HOME_ONE, WORK, on_a_loop
from tests.usecases.same_rig import One
from tests.usecases.test_carry_same import HERE, THERE, begun


async def asked(rig: One, command: str, **args) -> dict:
    """A command, as a page sends it; its answer."""
    answer = await rig.table.call(command, args, PAGE_CALLER)
    assert answer["ok"], answer
    return answer


@on_a_loop
async def test_a_hidden_one_stands_there_once_and_opens_where_it_is_now(tmp_path):
    """The row that was left is no second entry, before the hide and after it."""
    rig = await begun(tmp_path)
    await rig.carry()
    await asked(rig, "hide", session=THERE)
    talk = full_key(WORK, rig.talk)
    assert [entry.session_id for entry in hidden(rig.sessions)] == [talk] and rig.drawn() == []
    assert len(await history(rig.sessions, 9.0)) == 1
    await asked(rig, "restore", session_id=full_key(HOME_ONE, rig.talk))     # by the name an older page has
    assert [row.key for row in rig.drawn()] == [THERE] and hidden(rig.sessions) == () and rig.twice == 0


@on_a_loop
async def test_a_forgotten_one_is_gone_from_both(tmp_path):
    """Its row in the account that was left too, and it is not drawn again from either."""
    rig = await begun(tmp_path)
    await rig.carry()
    await asked(rig, "hide", session=THERE)
    await asked(rig, "forget", session_id=full_key(WORK, rig.talk))
    await rig.read()
    assert rig.one.rows == rig.two.rows == () and rig.sessions.shown_rows() == () and hidden(rig.sessions) == ()
    assert [record.entry(rig.talk) for _, record in rig.sessions.records()].count(None) == \
        len(list(rig.sessions.records()))


@pytest.mark.parametrize("at", (HOME_ONE, WORK))
@on_a_loop
async def test_one_that_ran_in_a_terminal_stands_there_under_any_account(tmp_path, at):
    """Seen while it ran, and ended there."""
    rig = await begun(tmp_path)
    account, talk = rig.one if at == HOME_ONE else rig.two, "77777777-0000-4000-8000-000000000000"
    before = account.rows
    account.rows += (replace(rig.one.rows[0], key="p77", kind="interactive", id=None, pid=77, session_id=talk),)
    await rig.read()
    account.rows = before
    await rig.read()
    assert [entry.session_id for entry in hidden(rig.sessions)] == [full_key(at, talk)]


@on_a_loop
async def test_one_whose_other_account_left_the_app_stands_where_it_was(tmp_path):
    """It went on in an account that HAIDES has no more."""
    rig = await begun(tmp_path)
    rig.sessions.record_of(HERE).change(lambda record: left_for(record, rig.talk, "made-up@gone", 1.0, True))
    await rig.read()
    assert [entry.session_id for entry in hidden(rig.sessions)] == [full_key(HOME_ONE, rig.talk)]
