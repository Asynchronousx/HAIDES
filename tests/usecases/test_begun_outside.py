"""Which sessions were begun outside HAIDES (`model/begun`), through what makes them so and what ends it: opened into the
list, one or all; over a restart, a `/clear` and a fork; until HAIDES itself starts the conversation anew. With the real
wiring over the fakes."""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # an entry changed

from ade.model import own as rules                                           # the real policy
from ade.model.fork import fork_labelled
from ade.model.record import Record, due, marked, merge
from ade.model.row import Row
from ade.usecases.commands.table import PAGE_CALLER
from ade.usecases.own import adopt_all, begun_outside
from tests.fakes.record_store import FakeRecordStore
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.test_adopt import A, B, C, PLAIN, ready, sid
from tests.usecases.test_carry_follow import HERE, begun, runs, settles
from tests.usecases.test_carry_same import HOME_ONE, THERE
from tests.usecases.wake_rig import BROUGHT, bring, until_done
from tests.usecases.wake_rig import ready as to_bring


def outside(rig) -> set:
    """The rows that were."""
    return {row.key for row in rig.sessions.rows() if begun_outside(rig.backend.sessions, row)}


def test_one_that_is_opened_into_the_list_is_and_stays_so_after_a_restart(tmp_path):
    # Catches: the bare name told to a session of a plain terminal; the whole path told to one that HAIDES began.
    async def body():
        store = FakeRecordStore()
        rig = await ready(tmp_path / "one", store)
        assert outside(rig) == set()
        assert (await rig.table.call("adopt", {"session": B}, PAGE_CALLER))["ok"]
        assert outside(rig) == {B}
        again = await ready(tmp_path / "two", store)                         # the next start
        assert outside(again) == {B}
        await adopt_all(again.backend.sessions)
        await again.sessions.poll_once()
        return outside(again)
    assert asyncio.run(body()) == {B, C, PLAIN}


def test_a_new_conversation_of_its_row_and_its_fork_are_too():
    # Catches: a `/clear` after which the session is told a name that its shell does not find; the same for a fork.
    def row(number: int, key: str) -> Row:
        return Row(key, "background", "/work", number, key, sid(f"{number:x}"), None, 7, "idle", "done", None, {})
    old, new, fork = row(10, "0000000a"), row(11, "0000000a"), row(12, "0000000c")
    before = marked(Record(None, {}), [old], 1.0, outside=True)
    assert before.outside == {old.session_id} and due(replace(before, outside=frozenset()), before, 1.0, 1.0)
    after = merge(before, [new], 2.0, True, False, frozenset({new.key}))
    assert new.session_id in after.outside
    both = marked(before, [fork], 2.0)
    assert both.outside == before.outside                                    # one that HAIDES began beside it is not
    assert fork_labelled(both, [old, fork], {fork.key: old.session_id}).outside == {old.session_id, fork.session_id}


def test_one_that_haides_brings_here_is_so_no_more(tmp_path):
    # Catches: the long path for ever in the first words of a session that has the `PATH` of HAIDES by now.
    async def body():
        rig = await to_bring(tmp_path)
        plain = next(one for one in rig.sessions.rows() if one.kind == "interactive")
        await rig.sessions.record.mark([plain], True)
        assert begun_outside(rig.backend.sessions, plain)
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000b1\n", "", BROUGHT)
        answer = await until_done(rig, bring(rig))
        here = next(one for one in rig.sessions.rows() if one.session_id == plain.session_id)
        return answer["ok"], here.kind, begun_outside(rig.backend.sessions, here)
    assert asyncio.run(body()) == (True, "background", False)


@on_a_loop
async def test_a_move_ends_it_and_another_program_that_takes_it_up_begins_it(tmp_path):
    """HAIDES starts it in the other account; then somebody opens it in the first one, from a terminal."""
    rig = await begun(tmp_path)
    record = rig.sessions.record_of(HERE)
    await record.mark(rig.one.rows, True)
    first = rig.drawn()[0]
    assert begun_outside(rig.sessions, first)
    there = await rig.carry()
    assert there.key == THERE and not begun_outside(rig.sessions, there)
    await rig.carry(to=HOME_ONE)                                                    # and back: HAIDES starts it here as well
    assert rig.drawn()[0].key == HERE and not begun_outside(rig.sessions, rig.drawn()[0])
    await rig.carry()
    runs(rig.two, None, state="done"), runs(rig.one, 41)
    await settles(rig)
    assert rig.drawn()[0].key == HERE and begun_outside(rig.sessions, rig.drawn()[0])
