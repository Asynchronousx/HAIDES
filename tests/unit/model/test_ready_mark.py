"""`model/ready_mark`: a background row whose words went from «working» to «your turn» at a whole read, while it was
not looked at, is marked «ready»; the mark stays while its turn lasts and nobody looks, and goes when it is looked
at, works again, needs the person, ends or leaves the list. A look is the pane's live attach of the selected row with
its terminal reported on screen. Every expected value is written out here, never produced by the code.
"""
import dataclasses                                                           # a row stamped or drawn by hand

import pytest                                                                # tables of cases

from ade.model import ready_mark                                             # under test
from ade.model.claude.entry import row_from_entry                            # a row as read

A, B, C, D = "0000000a", "0000000b", "0000000c", "0000000d"                  # four background rows
WORKING = {"state": "working", "status": "busy"}                             # «working»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
STATES = {"working": WORKING, "your turn": YOUR_TURN,                        # each case by its words
          "needs approval": {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"},
          "asks a question": {"state": "blocked", "status": "waiting", "waitingFor": "input needed"},
          "failed": {"state": "failed"}, "stopped": {"state": "stopped"},
          "interrupted": {"state": "working", "status": "idle"}}           # «at rest»: nothing runs
LIVE = {"kind": "attach", "session": A, "alive": True}                       # the pane: a live attach of A


def row(key: str = A, words: str = "your turn") -> object:
    """A background row in the recorded shape, as read, in the state its `words` name."""
    entry = {"pid": 4242, "id": key, "cwd": "/home/user/project-1", "kind": "background",
             "startedAt": 1794508000000, "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}",
             "name": f"made-up text {key}", **STATES[words]}                 # the case's state
    return row_from_entry(entry)                                             # as read from the list


def interactive() -> object:
    """An interactive row: open in another terminal."""
    return row_from_entry({"pid": 5151, "cwd": "/home/user/project-2", "kind": "interactive",
                           "startedAt": 1794508100000, "sessionId": "00000000-0000-4000-8000-0000000000b1"})


def test_a_turn_that_ends_while_not_looked_at_is_ready_and_one_that_ends_in_sight_is_not():
    # Catches: a finished row left grey when nobody saw it end (the remark of 18 December), or one marked while
    # the person was looking at it.
    before = {A: "working", B: "working"}                                    # both worked at the last whole read
    rows = [row(A), row(B)]                                                  # both ended their turn
    assert ready_mark.after_read(frozenset(), before, rows, None) == {A, B}
    assert ready_mark.after_read(frozenset(), before, rows, A) == {B}        # A in sight: never ready


def test_one_at_rest_is_ready_once_its_conversation_says_that_the_turn_is_over():
    # Catches: a mark by a guess on one stopped with Esc; none for a turn that is over but never listed as done; one
    # that comes back after its person looked; or one that is lost at the word «done».
    quiet, over = row(A, "interrupted"), dataclasses.replace(row(A, "interrupted"), turn_over=True)
    for unsure in (quiet, dataclasses.replace(quiet, turn_over=False)):      # not known; cut short
        assert ready_mark.after_read(frozenset(), {A: "working"}, [unsure], None) == frozenset()
    assert ready_mark.after_read(frozenset(), {A: "working"}, [over], None) == {A}
    assert ready_mark.after_read(frozenset({A}), {A: "at rest"}, [quiet], None) == {A}  # it stays
    assert ready_mark.after_read(frozenset(), {A: "working"}, [over], A) == frozenset()  # in sight
    assert ready_mark.words_of([over], {A: "working"}) == {A: "working"}     # its end is yet to be told
    assert ready_mark.words_of([over], {A: "working"}, frozenset({A})) == {A: "at rest"}  # told, or seen: never again
    assert ready_mark.words_of([over], {A: "your turn"}) == {A: "at rest"}   # it did not work


def test_kept_while_its_turn_lasts_and_cleared_once_looked_at():
    # Catches: a mark lost at the next read while nobody looked, or one kept once the row was looked at.
    kept = ready_mark.after_read(frozenset({A}), {A: "your turn"}, [row(A)], None)  # a later read, nobody looks
    assert kept == {A}
    assert ready_mark.after_read(frozenset({A}), {A: "your turn"}, [row(A)], A) == frozenset()  # looked at a read
    assert ready_mark.after_look(frozenset({A, B}), A) == {B}                # looked at between reads
    assert ready_mark.after_look(frozenset({A, B}), None) == {A, B}          # nobody looks


@pytest.mark.parametrize("words", ["working", "needs approval", "asks a question", "failed", "stopped"])
def test_cleared_when_it_works_again_needs_you_or_ends(words):
    # Catches: a «ready» kept on a row that works again, needs the person (orange outranks) or is no longer running.
    assert ready_mark.after_read(frozenset({A}), {A: "your turn"}, [row(A, words)], None) == frozenset()


def test_cleared_when_it_leaves_the_list():
    # Catches: a mark kept for a row no longer listed (it would come back if a row took its key again).
    assert ready_mark.after_read(frozenset({A, B}), {A: "your turn", B: "your turn"}, [row(B)], None) == {B}


def test_a_question_outranks_and_the_mark_does_not_come_back_when_it_is_answered():
    # Catches: a mark that waits under the orange and shows again once the question is answered (only a next
    # finish marks it again).
    asked = ready_mark.after_read(frozenset({A}), {A: "your turn"}, [row(A, "needs approval")], None)
    calm = ready_mark.after_read(asked, {A: "needs approval"}, [row(A)], None)  # answered, its turn again
    worked = ready_mark.after_read(calm, {A: "your turn"}, [row(A, "working")], None)  # it works
    again = ready_mark.after_read(worked, {A: "working"}, [row(A)], None)    # and ends its turn
    assert (asked, calm, worked, again) == (frozenset(), frozenset(), frozenset(), {A})


def test_nothing_at_the_first_read_and_nothing_for_a_row_that_was_not_working():
    # Catches: every finished row marked at the start (nothing to compare with), or a row new to the list marked.
    assert ready_mark.after_read(frozenset(), None, [row(A)], None) == frozenset()
    assert ready_mark.after_read(frozenset(), {B: "working"}, [row(A)], None) == frozenset()  # A was not listed
    assert ready_mark.after_read(frozenset(), {A: "your turn"}, [row(A)], None) == frozenset()  # already calm


def test_an_interactive_row_is_never_ready():
    # Catches: a session of another terminal marked or stamped (it gives no «finished» either).
    other = interactive()                                                    # open in another terminal
    assert ready_mark.after_read(frozenset({other.key}), {other.key: "working"}, [other], None) == frozenset()
    assert ready_mark.stamped([other], frozenset({other.key})) == (other,)


@pytest.mark.parametrize("pane, on_screen, selected, looked", [
    (LIVE, True, A, A),                                                      # the one look
    (LIVE, False, A, None),                                                  # its terminal out of sight, or a card
    (LIVE, True, B, None),                                                   # the pane is not the selected row's
    ({**LIVE, "alive": False}, True, A, None),                               # the attach ended
    ({**LIVE, "kind": "launch"}, True, A, None),                             # a launch holds the pane
    ({**LIVE, "kind": None}, True, A, None),                                 # a card, no pty
    (LIVE, True, None, None),                                                # nothing selected
])
def test_a_look_is_the_live_attach_of_the_selected_row_on_a_reported_screen(pane, on_screen, selected, looked):
    # Catches: a row taken as looked at with a card in the pane, a hidden window, another row's attach, or a launch.
    assert ready_mark.looked_at(pane, on_screen, selected) == looked


def test_stamped_sets_ready_on_the_marked_listed_rows_only_in_order():
    # Catches: a mark stamped on another row, on a row drawn from the record (asleep), or the order changed.
    drawn = dataclasses.replace(row(B), recorded=True)                       # asleep, drawn from the record
    out = ready_mark.stamped([row(B, "working"), row(A), drawn], frozenset({A, B}))
    assert [(r.key, r.ready) for r in out] == [(B, True), (A, True), (B, False)]  # B marked: listed B stamped
    assert ready_mark.stamped([row(A)], frozenset()) == (row(A),)            # no mark: as given


def test_words_of_are_the_rows_words_by_key():
    # Catches: the comparison fed with another reading of the words than `state_words`.
    assert ready_mark.words_of([row(A, "working"), row(B, "needs approval")]) == {A: "working", B: "needs approval"}


def test_kept_then_restored_gives_back_the_marks_and_the_working_rows():
    # Catches: a kept form that loses a mark, keeps a row that read anything but «working», or is not sorted (an
    # unchanged state that compares unequal to what was written: a write at every read).
    last = {C: "working", B: "your turn", A: "your turn", D: "needs approval"}  # the last whole read's words
    assert ready_mark.kept(frozenset({B, A}), last) == ([A, B], [C])         # sorted; the working row alone
    assert ready_mark.restored([A, B], [C]) == (frozenset({A, B}), {C: "working"})  # the marks; the words back
    assert ready_mark.kept(*ready_mark.restored([A, B], [C])) == ([A, B], [C])  # the round trip
    assert ready_mark.kept(frozenset(), None) == ([], [])                    # no read yet: nothing kept


def test_a_start_marks_a_row_that_finished_while_closed_and_keeps_one_still_ready():
    # Catches: every finished row grey after a start (the remark of 18 December), a row new at this start marked by
    # its first read, or a restored mark given to the row in sight at that read.
    marks, before = ready_mark.restored([A], [B])                            # A ready at the close; B working then
    rows = [row(A), row(B), row(C)]                                          # all three «your turn»; C new
    assert ready_mark.after_read(marks, before, rows, None) == {A, B}        # A still ready; B finished meanwhile
    assert ready_mark.after_read(marks, before, rows, B) == {A}              # B in sight at that read: never ready


@pytest.mark.parametrize("words", ["working", "needs approval", "asks a question", "failed", "stopped"])
def test_a_kept_row_that_works_asks_ended_or_left_has_no_mark_at_the_next_start(words):
    # Catches: a kept mark shown on a row that works again, needs the person (a question outranks), ended or is no
    # longer listed, or a row of another terminal marked from the file.
    marks, before = ready_mark.restored([A, B], [A, B])                      # both kept, a key in both lists
    assert ready_mark.after_read(marks, before, [row(A, words)], None) == frozenset()  # B no longer listed
    other = interactive()                                                    # open in another terminal
    marks, before = ready_mark.restored([other.key], [other.key])            # in the file all the same
    assert ready_mark.after_read(marks, before, [other], None) == frozenset()
