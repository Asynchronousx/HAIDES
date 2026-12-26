"""`usecases/typing_rule`: the one place that types into a session. Every rule of it, and the faults that would turn a
line of ours into somebody's yes."""
import asyncio                                                               # a look under way
from dataclasses import replace                                              # a CLI that offers one thing more

import pytest                                                                # one test for each case

from ade.adapters.source_port import BEGINNING
from ade.model.orders import keys_of
from ade.model.rest import UNBEGUN
from ade.model.source import HELD, LINE, Capabilities
from ade.model.terminal.program_status import BLOCKED, DONE, ERROR, IDLE, WORKING, Record as Said
from ade.model.turns import Event, Told, record
from ade.usecases.typing_rule import _END, Done, GONE, MENU, MOVED, RECORD, TYPING, UNREAD, UNSENT, UNTOLD, Typist
from tests.fakes.log import FakeLog
from tests.usecases.lead_rig import KEY, TOLD, Rig, answered, asked, row

LINE_ = "HAIDES: a line"


def run(rig: Rig, wanted=lambda _record: None):
    """One line typed by the rule."""
    return asyncio.run(rig.typist.type(KEY, LINE_, wanted))


def test_a_line_is_typed_with_its_enter_in_one_write_into_a_session_at_rest():
    # Catches: a paste and an Enter that something may come between.
    rig = Rig()
    said = run(rig)
    assert (said.done, rig.view.typed, said.mark) == (Done.TYPED, [keys_of(LINE_)], "m1")


@pytest.mark.parametrize("change, why", [
    (dict(state="working", status="busy"), "it is at work"),
    (dict(state="blocked", status=None, waiting_for="permission"), "it asks the person something"),
    (dict(state="open", status=None), "it does not say what it does"),
    (dict(state="idle", status=None), "it has not said yet what it does"),
    (dict(state="done", has_prompt=False), "it has had no prompt yet: a person gives it the first one")])
def test_a_session_that_is_not_at_rest_gets_nothing_and_the_line_waits(change, why):
    # Catches: a line typed into a question, over work, or into a program that says nothing.
    rig = Rig(rows=[row(**change)])
    said = run(rig)
    assert (said.done, said.why, rig.view.typed, rig.unseen.opened) == (Done.WAITS, why, [], 0)


@pytest.mark.parametrize("change", [dict(state="stopped"), dict(state="failed"), dict(state="error"),
                                    dict(kind="interactive"), dict(recorded=True)])
def test_a_session_that_only_a_person_wakes_is_refused(change):
    # Catches: a session that the person stopped, or has open in another terminal, woken by a line of ours.
    rig = Rig(rows=[row(**change)])
    assert (run(rig).done, rig.view.typed, rig.view.opened) == (Done.REFUSED, [], 0)


def test_a_session_that_is_not_in_the_list_is_refused():
    # Catches: a hidden or deleted session typed into.
    assert run(Rig(rows=[])).done is Done.REFUSED


def test_a_list_that_could_not_be_read_refuses_nobody():
    # Catches: an order lost to one read that came to nothing, before the terminal is opened or at the last look.
    rig = Rig(rows=[])
    rig.unlisted = True
    assert (run(rig).done, run(rig).why) == (Done.WAITS, UNREAD)
    late = Rig()
    late.during_poll = lambda: (setattr(late, "rows", []), setattr(late, "unlisted", True))
    assert (run(late).done, late.view.typed) == (Done.WAITS, [])


def test_no_terminal_is_opened_for_a_line_that_is_not_wanted():
    # Catches: a session that the person stopped, woken to find out that nothing is to be typed.
    rig = Rig()
    assert (run(rig, lambda _record: "no more").why, rig.view.opened, rig.view.typed) == ("no more", 0, [])


@pytest.mark.parametrize("told, why", [
    (None, RECORD), (asked("x"), RECORD), (answered("x", plain=False), UNTOLD)])
