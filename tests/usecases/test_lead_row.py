"""The row of the session that leads the others, while HAIDES asks its person something before it goes on: like any other
question it is orange, says what for, is counted and is told once, wherever the person is; and it takes lines as before.
"""
import asyncio                                                               # the app is one loop

import pytest                                                                # the kinds

from ade.model.rest import rest_of                                           # whether a line may be typed
from tests.usecases.held_app_rig import HeldApp                              # a CLI whose terminals the app keeps
from tests.usecases.rig import Rig, entry                                    # Claude Code's sessions

A, B = "0000000a", "0000000b"                                                # one that leads; one in front


def leads(rig: Rig, key: str, kind: "str | None") -> None:
    """The lead as pushed (`usecases/lead`), with a question of this kind, or none."""
    rig.hub.put("lead", {"session": key, "since": 1.0, "left": 3, "given": [], "stopped": False,
                         "needs": None if kind is None else {"kind": kind, "session": B}})


def says(rig: Rig, key: str) -> tuple:
    """Its words and dot, how many need the person, and what was told of it."""
    row, state = next(one for one in rig.hub.state()["rows"] if one["key"] == key), rig.hub.state()
    return row["words"], row["tone"], state["need_you"], [e["kind"] for e in state["events"] if e["key"] == key]


async def claude(root) -> "tuple[Rig, str]":
    """Two sessions of Claude Code at rest."""
    rig = Rig(root, [entry(A), entry(B)])
    await rig.sessions.poll_once()
    return rig, A


async def held(root) -> "tuple[Rig, str]":
    """Two of a CLI that a file describes."""
    rig = await HeldApp(root).begin()
    key = await rig.started()
    rig.says("state=idle")
    await rig.passes(1)
    await rig.started()
    before = [event["kind"] for event in rig.hub.state()["events"]]          # its own turn has just ended
    assert before == ["finished"]
    return rig, key


@pytest.mark.parametrize("made", [claude, held], ids=["Claude Code", "another CLI"])
@pytest.mark.parametrize("kind, words", [
    ("account", "needs you: use another account?"), ("no_prompts", "needs you: order one that asks no permission?"),
    ("stopped", "needs you: wake one that you stopped?"), ("one of tomorrow", "needs you")])
def test_a_question_of_haides_stands_in_the_row_of_the_one_that_leads(tmp_path, made, kind, words):
    # Catches: a lead that waits for a yes and nobody is told, one told at every read, or one whose answer cannot be typed
    # any more because its row asks.
    async def body():
        rig, key = await made(tmp_path)
        old = says(rig, key)[3]
        leads(rig, key, None)
        await rig.clock.advance(0.1)
        calm = says(rig, key)[1:3]
        leads(rig, key, kind)
        await rig.clock.advance(0.1)                                         # at once: not at the next read
        asks = says(rig, key)
        await rig.sessions.poll_once(key)
        again, may = says(rig, key), rest_of(next(r for r in rig.sessions.rows() if r.key == key)).now
        leads(rig, key, None)                                                # the person said yes
        await rig.clock.advance(0.1)
        over = says(rig, key)
        rig.sessions.stop()
        return calm, asks, again, may, over, old
    calm, asks, again, may, over, old = asyncio.run(body())
    assert calm[1] == 0 and calm[0] != "orange" and may
    assert asks == again == (words, "orange", 1, [*old, "needs"])
    assert over[1:] == ("dim", 0, [*old, "needs"])                           # a question clears a «ready», as any does


@pytest.mark.parametrize("made", [claude, held], ids=["Claude Code", "another CLI"])
@pytest.mark.parametrize("state, waits", [("waits", True), ("typed", True), ("working", True), ("asks_you", True),
                                          ("answered", False), ("read", False), ("ended", False), ("not_taken", False)])
def test_the_one_that_leads_waits_while_an_order_has_no_answer(tmp_path, made, state, waits):
    # Catches: a lead at rest in the list while its sessions work, one that waits for an answer that is in, one that is
    # told only at the next read, or one that nothing can be typed into any more.
    async def body():
        rig, key = await made(tmp_path)
        for kind in ("account", None):                                       # a question clears its «ready»
            leads(rig, key, kind)
            await rig.clock.advance(0.1)
        rest = says(rig, key)
        gave = {**rig.hub.state()["lead"], "given": [{"session": B, "order": 1, "state": state, "why": ""}]}
        rig.hub.put("lead", gave)
        await rig.clock.advance(0.1)                                         # at once: not at the next read
        now, may = says(rig, key), rest_of(next(r for r in rig.sessions.rows() if r.key == key)).now
        rig.hub.put("lead", {**gave, "stopped": True})                       # as after the last end of the app
        await rig.clock.advance(0.1)
        over = says(rig, key)
        rig.hub.put("lead", gave)
        await rig.clock.advance(0.1)
        rig.hub.put("lead", None)                                            # it leads no more
        await rig.clock.advance(0.1)
        ended = says(rig, key)
        rig.sessions.stop()
        return rest, now, may, over, ended
    rest, now, may, over, ended = asyncio.run(body())
    assert rest[1] == "dim" and now == (("waiting", "waits", *rest[2:]) if waits else rest) and may
    assert over == ended == rest
