"""«waiting»: a session whose turn is over while what it started runs on (`model.session.waits_on_own`), and every row that
is not one. Claude Code lists it as in the middle of a turn, `working` and `busy`; only its conversation tells
(`Row.turn_over`). Every expected value is written out here, never produced by the code.
"""
import dataclasses                                                           # a row of another state

import pytest                                                                # tables of cases

from ade.model import notify, ready_mark, search, session                    # under test
from ade.model.rest import AT_WORK, goes_on, rest_of, runs_on
from ade.model.row import Row
from ade.model.session import Group, Words

A, B = "0000000a", "0000000b"
HINT = "waiting: its turn is over, and what it started runs on; it goes on by itself once that has ended"
WAITING = (Group.DONE, "waiting", False, "waits", HINT)
WORKING = (Group.WORKING, "working", False, "alive", "working")


def row(key: str = A, **more) -> Row:
    """A session listed at work whose turn is over by itself."""
    given = dict(key=key, kind="background", cwd="/home/user/shop", started_at=1, id=key, session_id=f"c-{key}",
                 name=f"n {key}", pid=7, state="working", status="busy", waiting_for=None, raw={}, has_prompt=None,
                 turn_over=True)
    return Row(**{**given, **more})


def drawn(one: Row) -> tuple:
    """All that a row shows."""
    words = session.state_words(one)
    return session.group_of(one), words.text, words.orange, session.tone_of(one), session.hint_of(one)


@pytest.mark.parametrize("more, shown", [
    ({}, WAITING), ({"turn_over": False}, WAITING), ({"turn_over": None}, WORKING),
    ({"status": "waiting"}, WORKING), ({"status": None}, WORKING), ({"pid": None}, WORKING),  # not that pair
    ({"ready": True}, (Group.DONE, "ready", False, "ready", "ready: it finished and you have not looked at it yet")),
    ({"ready": True, "turn_over": None}, WORKING),
    ({"state": "done"}, (Group.DONE, "your turn", False, "dim", "your turn: it finished")),   # as before
    ({"status": "idle"}, (Group.DONE, "at rest", False, "dim",
                          "at rest: nothing is running (interrupted, just woken, or it goes on by itself later)")),
    ({"state": "blocked", "status": "waiting", "waiting_for": "permission prompt"},
     (Group.NEEDS_YOU, "needs approval", True, "orange", "needs you: a permission prompt is waiting")),
    ({"asks": "needs you: use another account?"},
     (Group.NEEDS_YOU, "needs you: use another account?", True, "orange",
      "needs you: use another account? it leads the others, and goes on once you say yes: open its sign")),
    ({"moving": True}, (Group.DONE, "moving…", False, "moving", "moving to another account: one moment")),
])
def test_what_a_row_shows(more, shown):
    # Catches: «working» for as long as a build runs on; «waiting» in a turn, over a question or beside a row on its way.
    one = row(**more)
    assert drawn(one) == shown
    assert session.drawn_words(one) == ("" if shown[1] in ("your turn", "at rest") else shown[1])


def test_it_may_still_be_stopped_and_is_not_among_those_that_work():
    # Catches: a stop that is not offered though a program runs; «Working» that counts one that waits.
    assert session.actions_for(row()) == ("select", "logs", "stop", "restart", "delete", "hide", "rename")
    works, waits, ready = row(B, turn_over=None), row(), row("0000000c", ready=True)
    assert search.working_rows((works, waits, ready)) == (works, ready)
    assert search.working_rows((works, waits), kept=A) == (works, waits)
    assert search.working_offer((works, waits)) == 1


def test_a_turn_that_ended_is_ready_until_it_is_looked_at_and_then_waits():
    # Catches: an answer that nobody hears of; a mark that comes back at every read after the look; one for a turn that
    # its person cut short.
    works, over, cut = row(turn_over=None), row(), row(turn_over=False)
    then = ready_mark.words_of([works])
    assert then == {A: "working"}
    marks = ready_mark.after_read(frozenset(), then, [over], None)
    assert marks == {A} and ready_mark.after_read(frozenset(), then, [over], A) == frozenset()
    assert ready_mark.after_read(frozenset(), then, [cut], None) == frozenset()
    after = ready_mark.words_of([over], then, marks)
    assert after == {A: "waiting"} and ready_mark.after_read(marks, after, [over], None) == {A}  # it stays
    assert ready_mark.after_read(frozenset(), after, [over], None) == frozenset()  # looked at: none again
    assert ready_mark.after_read(marks, after, [works], None) == frozenset()  # it went on by itself