def test_the_record_has_to_say_the_same_as_the_row(told, why):
    # Catches: a question that a CLI does not tell (a plan's box), answered by our Enter.
    rig = Rig(records=[told])
    said = run(rig)
    assert (said.done, said.why, rig.view.typed) == (Done.WAITS, why, [])


def test_nothing_is_typed_where_something_may_ask_without_a_word():
    # Catches: a person's own extension, whose box nobody tells.
    rig = Rig()
    rig.turns.has_untold = True
    assert (run(rig).why, rig.view.typed) == (UNTOLD, [])


@pytest.mark.parametrize("typed, why", [("unsent", UNSENT), ("stirred", MENU)])
def test_words_of_the_persons_and_an_open_menu_stop_it(typed, why):
    # Catches: a person's half sentence sent with our line; the Enter that takes a menu's first entry.
    rig = Rig()
    setattr(rig.view, typed, True)
    assert (run(rig).why, rig.view.typed) == (why, [])


def test_five_seconds_pass_after_the_persons_last_key():
    # Catches: a line that comes between two letters of the person's.
    async def body():
        rig = Rig()
        rig.keys[KEY] = rig.clock.monotonic()
        await rig.clock.advance(4)
        first = await rig.typist.type(KEY, LINE_, lambda _r: None)
        await rig.clock.advance(1)
        return first, await rig.typist.type(KEY, LINE_, lambda _r: None), rig.view.typed
    first, second, typed = asyncio.run(body())
    assert (first.done, first.why, first.again) == (Done.WAITS, TYPING, 1.0)
    assert (second.done, len(typed)) == (Done.TYPED, 1)


@pytest.mark.parametrize("fault", ["row", "word", "key", "unsent", "gone", "wanted"])
def test_what_changes_during_the_last_look_stops_it(fault):
    # Catches: a question that opens between the look and the Enter; a key pressed, a leading ended in that moment.
    rig = Rig()
    wanted = []

    def happens():
        if fault == "row":
            rig.rows = [row(state="blocked", status=None, waiting_for="permission")]
        elif fault == "word":
            rig.view.says("blocked")                                         # its program says it, the list not yet
        elif fault == "key":
            rig.keys[KEY] = rig.clock.monotonic()
        elif fault == "unsent":
            rig.view.unsent = True
        elif fault == "gone":
            rig.rows = []
        else:
            wanted.append("the leading ended")
    rig.during_poll = happens
    said = run(rig, lambda _record: wanted[0] if wanted else None)
    assert said.done is not Done.TYPED and rig.view.typed == []


@pytest.mark.parametrize("change", [dict(state="done", status="busy"),
                                    dict(state="working", status="busy", turn_over=True)])
def test_a_command_that_runs_on_after_the_turn_holds_no_line_back(change):
    # Catches: an order that waits for as long as a server runs, for Claude Code's terminal says «working» until it ends
    # (2.1.358: `state=working`, «1 shell still running»); a turn that begins at the last look not told from that.
    rig, runs = Rig(rows=[row(**change)]), Said(id="", state=WORKING, msg="1 shell still running")
    rig.view.doing = runs
    assert (run(rig).done, rig.view.typed) == (Done.TYPED, [keys_of(LINE_)])
    late = Rig(rows=[row(**change)])
    late.view.doing = runs
    late.during_poll = lambda: late.view.says(WORKING)
    said = run(late)
    assert (said.done, said.why, late.view.typed) == (Done.WAITS, MOVED, [])


def test_a_line_that_was_not_taken_keeps_the_next_one_back_until_a_key_of_the_persons():
    # Catches: two lines sent as one, once the first was swallowed by a box.
    async def body():
        rig = Rig()
        await rig.clock.advance(1)
        rig.typist.stands(KEY)
        first = await rig.typist.type(KEY, LINE_, lambda _r: None)
        await rig.clock.advance(1)
        rig.keys[KEY] = rig.clock.monotonic()
        await rig.clock.advance(6)
        return first.why, (await rig.typist.type(KEY, LINE_, lambda _r: None)).done
    assert asyncio.run(body()) == (UNSENT, Done.TYPED)


