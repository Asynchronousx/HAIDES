"""What goes wrong around an order: its session is stopped by the person, asks for a minute, its list or its record cannot
be read. No order is lost by it, none is given twice, and the others go on."""
from dataclasses import replace                                              # a record without its beginning

import pytest                                                                # cases

from ade.model.orders import UNREADABLE
from ade.model.turns import Turn
from tests.usecases.lead_world import LEAD
from tests.usecases.test_lead import ONE, TWO, last, play

READ = "haides read"


def heard(world):
    """What was typed into the lead."""
    return [text for key, text in world.typed if key == LEAD]


@pytest.mark.parametrize("when", ["before", "at the last look"])
def test_an_order_that_waits_wakes_nobody_whom_the_person_stops(when):
    # Catches: a session that is stopped, and works again a moment later because an order waited for it.
    async def scene(w):
        await w.led()
        w[ONE].say("mine")
        await w.lead.desk.give(ONE, "go")
        if when == "before":
            with w.lead.stopped.by_person(ONE):
                w[ONE].answer("")                                            # its row says «done», as after any turn
                w[ONE].set(state="done", status=None, pid=None)
                await w.go(3)
        else:
            async def crossed(_key=""):
                if w[ONE].row.pid is not None:
                    with w.lead.stopped.by_person(ONE):
                        w[ONE].set(status=None, pid=None)
            w[ONE].answer("yours")
            w.poll_once = crossed
        await w.go(3), await w.go(30)
        order, = w.lead.desk.orders()
        assert order.state.value == "waits" and w.state["needs"] == {"kind": "stopped", "session": ONE}
        assert not [key for key, _ in w.typed if key == ONE] and w[ONE].row.pid is None
        assert heard(w) == []
    play(scene, ONE)


def test_a_stop_that_fails_marks_nobody():
    # Catches: a session that runs on and never gets an order again.
    async def scene(w):
        await w.led()
        with pytest.raises(RuntimeError):
            with w.lead.stopped.by_person(ONE):
                raise RuntimeError("it said no")
        assert ONE not in w.lead.stopped and (await w.lead.desk.give(ONE, "go")).state.value == "typed"
    play(scene, ONE)


def test_a_lead_that_the_person_stops_leads_no_more_and_is_not_woken():
    # Catches: a stopped lead whose row says «done», woken by the line that an order is answered.
    async def scene(w):
        caller = await w.led()
        await w.lead.desk.give(ONE, "go")
        with w.lead.stopped.by_person(LEAD):
            w[LEAD].set(pid=None, status=None)
        w[ONE].answer("done")
        await w.go(3), await w.go(30)
        assert not w.lead.is_lead(caller) and heard(w) == [] and w.state is None
        w[LEAD].set(pid=7, status="idle")
        await w.lead.lead_on(w[LEAD].row)                                    # the person's own word
        w[LEAD].answer("ok")
        w[LEAD].set(pid=None, status=None)                                   # asleep by itself
        await w.go(3)
        assert w.state["session"] == LEAD
    play(scene, ONE)


def test_a_list_that_failed_ends_no_order():
    # Catches: every order told as ended, and what waits as refused, for one read that came to nothing.
    async def scene(w):
        await w.led()
        desk = w.lead.desk
        await desk.give(ONE, "long work")
        w[TWO].say("mine")
        await desk.give(TWO, "waits")
        await w.go(1)
        there, w.of_all, w.unlisted = w.of_all, {}, True
        await w.go(5), await w.go(40)
        assert [one.state.value for one in desk.orders()] == ["working", "waits"]
        w.of_all, w.unlisted = there, False
        w[ONE].answer("finished"), w[TWO].answer("free")
        await w.go(5), await w.go(5)
        assert [one.state.value for one in desk.orders()] == ["answered", "working"]
        assert heard(w) == [f"HAIDES: order 1 is answered. Read it: `{READ} 1`"]
    play(scene, ONE, TWO)


