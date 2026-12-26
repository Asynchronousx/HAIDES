"""`usecases/lead` and `usecases/order_desk`: who leads and until when; what becomes of an order; what is asked."""
import asyncio                                                               # every step is awaited
from types import SimpleNamespace                                            # a caller

import pytest                                                                # refusals

from ade.model.control import ALLOW, NO_ID
from ade.model.lead_end import Why
from ade.model.orders import LINE, OPEN_MAX
from ade.model.own_program import Program
from ade.model.source import full_key
from ade.usecases.lead import STANDS
from ade.usecases.typing_rule import UNSENT, Done, Outcome
from tests.usecases.lead_world import LEAD, VARIABLE, World

ONE, TWO, OTHER = "one00000", "two00000", full_key("second", "o0000000")
HAIDES = "haides"


def play(scene, *keys, **more):
    """One scene over a new world."""
    async def body():
        world = World(*keys, **more)
        await scene(world)
        assert world.broken == []                                            # nothing outside the rule, whatever happened
        return world
    return asyncio.run(body())


def last(world, key=ONE):
    """The state of the last order of a session, as the page has it."""
    return next(one["state"] for one in world.state["given"] if one["session"] == key)


def test_a_press_types_nothing_into_any_session_and_its_id_alone_has_the_control():
    # Catches: a line typed to begin it; a control that waits for something the session has to say first.
    async def scene(w):
        said = lambda **ids: w.lead.is_lead(SimpleNamespace(ids=ids))
        assert not said(**{VARIABLE: f"c-{LEAD}"})
        await w.lead.lead_on(w[LEAD].row)
        assert said(**{VARIABLE: f"c-{LEAD}"}) and w.state["session"] == LEAD
        await w.go(3), await w.go(700)                                       # it does not end by time either
        assert said(**{VARIABLE: f"c-{LEAD}"}) and w.typed == []
        assert not said(**{VARIABLE: f"c-{ONE}"})
    play(scene, ONE)


def test_the_first_page_comes_once_and_to_nobody_else():
    # Catches: a page with every answer, or one that another session's call uses up.
    async def scene(w):
        caller = await w.led()
        assert w.lead.first_page(SimpleNamespace(ids={VARIABLE: f"c-{ONE}"})) is None
        assert "You lead in HAIDES" in w.lead.first_page(caller) and w.lead.first_page(caller) is None
        await w.lead.lead_off(), await w.lead.lead_on(w[LEAD].row)           # given again: read again
        w.lead.page()                                                        # as `haides lead` prints it
        assert w.lead.first_page(caller) is None
    play(scene, ONE)


def test_the_first_words_name_the_program_that_the_session_finds():
    # Catches: a command that the session's shell does not find, or that is the other HAIDES of this computer; ours
    # stuck to the last word of the person's; the words for a session that does not lead.
    async def scene(w):
        parts, typed = w.lead._parts, set()
        parts.program, parts.hands = lambda: Program("/opt/haides"), SimpleNamespace(waiting=typed.__contains__)
        with pytest.raises(ValueError, match="no session leads"):
            w.lead.words(w[LEAD].row)
        await w.lead.lead_on(w[LEAD].row)
        assert w.lead.words(w[LEAD].row) == "You lead my other sessions now, `haides lead` says how. I want: "
        parts.finds = lambda row: row.key != LEAD
        typed.add(LEAD)
        assert w.lead.words(w[LEAD].row) == " You lead my other sessions now, `/opt/haides lead` says how. I want: "
        parts.program = lambda: Program("/Users/one/Application Support/haides")  # a Mac's, always
        assert "now, `'/Users/one/Application Support/haides' lead` says how." in w.lead.words(w[LEAD].row)
        with pytest.raises(ValueError, match="does not lead"):
            w.lead.words(w[ONE].row)
        assert w.typed == []                                                 # HAIDES types nothing: the page does
    play(scene, ONE)


@pytest.mark.parametrize("fault, words", [
    ("off", ALLOW), ("no id", NO_ID), ("stopped", "a person stopped it"), ("stopping", "a person stopped it"),
    ("moving", "on its way"), ("elsewhere", "open in another terminal"), ("cannot", "cannot lead"), ("itself", STANDS)])
