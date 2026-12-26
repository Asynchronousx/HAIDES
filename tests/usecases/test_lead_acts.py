"""What the session that leads may do to the others, through the whole table of a whole app over fakes: what the person
stopped, what they type into, what is on another account; and what any other session may not."""
import asyncio                                                               # every call is awaited

import pytest                                                                # cases

from ade.adapters.env import CALLER_VARIABLE                                 # Claude Code's own name
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the person; a call from outside
from tests.usecases.rig import Rig, entry                                    # the app over fakes

A, B, L = "0000000a", "0000000b", "0000000c"


def play(tmp_path, scene, **more):
    """One scene; L leads."""
    async def body():
        rig = Rig(tmp_path, [entry(A, **more), entry(B), entry(L)])
        await rig.sessions.poll_once()
        assert (await rig.table.call("setting", {"name": "control", "value": "on"}, PAGE_CALLER))["ok"]
        led = await rig.table.call("lead-on", {"session": L}, PAGE_CALLER)
        assert led["ok"], led
        ids = {row.key: row.session_id for row in rig.sessions.shown_rows()}
        who = {key: Caller(Via.CONTROL, ids[key], key, {CALLER_VARIABLE: ids[key]}) for key in ids}
        return await scene(rig, who)
    return asyncio.run(body())


def test_what_the_person_stopped_is_woken_after_their_yes_alone(tmp_path):
    # Catches: a session that a person stopped and that is at work again behind their back, by whichever command.
    async def scene(rig, who):
        async def call(caller, act, **args):
            count = len(rig.cli.calls)
            answer = await rig.table.call(act, {"session": A, **args}, caller)
            return "the person stopped it" in str(answer.get("error")), len(rig.cli.calls) > count
        said = [await call(PAGE_CALLER, "stop")]
        for act, args in (("restart", {}), ("select", {"open": True}), ("select", {"now": True})):
            said.append(await call(who[L], act, **args))
        needs = rig.hub.state()["lead"]["needs"]
        assert (await rig.table.call("lead-yes", needs, PAGE_CALLER))["ok"]
        said += [await call(who[L], "restart"), await call(who[L], "stop"), await call(who[L], "restart")]
        return needs, said
    needs, said = play(tmp_path, scene)
    assert needs == {"kind": "stopped", "session": A}
    assert said == [(False, True), (True, False), (True, False), (True, False), (False, True), (False, True), (False, True)]


def test_nothing_is_ended_under_the_persons_hands(tmp_path):
    # Catches: a stop in the middle of the person's own words, which are gone with it (words that wait there longer:
    # `test_thrown_away`).
    async def scene(rig, who):
        rig.backend.terminal._keyed(A, b"a word\r")                          # in its pane, a moment ago
        said = [await rig.table.call(act, {"session": A}, who[L]) for act in ("stop", "restart", "hide")]
        other = await rig.table.call("stop", {"session": B}, who[L])
        await rig.clock.advance(6)
        return said, other["ok"], (await rig.table.call("stop", {"session": A}, who[L]))["ok"]
    said, *rest = play(tmp_path, scene)
    assert all("typed there a moment ago" in one["error"] and "5 at least" in one["error"] for one in said)
    assert rest == [True, True]


@pytest.mark.parametrize("args", [{"open": True}, {"now": True}])
def test_a_session_that_does_not_lead_wakes_nobody_by_a_look(tmp_path, args):
    # Catches: `select --open`, which every session may call, on one that its person has stopped.
    async def scene(rig, who):
        assert (await rig.table.call("stop", {"session": A}, PAGE_CALLER))["ok"]
        rig.cli.entries = ([entry(A, pid=None, state="stopped", status=None), entry(B), entry(L)])
        await rig.sessions.poll_once()
        opened, plain = [await rig.table.call("select", {"session": A, **more}, who[B]) for more in (args, {})]
        return opened, plain["ok"], (await rig.table.call("select", {"session": L, **args}, who[B]))["ok"]
    opened, *rest = play(tmp_path, scene)
    assert "it does not run, and to open it would wake it" in opened["error"] and rest == [True, True]