@pytest.mark.parametrize("how", ["no record", "too long"])
def test_a_record_that_cannot_be_read_ends_its_own_order_and_stops_nobody_else(how):
    # Catches: a turn too long for the reader, after which no order of any session is followed or given.
    async def scene(w):
        await w.led()
        desk, real = w.lead.desk, w.read
        await desk.give(ONE, "long"), await w.go(40)

        async def none(key, mark):
            found = await real(key, mark)
            if key != ONE:
                return found
            return None if how == "no record" else replace(found, turns=(Turn(words="done", open=False),))  # its prompt
        w.read = none
        w[ONE].answer("done")
        assert (await desk.give(TWO, "other")).state.value == "typed"
        await w.go(3)
        assert last(w) == "working"                                          # it may be a read that failed once
        await w.go(30)
        order = desk.orders()[0]
        assert (order.state.value, order.why) == ("ended", UNREADABLE) and w.lead.desk.orders()[1].state.value == "working"
        assert heard(w) == [f"HAIDES: order 1 ended, and HAIDES cannot read the answer: run `{READ} 1`"]
    play(scene, ONE, TWO)


def test_a_fault_of_one_order_is_its_own():
    # Catches: a reader that fails in a way nobody thought of, and with it the desk.
    async def scene(w):
        await w.led()
        desk, real = w.lead.desk, w.read

        async def broken(key, mark):
            if key == ONE:
                raise RuntimeError("nobody thought of it")
            return await real(key, mark)
        await desk.give(ONE, "a")
        w.read = broken
        assert (await desk.give(TWO, "b")).state.value == "typed"
        w[TWO].answer("ok")
        await w.go(3)
        assert last(w, TWO) == "answered" and len(heard(w)) == 1
        w.read = real
        w[ONE].answer("ok"), w[LEAD].answer("read")
        await w.go(3)
        assert last(w) == "answered"
    play(scene, ONE, TWO)


def test_a_fault_while_an_order_is_typed_never_types_it_again():
    # Catches: a write that failed half way, tried again behind what stands there.
    async def scene(w):
        await w.led()

        def fails(_keys):
            w.typed.append((ONE, "half"))
            raise OSError("half way")
        w[ONE].type_line = fails
        assert (await w.lead.desk.give(ONE, "a")).state.value == "refused"
        await w.go(60), await w.go(60)
        assert len([key for key, _ in w.typed if key == ONE]) == 1
    play(scene, ONE)


def test_no_time_passes_while_a_session_asks_its_person():
    # Catches: a new session whose person says a minute later that its folder is trusted, told as «not taken» for ever.
    async def scene(w):
        await w.led()
        desk = w.lead.desk
        text = desk.starting("build it")
        w[ONE].set(state="blocked", status="busy", waiting_for="trust")
        desk.started(ONE, text)
        await w.go(31), await w.go(200)
        assert last(w) == "asks_you" and heard(w) == []
        w[ONE].set(waiting_for=None, state="working")
        await w.go(29)
        assert last(w) == "typed"
        w[ONE].say(text), w[ONE].answer("built")
        await w.go(3)
        assert last(w) == "answered"
    play(scene, ONE)


def test_a_prompt_that_comes_late_counts_and_the_lead_is_told():
    # Catches: work that is done and that nobody hears of; an order that is given again beside it.
    async def scene(w):
        await w.led()
        desk = w.lead.desk
        w[ONE].swallows = True
        text = (await desk.give(ONE, "go")).text
        await w.go(30), await w.go(1)
        assert last(w) == "not_taken" and heard(w) == ["HAIDES: order 1 was not taken"]
        w[LEAD].answer("I wait")
        w[ONE].swallows = False
        w[ONE].say(text)
        await w.go(3)
        assert last(w) == "working"
        w[ONE].answer("done after all")
        await w.go(3)
        assert last(w) == "answered" and heard(w)[1:] == [f"HAIDES: order 1 is answered. Read it: `{READ} 1`"]
        w[LEAD].answer("read")
        assert (await desk.give(ONE, "next")).state.value == "typed"         # nothing of ours stands there
    play(scene, ONE)