@pytest.mark.parametrize("over", [True, False])
def test_nothing_is_told_until_all_of_it_has_ended(over):
    # Catches: a sound for an end after which the session goes on, or none for the end of the whole.
    then = {A: Words("working", False)}
    waits, done = row(turn_over=over), row(state="done", status="idle", turn_over=None)
    assert notify.changes(then, [waits], "all") == ()
    then = notify.words_of([waits], then)
    assert then == {A: Words("working", False)}
    assert [kind for kind, _ in notify.changes(then, [done], "all")] == ["finished"]


def test_a_line_may_be_typed_there_and_no_turn_is_under_way():
    # Catches: an order that waits for a program to end; one typed into the middle of a turn.
    waits, works = row(), row(turn_over=None)
    assert (rest_of(waits).now, runs_on(waits), goes_on(waits)) == (True, True, False)
    assert (rest_of(works), runs_on(works), goes_on(works)) == ((False, True, AT_WORK), False, True)
    asks = dataclasses.replace(waits, waiting_for="permission prompt")
    assert not rest_of(asks).now and goes_on(asks)


# One that leads, whose turn is over while an order that it gave has no answer yet (`Row.orders_out`).
LED = (Group.DONE, "waiting", False, "waits",
       "waiting: its turn is over, and HAIDES writes to it when an order that it gave is answered")


def leads(**more) -> Row:
    """One that ended its turn with an order out, as its page tells it to."""
    return row(**{"state": "done", "status": "idle", "turn_over": None, "orders_out": True, **more})


@pytest.mark.parametrize("more, shown", [
    ({}, LED), ({"state": "idle"}, LED), ({"pid": None, "status": None}, LED), ({"state": "working"}, LED),
    ({"orders_out": False}, (Group.DONE, "your turn", False, "dim", "your turn: it finished")),
    ({"ready": True}, (Group.DONE, "ready", False, "ready", "ready: it finished and you have not looked at it yet")),
    ({"state": "working", "status": "busy"}, WORKING), ({"state": "working", "status": "busy", "turn_over": True}, WAITING),
    ({"state": "blocked"}, (Group.NEEDS_YOU, "needs you", True, "orange", "needs you: it stopped and waits for you")),
    ({"state": "blocked", "waiting_for": "input needed"},
     (Group.NEEDS_YOU, "asks a question", True, "orange", "needs you: it asks a question")),
    ({"state": "error"}, (Group.ENDED, "stopped on an error", False, "dim", "stopped on an error: its terminal says which")),
])
def test_one_that_leads_waits_while_an_order_of_its_is_out(more, shown):
    # Catches: a lead that looks asleep while its sessions work, or one that asks its person and only «waits».
    assert drawn(leads(**more)) == shown


def test_the_end_of_its_turn_is_told_once_no_order_is_out():
    # Catches: a person called at each turn of a lead that goes on by itself; an answer that nobody marks; an order's
    # answer that is not typed because the row says «waiting»; a last end that is never told.
    works, over = leads(state="working", status="busy"), leads()
    before = notify.words_of([works])
    assert notify.changes(before, [over], "all") == ()
    waits = notify.words_of([over], before)
    assert notify.changes(waits, [leads(orders_out=False)], "all") == ()     # the answer is in: HAIDES wakes it
    again = notify.words_of([leads(state="working", status="busy", orders_out=False)], waits)
    assert [kind for kind, _ in notify.changes(again, [leads(orders_out=False)], "all")] == ["finished"]
    then = ready_mark.words_of([works])
    assert ready_mark.after_read(frozenset(), then, [over], None) == {A}     # «ready» until it is looked at
    assert ready_mark.after_read(frozenset(), then, [over], A) == frozenset()
    assert rest_of(over).now and rest_of(leads(state="working")).now and not goes_on(over)
    assert session.turn_ended(over) and not session.turn_ended(leads(asks="needs you: use another account?"))
