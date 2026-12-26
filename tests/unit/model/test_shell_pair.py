"""The rules of a session's two shells side by side (`model/shell_pair`), and the part of the pushed state that draws
them (`model/shell_state.shell_pair_state`): which place a new shell takes, the limit of two, who takes the width and
the focus when one ends. Pure: every expected value is written out here.
"""
from ade.model.shell_pair import (PAIR_MAX, Pair, can_open, ended, focused, free_slot, opened)  # the rules
from ade.model.shell_state import shell_pair_state, shell_state                # the part, frozen and added


def test_a_new_shell_takes_the_first_free_place_and_none_is_free_at_two():
    # Catches: a third place handed out, or a place given twice (two widgets on one pty, or one widget on two).
    assert PAIR_MAX == 2                                                     # at most two a session
    assert free_slot(Pair()) == 0                                            # none: the first place
    assert free_slot(Pair((0,), 0)) == 1                                     # the first runs: the second
    assert free_slot(Pair((1,), 1)) == 0                                     # only the second runs: the first is free
    assert free_slot(Pair((0, 1), 0)) is None and free_slot(Pair((1, 0), 1)) is None  # two: none


def test_a_shell_opened_is_drawn_at_the_right_and_takes_the_focus():
    # Catches: a second shell drawn over the first's place, or the keys left in the shell the person did not open.
    assert opened(Pair(), 0) == Pair((0,), 0)                                # the first, alone
    assert opened(Pair((0,), 0), 1) == Pair((0, 1), 1)                       # the second at the right, focused
    assert opened(Pair((1,), 1), 0) == Pair((1, 0), 0)                       # the first place, drawn at the right


def test_one_of_two_ended_leaves_the_width_and_the_focus_to_the_other():
    # Catches: a half left empty beside the shell still running, or the focus left on a shell that ended.
    assert ended(Pair((0, 1), 1), 1) == Pair((0,), 0)                        # the focused one ended: the other
    assert ended(Pair((0, 1), 1), 0) == Pair((1,), 1)                        # the other ended: the focus stays
    assert ended(Pair((1, 0), 1), 1) == Pair((0,), 0)                        # drawn order kept for the rest
    assert ended(Pair((0,), 0), 0) == Pair((), None)                         # the last one: nothing left
    assert ended(Pair((0,), 0), 1) == Pair((0,), 0)                          # a place with no shell: no change


def test_the_focus_moves_only_to_a_shell_that_runs():
    # Catches: the focus recorded on an empty place (the drawer would then give the keys to no shell).
    assert focused(Pair((0, 1), 0), 1) == Pair((0, 1), 1)                    # the second takes it
    assert focused(Pair((0,), 0), 1) == Pair((0,), 0)                        # no second: unchanged


def test_the_plus_is_drawn_beside_one_shell_only():
    # Catches: a «+» drawn with two shells (a third would be refused) or with none (nothing to open beside).
    assert [can_open(p) for p in (Pair(), Pair((0,), 0), Pair((1,), 1), Pair((0, 1), 0))] == [False, True, True, False]


def test_the_frozen_part_keeps_its_shape_and_the_added_part_adds_the_pair():
    # Catches: the frozen builder changed (the empty state and every page reading it), or a pair drawn without its
    # places, its focus or the words of its two controls.
    assert shell_state(True, "00000001") == {"running": True, "session": "00000001", "scrollback": 5000,
                                             "words": None, "note": None}        # exactly today's five fields
    words = {"end_words": "End this shell (pressed twice): what runs in it ends with it",
             "end_armed": "again to end this shell · esc cancel"}                     # the «✕»'s words, always pushed
    assert shell_pair_state(Pair((0, 1), 1), "00000001") == {
        "running": True, "session": "00000001", "scrollback": 5000, "words": None, "note": None,
        "slots": [0, 1], "focus": 1, "add_words": None, **words}               # two: no «+»
    one = shell_pair_state(Pair((1,), 1), "00000001", "made-up note")       # one shell, in the second place
    assert one["add_words"] == "Open a second shell beside this one" and one["note"] == "made-up note"  # «+» drawn
    assert shell_pair_state(Pair(), "00000001") == {
        "running": False, "session": "00000001", "scrollback": 5000, "words": "no shell here: ↵ or a click starts one",
        "note": None, "slots": [], "focus": None, "add_words": None, **words}  # none: the drawer's words
