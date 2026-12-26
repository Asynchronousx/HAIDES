"""«Leading» (`filter-leading`) through the real wiring over the fakes, the leading itself put into the pushed state: the
line's number and the rows it draws, the one that leads first; the words that find the same; what lets it go."""
import asyncio                                                               # the use cases are async

import pytest                                                                # the words, one by one

from tests.usecases.rig import entry                                         # a listed session
from tests.usecases.test_filter_working import (ASKS, READY, REST, STILL, WORKS, do, found, listed,  # five sessions
                                                rig_of)

NONE = "filter-leading: no session leads the others"                         # the refusal
OTHERS = {ASKS: "asks_you", READY: "answered", WORKS: "working", STILL: "ended"}  # two with an order out


def led(session: str = REST, stopped: bool = False, **given: str) -> dict:
    """`state.lead` as pushed: who leads, and how each session it gave work to stands."""
    return {"session": session, "since": 0.0, "orders": 1, "needs": None, "stopped": stopped,
            "given": [{"session": key, "order": n, "state": state} for n, (key, state) in enumerate(given.items(), 1)]}


def test_the_line_is_there_while_one_leads_and_chosen_it_draws_it_first_then_those_at_work(tmp_path):
    # Catches: a line offered with nobody leading, one that stopped counted, a session drawn whose order is over, the
    # lead in the list's place, another choice left on beside it, any of it saved.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "filter", text="")
        seen = [found(rig)["leading"], await do(rig, "filter-leading", on=True), rig.hub.view.only_leading]
        rig.hub.put("lead", led(stopped=True))
        seen.append(found(rig)["leading"])
        rig.hub.put("lead", led(**OTHERS))
        seen.append(found(rig)["leading"])
        await do(rig, "filter-working", on=True)
        answer = (await do(rig, "filter-leading", on=True))["result"]
        chosen = found(rig)
        await do(rig, "hide-all")                                            # what is drawn, and nothing else
        return seen, answer, chosen, dict(rig.store.layout or {}), [r["key"] for r in rig.hub.state()["rows"]]
    seen, answer, chosen, layout, left = asyncio.run(body())
    assert seen == [0, {"ok": False, "error": NONE}, False, 0, 3]
    assert (answer["filter"], answer["only_leading"], answer["only_working"]) == ("", True, False)
    assert chosen["keys"] == [REST, WORKS, ASKS] and chosen["count"] == "3 of 5"
    assert (chosen["leading"], chosen["working"], chosen["folders"]) == (0, 0, [])
    assert "only_leading" not in layout and set(left) == {READY, STILL}


@pytest.mark.parametrize("typed", ["leading", "leads", "led"])
def test_the_words_typed_find_the_same(tmp_path, typed):
    # Catches: a word that finds nothing, or finds one whose order is over; a word that goes on finding when nobody leads.
    async def body():
        rig = await rig_of(tmp_path)
        rig.hub.put("lead", led(**OTHERS))
        await do(rig, "filter", text=typed)
        before = found(rig)["keys"]
        rig.hub.put("lead", None)                                            # between two reads of the list
        return before, found(rig)["keys"]
    before, after = asyncio.run(body())
    assert sorted(before) == sorted([REST, WORKS, ASKS]) and after == []


def test_it_follows_the_orders_and_goes_with_the_leading(tmp_path):
    # Catches: a list that waits for the next read, the session in front taken away under the person as its order ends, a
    # list left empty when the leading is over.
    async def body():
        rig = await rig_of(tmp_path)
        rig.hub.put("lead", led(**OTHERS))
        await do(rig, "filter-leading", on=True)
        await do(rig, "select", session=WORKS)
        rig.hub.put("lead", led(**{**OTHERS, WORKS: "answered", READY: "waits"}))
        kept = found(rig)["keys"]
        await rig.sessions.poll_once()
        read = found(rig)["keys"]
        await do(rig, "select", session=REST)
        moved = found(rig)["keys"]
        rig.hub.put("lead", led(ASKS))                                       # another one leads
        other = found(rig)["keys"]
        rig.hub.put("lead", None)
        return kept, read, moved, other, rig.hub.view, found(rig)
    kept, read, moved, other, view, after = asyncio.run(body())
    assert kept == read == [REST, READY, WORKS, ASKS] and moved == [REST, READY, ASKS]
    assert other[0] == ASKS and set(other) <= {ASKS, REST}
    assert (view.only_leading, view.kept, view.filter) == (False, None, "") and len(after["keys"]) == 5
    assert after["leading"] == 0


def test_a_lead_that_leaves_the_list_lets_it_go(tmp_path):
    # Catches: an empty list, or a list of the others alone, when the session that leads is no longer there.
    async def body():
        rig = await rig_of(tmp_path)
        rig.hub.put("lead", led("0000000f"))                                 # not listed
        await do(rig, "filter", text="")
        offered = found(rig)["leading"]
        rig.hub.put("lead", led(REST))
        await do(rig, "filter-leading", on=True)
        rig.cli.entries = [one for one in listed() if one["id"] != REST] or [entry(ASKS)]
        await rig.sessions.poll_once()
        return offered, rig.hub.view.only_leading, len(found(rig)["keys"])
    assert asyncio.run(body()) == (0, False, 4)