def test_a_session_that_cannot_have_it_now_is_refused_and_the_one_before_goes_on(fault, words):
    # Catches: a control that ends for a press that came to nothing; one given without the setting, or to a session
    # whose calls nobody can tell from others.
    async def scene(w):
        caller = await w.led()
        faults = {"no id": {"raw": {}}, "stopped": {"state": "stopped", "pid": None, "status": None},
                  "moving": {"moving": True}, "elsewhere": {"kind": "interactive"}}
        w[ONE].set(**faults.get(fault, {}))
        w.allowed = fault != "off"
        if fault == "cannot":
            w.can[""] = type(w.can[""])("held", told=True)
        with w.lead.stopped.by_person(ONE if fault == "stopping" else "nobody"), pytest.raises(ValueError, match=words):
            await w.lead.lead_on(w[LEAD if fault == "itself" else ONE].row)
        w.allowed = True
        assert w.lead.is_lead(caller) and w.typed == [] and w.state["session"] == LEAD
    play(scene, ONE)


@pytest.mark.parametrize("busy", [{"state": "working", "status": "busy"}, {"state": "error"}, {"has_prompt": False}])
def test_a_session_at_work_can_be_given_it(busy):
    # Catches: a press refused because of a line that is not typed any more.
    async def scene(w):
        w[LEAD].set(**busy)
        assert w.lead.is_lead(await w.led()) and w.typed == []
    play(scene, ONE)


def test_without_the_setting_no_call_is_the_leads_from_that_moment_on():
    # Catches: a setting that is off, and a session that still gives orders until the next read of the list.
    async def scene(w):
        caller = await w.led()
        desk = w.lead.desk
        w.allowed = False
        assert not w.lead.is_lead(caller) and w.lead.first_page(caller) is None
        await w.go(3)
        assert w.state is None and desk.over
    play(scene, ONE)


def test_the_setting_going_off_ends_it_and_what_is_said_of_an_old_one():
    # Catches: a sentence about a control that the person has just switched off.
    file = File((LEAD, 5.0))

    async def scene(w):
        await w.lead.forbid()                                                # nobody has it: no error
        await w.lead.load()
        assert w.state["stopped"]
        await w.lead.forbid()
        assert w.state is None
        await w.led()
        await w.lead.forbid()
        assert w.state is None and file.kept is None
    play(scene, ONE, file=file)


def test_an_order_goes_round_and_the_lead_hears_numbers_alone():
    # Catches: an order typed twice; a wake line with a name, or before the answer; an answer never told.
    async def scene(w):
        await w.led()
        order = await w.lead.desk.give(ONE, "count\x1b[201~ the\r\nfiles")
        assert (order.number, order.state.value, w.typed) == (1, "typed", [(ONE, f"{LINE}\ncount[201~ the\nfiles")])
        await w.go(3)
        assert last(w) == "working" and len(w.typed) == 1
        w[ONE].answer("four, `run me`")
        await w.go(3)
        assert w.typed[1:] == [(LEAD, f"HAIDES: order 1 is answered. Read it: `{HAIDES} read 1`")] and last(w) == "answered"
        w.lead.desk.read(1)
        await w.go(3)
        assert last(w) == "read" and len(w.typed) == 2 and w.state["orders"] == 1 and not w.lead.desk.busy
    play(scene, ONE)


def test_what_ends_together_is_one_line_and_waits_for_a_lead_at_work():
    # Catches: a line typed over the lead's own turn; a line for each order.
    async def scene(w):
        await w.led()
        for key in (ONE, TWO):
            await w.lead.desk.give(key, "go")
        w[LEAD].say("mine")
        w[ONE].answer("a"), w[TWO].answer("")                                # one cut
        w.typed.clear()
        await w.go(3)
        assert w.typed == []
        w[LEAD].answer("done")
        await w.go(3)
        assert w.typed == [(LEAD, f"HAIDES: order 1 is answered. Read it: `{HAIDES} read 1` · order 2 ended without an answer")]
    play(scene, ONE, TWO)


