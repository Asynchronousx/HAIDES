"""The person says no to a question of the session that leads; and what an order waits for, in the menu's own word."""
import pytest                                                                # cases

from ade.model.lead_need import WORDS
from ade.model.orders import State
from ade.model.source import full_key
from ade.usecases import lead_waits, typing_rule
from tests.usecases.lead_world import LEAD
from tests.usecases.test_lead import ONE, TWO, play
from tests.usecases.test_lead_faults import heard

OTHER, THIRD = full_key("second", "o0000000"), full_key("second", "p0000000")


def test_a_no_drops_what_waits_for_that_yes_and_the_lead_hears_it():
    # Catches: a row that stays orange for good; an order that a later yes to something else types after all.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(OTHER, "a"), await w.lead.desk.give(OTHER, "b"), await w.lead.desk.give(THIRD, "c")
        await w.lead.desk.give(ONE, "mine")
        w.lead.no(**{"key": w.state["needs"]["session"], "kind": "account"})
        assert w.state["needs"] is None
        await w.go(3)
        assert heard(w) == ["HAIDES: orders 1, 2 and 3 were not given: the person said no"]
        assert {one["session"]: (one["state"], one["why"]) for one in w.state["given"]}[OTHER] == ("ended", "no")
        assert w.lead.desk.orders()[3].state.value in ("typed", "working") and w.state["needs"] is None
        w[LEAD].answer("I heard")
        await w.lead.desk.give(OTHER, "again")                               # only a new order asks again
        assert w.state["needs"] == {"kind": "account", "session": OTHER}
        with pytest.raises(ValueError, match="not asked any more"):
            w.lead.no(OTHER, "stopped")                                      # another question than the one shown
        assert not [key for key, _ in w.typed if key in (OTHER, THIRD)]
    play(scene, ONE, OTHER, THIRD)


def test_a_no_to_a_command_of_the_leads():
    # Catches: a lead that waits for a word, or runs what the person has just refused.
    async def scene(w):
        await w.led()
        assert w.lead.not_now("restart", {"session": OTHER})
        w.lead.no(OTHER, "account")
        await w.go(3)
        assert heard(w) == [f"HAIDES: the person said no. Do not run it: `haides restart {OTHER}`"]
        assert w.state["needs"] is None
    play(scene, OTHER)


def test_every_reason_has_a_word_of_its_own_in_the_menu():
    # Catches: «waits», and nobody who says for what.
    known = {value for name, value in vars(typing_rule).items() if name.isupper() and isinstance(value, str)} - {
        typing_rule.GONE, typing_rule.CANNOT, typing_rule.HELD, typing_rule._END,  # over; no reason: a way to show it, a key
        typing_rule.WORKING, typing_rule.DONE, typing_rule.ERROR, typing_rule.IDLE}  # and what its program says
    assert all(lead_waits.word(why) not in ("", "terminal") for why in {*known, *WORDS.values()})
    assert lead_waits.word("no terminal could be opened on it: it ended at once") == "terminal" and lead_waits.word("") == ""


def test_an_order_that_waits_for_another_look_says_for_what():
    # Catches: «order 10 waits:  End your turn».
    async def scene(w):
        await w.led()
        w[ONE].set(status=None)
        w.lead.desk._later(ONE, 30.0)
        first, second = await w.lead.desk.give(ONE, "a"), await w.lead.desk.give(TWO, "b")
        assert first.state.value == "waits" and first.why and w.state["given"][0]["why"] and second.state.value == "typed"
    play(scene, ONE, TWO)


def test_an_order_behind_one_that_waits_says_so_and_an_end_is_no_wait():
    # Catches: «order 4 waits:  End your turn», «waits for the order before it» where a yes is what is missing, and «waits: its terminal did not open» beside an order that is over.
    async def scene(w):
        await w.led()
        w[ONE].set(state="blocked", status=None, waiting_for="permission prompt")
        first, second = await w.lead.desk.give(ONE, "a"), await w.lead.desk.give(ONE, "b")
        assert first.why and second.why == lead_waits.BEHIND
        assert w.state["given"][0]["why"] == "asks"                           # what the first one waits for: that ends both
        for one in (first, second):
            w.lead.desk._over(one, State.REFUSED, "the session is not in the list any more")
        w.lead.desk._parts.changed()
        assert (w.state["given"][0]["state"], w.state["given"][0]["why"]) == ("ended", "")
    play(scene, ONE)