def test_two_lines_for_one_session_are_never_typed_at_once():
    # Catches: a wake line and an order that read the same rest.
    async def body():
        rig = Rig()
        rig.during_poll = lambda: None
        both = await asyncio.gather(*(rig.typist.type(KEY, f"HAIDES: {n}", lambda _r: None) for n in (1, 2)))
        return both, rig.overlap
    both, overlap = asyncio.run(body())
    assert [one.done for one in both] == [Done.TYPED] * 2 and overlap == 1


def test_a_terminal_opened_for_the_line_is_waited_for():
    # Catches: keys sent to a program that has not drawn its line yet.
    rig = Rig()
    rig.view.spoken = False
    assert (run(rig).done, rig.view.typed) == (Done.WAITS, [])


# ---- a CLI that shows a session by a line of its own -------------------------------------------------------------------

def shown(**more) -> Rig:
    """Such a CLI's session."""
    return Rig(can=Capabilities(LINE, told=True, leads=True), **more)


def test_such_a_session_gets_its_line_in_a_terminal_nobody_sees_of_the_panes_size():
    # Catches: a pane left drawn at another size, or a line typed into whatever the pane shows by now.
    rig = shown()
    rig.sizes[KEY] = (101, 33)
    assert (run(rig).done, rig.unseen.sizes, rig.view.typed) == (Done.TYPED, [(101, 33)], [keys_of(LINE_)])


@pytest.mark.parametrize("on_line, why", [(True, UNSENT), (None, MENU)])
def test_what_stands_on_its_input_line_stops_it(on_line, why):
    # Catches: a draft written in another terminal; a box that hides the input line.
    rig = shown()
    rig.turns.on_line = on_line
    said = run(rig)
    assert (said.why, rig.view.typed, said.again) == (why, [], 30.0)


def test_a_key_in_another_pane_of_the_same_account_counts_there():
    # Catches: a pane that was led to another session, whose keys nobody can place.
    rig = shown()
    rig.keys["another"] = rig.clock.monotonic()
    assert run(rig).why == TYPING


def test_a_cli_that_cannot_be_told_is_refused():
    # Catches: a line typed where no answer could ever be read.
    assert run(Rig(can=Capabilities(HELD))).done is Done.REFUSED


@pytest.mark.parametrize("steers, given, done", [
    (1, ["and src/app.py too"], Done.TYPED), (1, ["and the tests"], Done.WAITS),  # another line, sent before it
    (2, ["and src/app.py too"], Done.WAITS), (2, ["a/b", "plain", "c/d"], Done.TYPED), (1, [], Done.WAITS),
    (0, ["a/b"], Done.WAITS), (-1, ["a/b"], Done.WAITS), (1, ["HAIDES: a/b"], Done.WAITS)])
def test_a_line_that_stands_in_the_record_left_no_menu_open(steers, given, done):
    # Catches: a path in an ordinary line that closes the session to every order; words that a menu's Enter left there,
    # taken for sent because of a line before them.
    turn = [Event(Told.PROMPT, "look at a/b"), *(Event(Told.PROMPT, one) for one in given), Event(Told.WORDS, "ok"),
            Event(Told.ENDED)]
    rig = Rig(records=[record(turn, "m1")])
    rig.view.stirred, rig.view.steers = True, steers
    assert run(rig).done is done


@pytest.mark.parametrize("case, done", [
    ("sent", Done.TYPED), ("a menu", Done.WAITS), ("another turn", Done.WAITS), ("at rest", Done.WAITS)])