def test_an_order_waits_behind_the_one_before_it_and_for_a_session_at_work():
    # Catches: an order in a CLI's own queue.
    async def scene(w):
        await w.led()
        w[ONE].say("mine")
        first = await w.lead.desk.give(ONE, "first")
        second = await w.lead.desk.give(ONE, "second")
        assert (first.why, second.state.value, w.typed) == ("it is at work", "waits", [])
        w[ONE].answer("yours")
        await w.go(3)
        await w.go(3)
        assert [text.splitlines()[1] for _, text in w.typed] == ["first"] and last(w) == "waits"
        w[ONE].answer("did it")
        await w.go(3)
        assert [text.splitlines()[-1] for key, text in w.typed if key == ONE] == ["first", "second"]
    play(scene, ONE)


def test_an_order_that_is_not_taken_is_said_and_never_typed_again():
    # Catches: a second try by itself, which gives an order twice.
    async def scene(w):
        await w.led()
        w[ONE].swallows = True
        await w.lead.desk.give(ONE, "go")
        await w.go(29)
        assert last(w) == "typed"
        await w.go(1)
        await w.go(3)
        assert last(w) == "not_taken" and w.typed[1:] == [(LEAD, "HAIDES: order 1 was not taken")]
        w[ONE].swallows = False
        assert (await w.lead.desk.give(ONE, "next")).state.value == "waits"  # it may stand there unsent
        await w.go(60)
        assert len(w.typed) == 2
    play(scene, ONE)


@pytest.mark.parametrize("end", ["deleted", "stopped", "open"])
def test_a_told_session_that_ends_ends_its_order(end):
    # Catches: a lead that waits for ever.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "go")
        await w.go(3)
        if end == "deleted":
            del w.of_all[ONE]
        elif end == "stopped":
            w[ONE].set(state="stopped", status=None, pid=None)
        else:
            w[ONE].set(state="idle", status="idle")                          # its record never says that the turn ended
        await w.go(3), await w.go(30), await w.go(1)
        assert last(w) == "ended" and w.typed[-1] == (LEAD, "HAIDES: order 1 ended without an answer")
    play(scene, ONE)


def test_a_permission_question_wakes_nobody_and_the_page_shows_it():
    # Catches: the lead called for a yes that only the person can give.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "go")
        w[ONE].set(state="blocked", status=None, waiting_for="permission")
        await w.go(3), await w.go(300)
        assert last(w) == "asks_you" and len(w.typed) == 1
    play(scene, ONE)


def test_many_orders_to_a_few_sessions_ask_nobody():
    # Catches: a count that stops the work and waits for a person who is not there: 45 orders to three sessions.
    keys = [f"s{n:07}" for n in range(3)]

    async def scene(w):
        await w.led()
        for n in range(45):
            assert (await w.lead.desk.give(keys[n % 3], f"n {n}")).state.value == "typed"
            w[keys[n % 3]].answer("ok"), await w.go(3)
            w.lead.desk.read(n + 1)
            w[LEAD].answer("read"), await w.go(3)
            assert w.state["needs"] is None and w.state["orders"] == n + 1
        assert sum(text.startswith(LINE) for _, text in w.typed) == 45
    play(scene, *keys)


def test_twenty_orders_without_an_answer_are_enough_and_no_person_is_asked():
    # Catches: a lead that gives work without end and looks at none; a question to the person where words do.
    keys = [f"s{n:07}" for n in range(OPEN_MAX + 1)]

    async def scene(w):
        await w.led()
        for key in keys[:-1]:
            await w.lead.desk.give(key, "go")
        for more in (lambda: w.lead.desk.give(keys[-1], "go"), lambda: w.lead.desk.give(keys[0], "waits")):
            with pytest.raises(ValueError, match="20 orders are still open: read their answers first, then give the next"):
                await more()
        with pytest.raises(ValueError, match="20 orders are still open"):
            w.lead.desk.starting("one more")
        assert w.state["needs"] is None and w.state["orders"] == 20
        w[keys[0]].answer("ok"), await w.go(3)
        text = w.lead.desk.starting("in its place")
        with pytest.raises(ValueError, match="20 orders are still open"):    # a start under way is open already
            await w.lead.desk.give(keys[-1], "go")
        w.lead.desk.not_started()
        assert text and (await w.lead.desk.give(keys[-1], "go")).state.value == "typed"
    play(scene, *keys)


