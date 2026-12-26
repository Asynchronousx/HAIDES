"""Sessions that end a turn with «I wait», as Claude Code lists them: at work, with a quiet process. The lead hears its news,
a told session gets its next order, and what it says later by itself is told as well."""
import pytest                                                                # cases

from ade.model.source import full_key
from tests.usecases.lead_world import LEAD
from tests.usecases.test_lead import ONE, TWO, last, play
from tests.usecases.test_lead_commands import Calls
from tests.usecases.test_lead_commands import play as called
from tests.usecases.test_lead_faults import heard

OTHER = full_key("second", "o0000000")
WAITS = "I wait for HAIDES"


@pytest.mark.parametrize("news", ["an answer", "go on"])
def test_a_lead_that_says_it_waits_hears_its_news(news):
    # Catches: a leading that stands still at its first answer.
    async def scene(w):
        await w.led()
        w[LEAD].say("go on", WAITS)
        assert (w[LEAD].row.state, w[LEAD].row.status) == ("working", "idle")
        if news == "an answer":
            await w.lead.desk.give(ONE, "count"), await w.go(3)
            w[ONE].answer("four")
        else:
            assert w.lead.not_now("read", {"session": OTHER})
            w.lead.yes(OTHER, "account")
        await w.go(3)
        assert heard(w) == ["HAIDES: order 1 is answered. Read it: `haides read 1`" if news == "an answer" else
                            f"HAIDES: the person has answered. Run it again: `haides read {OTHER}`"]
    play(scene, ONE, OTHER)


def test_a_told_session_that_says_it_waits_gets_its_next_order():
    # Catches: «ready for review, I wait», after which no order reaches it.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "build"), await w.go(3)
        w[ONE].answer("ready for review, I wait")
        await w.go(3)
        assert last(w) == "answered"
        assert (await w.lead.desk.give(ONE, "fix it")).state.value == "typed"
    play(scene, ONE)


def test_a_told_session_that_waits_for_its_own_program_answers_and_gets_its_next_order():
    # Catches: an answer that nobody reads while a build runs on beside it (its list says of it what it said in the
    # turn), and the next order held back for as long.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "build"), await w.go(3)
        w[ONE].runs_on("the build runs, I will report")
        await w.go(3)
        assert last(w) == "answered"
        assert (await w.lead.desk.give(ONE, "and the docs")).state.value == "typed" and not w.broken
    play(scene, ONE)


def test_a_turn_between_two_steps_of_its_own_is_not_over():
    # Catches: an order told as ended while its session waits, in the middle of the turn, for a task of its own.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "build"), await w.go(3)
        w[ONE].set(status="idle")                                            # its record says that the turn is open
        await w.go(31), await w.go(31)
        assert last(w) == "working" and len(w.typed) == 1
    play(scene, ONE)


def test_an_answer_that_goes_on_is_told_again():
    # Catches: «the tests run, I will report», read by the lead, and nobody who wakes it for the report.
    async def scene(w):
        await w.led()
        desk = w.lead.desk

        async def heard_next():
            await w.go(3)
            line = heard(w)[-1]
            if w[LEAD].row.status == "busy":
                w[LEAD].answer(WAITS)
            return line, len(heard(w))
        await desk.give(ONE, "test it"), await w.go(3)
        w[ONE].answer("the tests run, I wait")
        assert await heard_next() == ("HAIDES: order 1 is answered. Read it: `haides read 1`", 1)
        desk.read(1)
        w[ONE].goes_on()
        assert (await heard_next())[1] == 1 and last(w) == "read"            # not before that turn is over
        w[ONE].answer("two fail")
        assert await heard_next() == ("HAIDES: order 1 has more: `haides read 1`", 2) and last(w) == "answered"
        w[ONE].goes_on(), await w.go(3)
        w[ONE].answer("all pass")                                            # though the last one was not read
        assert await heard_next() == ("HAIDES: order 1 has more: `haides read 1`", 3)
        assert (await heard_next())[1] == 3 and w.state["orders"] == 1  # once for each, and no order
        w[ONE].say("the person's own", "yes"), w[ONE].goes_on("for the person")
        await w.go(31)
        assert (await heard_next())[1] == 3
    play(scene, ONE)