def test_a_line_that_became_a_turn_of_its_own_left_no_menu_open(case, done):
    # Catches: the same in a CLI whose record begins a turn with such a line: it is known by what stood there at Enter.
    first = [Event(Told.PROMPT, "look at a/b")]
    ended = [Event(Told.WORDS, "ok"), Event(Told.ENDED)]
    later = [Event(Told.PROMPT, "and src/app.py too", fresh=True), *ended]

    async def body():
        rig = Rig(records=[record(first + (ended if case == "at rest" else []), "m1")])
        rig.view.stirred, rig.view.steers = True, 1
        rig.typist.entered(KEY)
        for _ in range(9):
            await asyncio.sleep(0)
        rig.turns.given = [record(first + ended + ([] if case == "a menu" else later), "m2")]
        if case == "another turn":
            rig.view.works += 1
        return (await rig.typist.type(KEY, LINE_, lambda _record: None)).done
    assert asyncio.run(body()) is done


@pytest.mark.parametrize("state, can", [
    ("blocked", Capabilities(LINE, told=True)), ("idle", TOLD), ("idle", replace(TOLD, asks_nobody=True))])
def test_a_session_that_has_had_no_prompt_yet_takes_a_line_as_its_first(state, can):
    # Catches: an order that waits for good for a session that a newcomer began empty.
    rig = Rig(rows=[row(state=state, has_prompt=False)], records=[None], can=can)
    seen = []
    said = run(rig, lambda found: seen.append(found.unasked))
    assert (said.done, said.mark, len(rig.view.typed)) == (Done.TYPED, BEGINNING, 1)
    assert set(seen) == {can.asks_nobody}                                    # one that asks nobody is asked for first
    rig = Rig(rows=[row(state=state, has_prompt=False)], records=[None], can=can)
    rig.turns.plainly = False                                                # its mode decides, and nothing tells it yet
    assert (run(rig).done, run(rig).why, rig.view.typed) == (Done.WAITS, UNBEGUN, [])


# ---- a look that costs a terminal, and an Enter of its own --------------------------------------------------------------

def test_after_a_look_in_vain_the_next_is_twice_as_far_off_until_the_person_presses_a_key():
    # Catches: a menu left open in a session, and its pane thrown out every thirty seconds for ever.
    rig = shown()
    rig.turns.on_line = None
    assert [run(rig).again for _ in range(6)] == [30.0, 60.0, 120.0, 240.0, 480.0, 600.0]
    rig.keys[KEY] = rig.clock.monotonic() - 60
    assert [run(rig).again for _ in range(2)] == [30.0, 60.0]
    rig.turns.on_line = False
    assert run(rig).done is Done.TYPED
    rig.turns.on_line = True
    assert run(rig).again == 30.0


@pytest.mark.parametrize("ago, opened", [(60, 0), (599, 0), (601, 1)])
def test_where_words_surely_stand_no_terminal_is_opened_for_a_while(ago, opened):
    # Catches: a person thrown out of the pane in the middle of a sentence; words that were sent from another program's
    # terminal, and an order that waits for ever.
    rig = shown()
    rig.typist = Typist(rig, rig, rig.unseen, rig.clock, FakeLog(), rig.last_key, lambda _key: (80, 24), lambda key: key == KEY)
    rig.keys[KEY] = rig.clock.monotonic() - ago
    said = run(rig)
    assert (rig.unseen.opened, said.done) == (opened, Done.TYPED if opened else Done.WAITS)


def in_two(rig, meanwhile=lambda _rig: None):
    """A line on Windows: `meanwhile` happens between its text and its Enter; what was written before that, and in all."""
    rig.log = FakeLog()
    rig.typist = Typist(rig, rig, rig.unseen, rig.clock, rig.log, rig.last_key, lambda _key: (80, 24), enter_s=0.5)

    async def body():
        task = asyncio.create_task(rig.typist.type(KEY, LINE_, lambda _record: None))
        for _ in range(20):
            await asyncio.sleep(0)
        first = list(rig.view.typed)
        meanwhile(rig)
        await rig.clock.advance(1.0)
        return (await asyncio.wait_for(task, 2)).done, first, list(rig.view.typed)
    return asyncio.run(body())