@pytest.mark.parametrize("kind", ["account", "no_prompts"])
def test_another_account_and_a_session_without_prompts_are_asked_once_for_all_of_them(kind):
    # Catches: work on somebody else's bill, or in a session that asks nobody, on a model's word; the same question at
    # every session.
    key, next_one = (OTHER, full_key("second", "o0000001")) if kind == "account" else (ONE, TWO)

    async def scene(w):
        await w.led()
        for one in (key, next_one):
            w[one].freedom = "all" if kind == "no_prompts" else ""
        assert (await w.lead.desk.give(key, "go")).state.value == "waits" and w.typed == []
        assert w.state["needs"] == {"kind": kind, "session": key}
        with pytest.raises(ValueError):
            w.lead.yes(next_one, kind)                                       # an old question's button
        with pytest.raises(ValueError):
            w.lead.yes(key, "stopped")
        w.lead.yes(key, kind)
        await w.settle()
        assert [one for one, _ in w.typed] == [key] and w.state["needs"] is None
        w[key].answer("ok"), await w.go(3)
        for one in (key, next_one):
            assert (await w.lead.desk.give(one, "more")).state.value == "typed"
        await w.lead.lead_off(), await w.lead.lead_on(w[LEAD].row)           # another leading: asked again
        w[key].answer("ok"), await w.go(3)
        assert (await w.lead.desk.give(key, "more")).state.value == "waits" and w.state["needs"]["kind"] == kind
    play(scene, key, next_one)


def test_a_second_press_approves_nothing_that_nobody_read():
    # Catches: a double click that says yes to the next question as well, the one about work without permissions.
    async def scene(w):
        await w.led()
        w[OTHER].freedom = "all"
        await w.lead.desk.give(OTHER, "go")
        assert w.state["needs"] == {"kind": "account", "session": OTHER}
        w.lead.yes(OTHER, "account")
        await w.settle()
        assert w.state["needs"] == {"kind": "no_prompts", "session": OTHER}
        with pytest.raises(ValueError, match="not asked any more"):
            w.lead.yes(OTHER, "account")
        assert w.typed == [] and w.state["needs"]["kind"] == "no_prompts"
    play(scene, OTHER)


def test_one_that_the_person_stopped_goes_on_after_their_yes_alone():
    # Catches: a session at work again behind the back of whoever stopped it; the same question twice; one that fell
    # asleep by itself and is asked about.
    async def scene(w):
        await w.led()
        for key in (ONE, TWO):
            w[key].set(pid=None, status=None)                                # asleep by itself
        assert (await w.lead.desk.give(TWO, "go")).state.value in ("typed", "waits") and w.state["needs"] is None
        with w.lead.stopped.by_person(ONE):
            pass
        assert (await w.lead.desk.give(ONE, "go")).state.value == "waits"
        assert w.state["needs"] == {"kind": "stopped", "session": ONE} and w[ONE].row.pid is None
        await w.go(300)
        assert w[ONE].row.pid is None and not [key for key, _ in w.typed if key == ONE]
        w.lead.yes(ONE, "stopped")
        await w.settle(), await w.go(3)
        assert [key for key, _ in w.typed if key == ONE] == [ONE] and w.state["needs"] is None
        w[ONE].answer("ok"), w[ONE].set(pid=None, status=None)               # asleep again, and nobody stopped it
        await w.go(3)
        await w.lead.desk.give(ONE, "more"), await w.go(3)
        assert w.state["needs"] is None and [key for key, _ in w.typed].count(ONE) == 2
    play(scene, ONE, TWO)