@pytest.mark.parametrize("how", ["left", "failed list alone"])
def test_what_the_person_hides_or_deletes_is_gone_whatever_the_list_says(how):
    # Catches: orders that wait for ever for a session that is no more, because one other entry of the list is misshapen
    # at every read.
    async def scene(w):
        await w.led()
        desk = w.lead.desk
        await desk.give(ONE, "a"), await w.go(3)
        w[TWO].say("mine")
        await desk.give(TWO, "b")
        w.unlisted, there = True, {key: w.of_all.pop(key) for key in (ONE, TWO)}
        if how == "left":
            w.lead.left(ONE), w.lead.left(TWO)
            await w.settle()
        await w.go(3)
        assert [one.state.value for one in desk.orders()] == (["ended", "refused"] if how == "left" else ["working", "waits"])
        assert len(heard(w)) == (how == "left")
        w.of_all.update(there)                                               # shown again
        if how == "left":
            w[ONE].answer("ok"), await w.go(0)                               # read again, at work in the list
            assert (await desk.give(ONE, "again")).state.value == "typed"
            w.of_all.pop(ONE)
            await w.go(3)
            assert last(w) == "typed" or last(w) == "working"                # and a list that fails is only that
    play(scene, ONE, TWO)


def test_a_lead_that_the_person_hides_leads_no_more():
    # Catches: the same for the lead itself.
    async def scene(w):
        caller = await w.led()
        w.unlisted = True
        w.of_all.pop(LEAD)
        await w.go(3)
        assert w.lead.is_lead(caller)
        w.lead.left(LEAD)
        await w.settle()
        assert not w.lead.is_lead(caller) and w.state is None
    play(scene, ONE)


def test_a_session_that_the_person_goes_on_with_takes_orders_again():
    # Catches: one that was stopped once and is closed to orders for good, though its person has used it since.
    async def scene(w):
        await w.led()
        with w.lead.stopped.by_person(ONE):
            w[ONE].set(pid=None, status=None)
        assert (await w.lead.desk.give(ONE, "a")).state.value == "waits" and w.state["needs"]["kind"] == "stopped"
        w.lead.stopped.wakes(ONE)                                            # an Enter in its pane (`usecases/hands`)
        await w.go(3)
        assert last(w) in ("typed", "working") and w.state["needs"] is None
    play(scene, ONE)


def test_an_order_whose_session_the_person_stopped_first_is_told_as_that():
    # Catches: «its session cannot be told», and «ended» in the menu, of an order that the person's own stop kept out.
    async def scene(w):
        await w.led()
        w[ONE].say("the person's own")                                       # it is at work: the order waits
        await w.lead.desk.give(ONE, "go")
        with w.lead.stopped.by_person(ONE):
            w[ONE].set(state="stopped", pid=None, status=None)
        await w.go(3)
        assert heard(w) == ["HAIDES: order 1 was not taken: the person stopped its session"]
        assert w.state["given"][0]["state"] == "not_taken" and w.state["needs"] is None
    play(scene, ONE)


@pytest.mark.parametrize("again", ["write the tests", "write the tests, and run them"])
def test_an_order_given_again_after_it_was_not_taken_is_answered_once(again):
    # Catches: «order 1 is answered» with the words of order 2, and a turn of the lead's for nothing.
    async def scene(w):
        await w.led()
        w[ONE].swallows = True
        await w.lead.desk.give(ONE, "write the tests")
        await w.go(31)
        w[ONE].swallows, w.keys[ONE] = False, w.clock.monotonic()            # the person was there: nothing stands there now
        await w.go(6)
        await w.lead.desk.give(ONE, again), await w.go(1)
        w[ONE].answer("written"), w[LEAD].answer("I heard")
        await w.go(3), await w.go(31)
        assert [one.state.value for one in w.lead.desk.orders()] == ["not_taken", "answered"]
        assert len(heard(w)) == 2
        w[ONE].say(w.lead.desk.orders()[0].text, "written twice")            # and the first one shows after all
        await w.go(31), await w.go(31)
        assert [one.state.value for one in w.lead.desk.orders()] == ["answered", "answered"]
    play(scene, ONE)
