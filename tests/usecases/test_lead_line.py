"""The line that tells the leading session of an answer, a refusal or a yes: it is looked for in its record, typed once
more, and then the person is told."""
import pytest                                                                # cases

from ade.model.lead_row import asked
from ade.model.own_program import Program
from ade.model.source import full_key
from tests.usecases.lead_world import LEAD
from tests.usecases.test_lead import ONE, TWO, play
from tests.usecases.test_lead_faults import heard

OTHER = full_key("second", "o0000000")
ANSWERED = "HAIDES: order 1 is answered. Read it: `haides read 1`"


async def lost(w):
    """Order 1 is answered, and the line that says so is not taken."""
    await w.led()
    await w.lead.desk.give(ONE, "count")
    w[LEAD].swallows = True
    w[ONE].answer("four")
    await w.go(3)
    assert heard(w) == [ANSWERED]


def test_a_line_that_is_lost_is_typed_once_more_and_then_heard():
    # Catches: a leading that stands still for good at an answer that nobody told it.
    async def scene(w):
        await lost(w)
        await w.go(20)
        assert len(heard(w)) == 1
        w[LEAD].swallows = False
        await w.go(11), await w.go(3)
        assert heard(w) == [ANSWERED] * 2
        for _ in range(10):
            await w.go(31)
        assert len(heard(w)) == 2 and w.state["unheard"] == "" and not w.broken
    play(scene, ONE)


@pytest.mark.parametrize("found", [True, False])
def test_the_line_tells_the_whole_path_only_where_the_name_reaches_nothing(found):
    # Catches: a long path in every line that a person reads over their session, though its shell finds the bare name;
    # none in a session begun elsewhere, whose shell does not.
    where = "" if found else ". Where the name haides is not found, it is the program /opt/haides"

    async def scene(w):
        parts = w.lead._parts
        parts.program, parts.finds = lambda: Program("/opt/haides"), lambda _row: found
        await w.led()
        await w.lead.desk.give(ONE, "count")
        w[ONE].answer("four")
        await w.go(3)
        assert heard(w) == [ANSWERED + where]
        w[LEAD].answer("read")                                               # its turn is over: the next line may come
        assert w.lead.not_now("read", {"session": OTHER})
        w.lead.yes(OTHER, "account")
        await w.go(31)
        assert heard(w)[1:] == [f"HAIDES: the person has answered. Run it again: `haides read {OTHER}`" + where]
        assert "the program /opt/haides" in w.lead.page()                    # a command's own words: always
    play(scene, ONE, OTHER)


@pytest.mark.parametrize("then", ["it reads", "the person", "late"])
def test_a_line_that_is_lost_twice_is_said_to_the_person_and_never_typed_again(then):
    # Catches: a third line; a window that says «answered» and no more; words that stay when it has heard.
    async def scene(w):
        await lost(w)
        for _ in range(20):
            await w.go(31)
        assert heard(w) == [ANSWERED] * 2 and w.state["unheard"] == "order 1 is answered"
        assert asked(w.state) == {LEAD: "needs you: open it, order 1 is answered"}  # its row is orange, and counted
        if then == "it reads":
            w.lead.desk.read(1)
        elif then == "the person":
            w[LEAD].say("go on", "yes")
        else:
            w[LEAD].say(ANSWERED, "I read it")
        await w.go(31), await w.go(31)
        assert w.state["unheard"] == "" and len(heard(w)) == 2 and asked(w.state) == {}
    play(scene, ONE)


def test_what_is_new_meanwhile_goes_with_the_second_line():
    # Catches: two lines at once, or a new answer that is lost with the old one.
    async def scene(w):
        await lost(w)
        await w.lead.desk.give(TWO, "count")
        w[TWO].answer("five")
        await w.go(3)
        assert len(heard(w)) == 1
        w[LEAD].swallows = False
        await w.go(31)
        assert heard(w)[1] == "HAIDES: orders 1 and 2 are answered. Read them: `haides read 1`, `haides read 2`"
    play(scene, ONE, TWO)


def test_a_yes_that_is_lost_is_told_again_and_then_said():
    # Catches: a command of the lead's that waits for a word which the person has given.
    async def scene(w):
        await w.led()
        assert w.lead.not_now("read", {"session": OTHER})
        w[LEAD].swallows = True
        w.lead.yes(OTHER, "account")
        for _ in range(9):
            await w.go(31)
        assert heard(w) == [f"HAIDES: the person has answered. Run it again: `haides read {OTHER}`"] * 2
        assert w.state["unheard"] == "you have answered"
    play(scene, OTHER)