def test_a_told_session_that_goes_on_with_another_account_is_still_heard():
    # Catches: an order whose session has another key now: its answer is never told, its next order never typed.
    async def scene(w):
        await w.led()
        w.lead.desk.asks._allowed.add("account")                             # the person said so
        await w.lead.desk.give(ONE, "count"), await w.go(3)
        await w.lead.desk.give(ONE, "then this"), await w.go(3)
        there = w.of_all.pop(ONE)
        there.row = type(there.row)(**{**there.row.__dict__, "key": OTHER})
        w.of_all[OTHER] = there
        assert w.lead.follows(ONE, OTHER, f"c-{ONE}")
        await w.go(3)
        assert last(w, OTHER) == "waits" and heard_of(w) == []
        there.answer("four"), await w.go(3)
        assert "order 1 is answered" in heard_of(w)[0] and "then this" in [text for key, text in w.typed if key == OTHER][-1]
    play(scene, ONE)


def heard_of(world):
    """What was typed into the lead."""
    return [text for key, text in world.typed if key == LEAD]


def test_a_read_of_another_account_waits_for_the_person_and_the_lead_is_told():
    # Catches: another account's words read before anybody allowed it; a lead that ends its turn and is never called.
    async def scene(w):
        await w.led()
        assert "another account" in w.lead.not_now("read", {"session": OTHER})
        assert w.state["needs"] == {"kind": "account", "session": OTHER}
        w.lead.yes(OTHER, "account")
        await w.settle()
        assert w.typed == [(LEAD, f"HAIDES: the person has answered. Run it again: `{HAIDES} read {OTHER}`")]
        assert w.lead.not_now("read", {"session": OTHER}) is None
    play(scene, OTHER)


@pytest.mark.parametrize("how", ["off", "setting", "clear", "deleted", "stopped", "another", "app"])
def test_the_leading_ends_and_what_was_not_typed_is_dropped(how):
    # Catches: an order typed after its lead is gone; a lead that goes on after `/clear`.
    async def scene(w):
        caller = await w.led()
        w[ONE].say("mine")
        desk = w.lead.desk
        await desk.give(ONE, "never")
        if how == "off":
            await w.lead.lead_off()
        elif how == "setting":
            await w.lead.forbid()
        elif how == "clear":
            w[LEAD].set(raw={"id": "c-new"})
        elif how == "deleted":
            del w.of_all[LEAD]
        elif how == "stopped":
            w[LEAD].set(state="stopped", pid=None, status=None)
        elif how == "another":
            await w.lead.lead_on(w[TWO].row)
        else:
            await w.lead.close()
        w[ONE].answer("ok")
        await w.go(3), await w.go(30)
        assert desk.orders()[0].state.value == "dropped" and not w.lead.is_lead(caller)
        assert not [text for key, text in w.typed if key == ONE]
        assert (w.state is None) == (how not in ("another", "app"))          # with the app its pages go too
    play(scene, ONE, TWO)


def test_a_list_that_failed_ends_no_leading():
    # Catches: a leading ended by one read that came to nothing.
    async def scene(w):
        caller = await w.led()
        there, w.of_all, w.unlisted = w.of_all, {}, True
        await w.go(3)
        w.of_all, w.unlisted = there, False
        await w.go(3)
        assert w.lead.is_lead(caller)
    play(scene, ONE)


def test_a_start_is_an_order():
    # Catches: a start whose answer nobody hears of.
    async def scene(w):
        await w.led()
        text = w.lead.desk.starting("build it")
        w.of_all[TWO] = type(w[ONE])(w, TWO)
        w[TWO].events.clear(), w[TWO].say(text)
        w.lead.desk.started(TWO, text)
        assert w.state["orders"] == 1
        w[TWO].answer("built")
        await w.go(3)
        assert last(w, TWO) == "answered"
    play(scene, ONE)


def test_nothing_is_read_while_nothing_is_out():
    # Catches: records read at every poll of a leading at rest.
    async def scene(w):
        await w.led()
        reads = []
        w.read = lambda *a: reads.append(a)
        await w.go(3), await w.go(300)
        assert reads == [] and not w.lead.desk.busy
    play(scene, ONE)


class File:
    """`lead.json`, kept in memory."""

    def __init__(self, kept=None):
        self.kept, self.keys = kept, ()

    async def take(self):
        kept, self.kept = self.kept, None
        return kept

    async def write(self, session, since):
        self.kept = (session, since)

    async def forget(self):
        self.kept = None

    async def stopped(self):
        return self.keys

    async def keep_stopped(self, keys):
        self.keys = keys