def test_what_goes_on_joins_the_other_news_and_stops_at_a_newer_order():
    # Catches: a line for each thing; more of an old order told while a newer one is out.
    async def scene(w):
        await w.led()
        desk = w.lead.desk
        await desk.give(ONE, "a"), await desk.give(TWO, "b"), await w.go(3)
        w[ONE].answer("it runs"), await w.go(3)
        w[ONE].goes_on(), await w.go(3)
        w[ONE].answer("done"), w[TWO].answer("done"), await w.go(3)          # the lead is still at its first news
        w[LEAD].answer(WAITS), await w.go(3)
        assert heard(w)[1:] == ["HAIDES: order 2 is answered. Read it: `haides read 2` · order 1 has more: `haides read 1`"]
        w[LEAD].answer(WAITS)
        assert (await desk.give(ONE, "newer")).state.value == "typed"
        await w.go(3)
        w[ONE].answer("it runs too"), await w.go(3)
        w[LEAD].answer(WAITS), w[ONE].goes_on(), await w.go(3)
        w[ONE].answer("the newer one's"), await w.go(3)
        assert heard(w)[2:] == ["HAIDES: order 3 is answered. Read it: `haides read 3`",
                                "HAIDES: order 3 has more: `haides read 3`"]
    play(scene, ONE, TWO)


def test_a_quick_turn_that_no_list_showed_is_found():
    # Catches: a turn that began and ended between two reads of the list, whose row says the same as before.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "a"), await w.go(3)
        w[ONE].answer("it runs"), await w.go(3)
        w[LEAD].answer(WAITS), w[ONE].goes_on("done")
        await w.go(3), await w.go(30)
        assert heard(w)[1:] == ["HAIDES: order 1 has more: `haides read 1`"]
    play(scene, ONE)


def test_read_gives_the_last_words_of_an_answer_that_went_on():
    # Catches: the lead called for more, and given again what it has read.
    async def scene(call: Calls):
        who, _page = await call.led()
        await call(who, "tell", session=ONE, text="test it")
        call.world[ONE].answer("the tests run"), await call.world.go(3)
        assert "the tests run" in (await call(who, "read", what="1"))["text"]
        call.world[ONE].goes_on("two fail"), await call.world.go(31)
        said = (await call(who, "read", what="1"))["text"].splitlines()
        assert said[0].startswith("The answer of one00000 to order 1") and "by itself" in said[0]
        assert "two fail" in said and "the tests run" not in said
        assert call.world.state["given"][0]["state"] == "read"
    called(scene, ONE)


@pytest.mark.parametrize("looks", [0, 3])
def test_more_that_comes_before_the_lead_heard_of_the_answer_is_one_line(looks):
    # Catches: «has more» of an answer that nobody has told, or twice the same words.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "a"), await w.go(3)
        w[LEAD].say("mine")
        w[ONE].answer("it runs"), await w.go(looks)
        w[ONE].goes_on("done"), await w.go(31)
        w[LEAD].answer(WAITS)
        await w.go(3)
        w[LEAD].answer(WAITS)
        await w.go(31), await w.go(31)
        assert heard(w) == ["HAIDES: order 1 is answered. Read it: `haides read 1`"]
    play(scene, ONE)


def test_more_that_the_first_look_already_saw_is_told_with_the_answer():
    # Catches: «has more» half a minute after an answer whose last words the lead has read.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "a"), await w.go(3)
        w[ONE].answer("it runs"), w[ONE].goes_on("done")
        await w.go(3)
        w[LEAD].answer(WAITS)
        await w.go(31), await w.go(31)
        assert heard(w) == ["HAIDES: order 1 is answered. Read it: `haides read 1`"]
    play(scene, ONE)


def test_what_went_on_before_a_newer_order_is_not_told_after_it():
    # Catches: news of an old order while its session works on the next one.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "a"), await w.go(3)
        w[ONE].answer("it runs"), await w.go(3)
        w[LEAD].answer(WAITS), w[ONE].goes_on("done")
        assert (await w.lead.desk.give(ONE, "b")).state.value == "typed"
        await w.go(31), await w.go(31)
        assert heard(w) == ["HAIDES: order 1 is answered. Read it: `haides read 1`"] and last(w) == "working"
    play(scene, ONE)


def test_a_second_start_where_the_first_one_asks_no_permission_is_asked_first():
    # Catches: a start after start on an account whose sessions ask nobody, as one of Codex with «never», and no question.
    async def scene(w):
        await w.led()
        w[ONE].freedom = "all"
        w[ONE].say("a first task", "done")
        assert w.lead.not_now("start", {}) is None                           # nobody can know it yet
        w.lead.desk.started(ONE, w.lead.desk.starting("a first task"))
        await w.go(3)
        assert "without asking for permission" in w.lead.not_now("start", {})
        w.lead.yes(LEAD, "no_prompts")
        assert w.lead.not_now("start", {}) is None
    play(scene, ONE)