@pytest.mark.parametrize("which, rest", [(Rig, [_END, "\r"]), (shown, ["\r"])])
def test_on_windows_the_enter_comes_after_the_text(which, rest):
    # Catches: Codex there, which takes an Enter right behind a text for a line's end in it, and one behind a long text
    # that it is still reading: the order stood unsent. A key that is no letter ends the text for it, whatever its length.
    text = keys_of(LINE_)[:-1]
    assert in_two(which()) == (Done.TYPED, [text], [text, *rest])


@pytest.mark.parametrize("change", [
    lambda rig: rig.keys.__setitem__(KEY, rig.clock.monotonic()),            # the person pressed a key there
    lambda rig: rig.rows.__setitem__(0, row(state="blocked", waiting_for="a question")),  # it asks something
    lambda rig: rig.view.says(WORKING),                                      # its program says that a turn has begun
    lambda rig: setattr(rig, "during_poll", lambda: rig.rows.__setitem__(0, row(status="waiting", waiting_for="yes?"))),
    lambda rig: rig.turns.given.__setitem__(0, asked("a prompt of its own")),  # so does its record
    lambda rig: rig.rows.clear()])                                           # it is gone
def test_no_enter_goes_where_something_happened_after_the_text(change):
    # Catches: an Enter that answers a question, or sends what the person has begun to write.
    text = keys_of(LINE_)[:-1]
    assert in_two(Rig(), change) == (Done.TYPED, [text], [text])


@pytest.mark.parametrize("was, now", [
    (Said("", DONE), Said("", IDLE)), (Said("", ERROR), Said("", IDLE)),     # its result is seen: a key was pressed
    (Said("", DONE), Said("", IDLE, title="count the files")),               # its title is found late
    (Said("", IDLE), Said("", IDLE, title="count the files"))])
def test_what_the_text_itself_changes_holds_no_enter_back(was, now):
    # Catches: Codex on Windows, whose «done» is «idle» from the first letter of ours on: no order went, 3 of 3.
    rig, text = Rig(), keys_of(LINE_)[:-1]
    rig.view.doing = was
    assert in_two(rig, lambda rig: setattr(rig.view, "doing", now)) == (Done.TYPED, [text], [text, _END, "\r"])
    assert rig.log.events == [("line.typed", {"session": KEY, "count": len(LINE_)})]


@pytest.mark.parametrize("was, now", [
    (DONE, WORKING), (DONE, BLOCKED), (IDLE, BLOCKED), (IDLE, DONE), (ERROR, DONE), (DONE, ERROR)])
def test_any_other_change_of_what_its_program_says_holds_it_back(was, now):
    # Catches: an Enter into a turn that began meanwhile, or into what a turn that is over by now has asked.
    rig, text = Rig(), keys_of(LINE_)[:-1]
    rig.view.says(was)
    assert in_two(rig, lambda rig: rig.view.says(now)) == (Done.TYPED, [text], [text])
    assert rig.log.events == [("line.unsent", {"session": KEY, "count": len(LINE_), "reason": MOVED})]


@pytest.mark.parametrize("change, why", [
    (lambda rig: rig.keys.__setitem__(KEY, rig.clock.monotonic()), TYPING),
    (lambda rig: rig.rows.__setitem__(0, row(state="blocked", waiting_for="a question")), "it asks the person something"),
    (lambda rig: rig.turns.given.__setitem__(0, asked("a prompt of its own")), RECORD),
    (lambda rig: rig.rows.clear(), GONE)])
def test_the_log_says_that_a_line_stands_unsent_and_why(change, why):
    # Catches: a log that calls typed what was never sent, so that a report from another PC cannot tell the two apart.
    rig = Rig()
    in_two(rig, change)
    assert rig.log.events == [("line.unsent", {"session": KEY, "count": len(LINE_), "reason": why})]


def test_what_happens_between_the_last_two_keys_holds_the_enter_back_too():
    # Catches: an Enter that relies on a look that was made before another key.
    rig, text = Rig(), keys_of(LINE_)[:-1]
    write = rig.view.type_line
    rig.view.type_line = lambda keys: (write(keys), keys == _END and rig.view.says(BLOCKED))
    assert in_two(rig) == (Done.TYPED, [text], [text, _END])