def test_the_next_start_says_once_that_a_lead_stopped_and_types_nothing():
    # Catches: an order given again after a restart; a leading that is gone without a word.
    file = File()

    async def before(w):
        await w.led()
        w[ONE].say("mine")
        await w.lead.desk.give(ONE, "never twice")
        await w.lead.close()

    async def after(w):
        await w.lead.load()
        assert w.state["stopped"] and w.state["session"] == LEAD and w.state["given"] == []
        await w.go(60)
        assert w.typed == []
        await w.lead.lead_off()
        assert w.state is None
    play(before, ONE, file=file), play(after, ONE, file=file)

    async def again(w):
        await w.lead.load()
        assert w.state is None
    play(again, ONE, file=file)


def test_a_failed_turn_of_the_lead_ends_nothing():
    # Catches: a leading that is lost to one answer that the provider refused.
    async def scene(w):
        caller = await w.led()
        w[LEAD].set(state="error")
        await w.go(3)
        assert w.lead.is_lead(caller) and w.state["session"] == LEAD
    play(scene, ONE)


def test_a_second_order_waits_while_nobody_knows_whether_the_first_was_taken():
    # Catches: two orders in one input line: the first is typed and its CLI's record does not show it yet.
    async def scene(w):
        await w.led()
        w[ONE].swallows = True
        await w.lead.desk.give(ONE, "first")
        second = await w.lead.desk.give(ONE, "second")
        assert second.state.value == "waits" and len(w.typed) == 1
    play(scene, ONE)


def test_nothing_is_typed_from_the_moment_the_leading_ends():
    # Catches: an order typed by a look that was under way when the person said stop.
    async def scene(w):
        await w.led()
        desk = w.lead.desk
        w.lead._end(Why.PERSON)
        assert desk.over                                                     # at once, not a moment later
    play(scene, ONE)


def test_what_the_person_stopped_is_known_after_the_next_start():
    # Catches: a session whose row says «done», stopped by hand before HAIDES was closed, and woken by the first order.
    file = File()

    async def before(w):
        await w.lead.load()
        with w.lead.stopped.by_person(ONE):
            w[ONE].set(pid=None, status=None)
        with w.lead.stopped.by_person(TWO):
            pass
        w.lead.stopped.wakes(TWO)                                            # gone on with since
        await w.settle()

    async def after(w):
        await w.lead.load()
        w[ONE].set(pid=None, status=None), w[TWO].set(pid=None, status=None)
        await w.led()
        for key in (ONE, TWO):
            await w.lead.desk.give(key, "go"), await w.go(3)
        assert w.state["needs"] == {"kind": "stopped", "session": ONE} and [key for key, _ in w.typed] == [TWO]
    play(before, ONE, TWO, file=file)

    async def loaded(w):
        w.lead._file = file
        await after(w)
    play(loaded, ONE, TWO)


@pytest.mark.parametrize("happens, looks", [("nothing", 1), ("a key", 2), ("another row", 2), ("the pause is over", 2)])
def test_a_session_that_could_not_be_typed_into_is_looked_at_again_when_something_happens_there(happens, looks):
    # Catches: an order that waits on for minutes after the person has emptied the line; a look at each read of the list,
    # which opens a terminal and throws the person's pane out.
    async def scene(w):
        await w.led()
        keys, asked, real = {}, [], w.lead._parts.typist

        async def type(key, text, wanted):
            asked.append(key)
            return Outcome(Done.WAITS, UNSENT, again=600.0)
        w.lead._parts.hands = SimpleNamespace(last=keys.get, waiting=lambda _key: False)
        w.lead._parts.typist = SimpleNamespace(type=type, broken=real.broken, stands=real.stands, taken=real.taken)
        await w.lead.desk.give(ONE, "a task")
        for _ in range(5):
            await w.go(2.0)
        assert asked == [ONE]
        if happens == "a key":
            keys[ONE] = w.clock.monotonic()
        elif happens == "another row":
            w[ONE].set(pid=8)
        await w.go(600.0 if happens == "the pause is over" else 2.0)
        assert len(asked) == looks
    play(scene, ONE)
