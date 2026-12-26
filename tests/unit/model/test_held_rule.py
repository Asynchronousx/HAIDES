"""Which views are closed by the app, which are opened again, and what goes on without one (`model/held/rule`). Would
catch: a session that ends, a question or a half-written prompt that is lost, because the app wanted its memory back.
"""
from dataclasses import replace                                              # one thing changed

import pytest                                                                # the tables

from ade.model.held.rule import (LEFT_S, MOST, REST_S, Open, goes_on, may_close, to_close,  # under test
                                 to_reopen)

RESTED = Open("x/0", "idle", shown=False, unsent=False, kept=True, used=0.0)  # nothing is lost with it
NOW = REST_S                                                                 # just long enough for it


def many(count: int, **more) -> "list[Open]":
    """So many of them, the first unused for longest."""
    return [replace(RESTED, key=f"x/{n}", used=float(-1000 + n), **more) for n in range(count)]


def test_only_what_is_over_the_limit_goes_the_longest_at_rest_first():
    """Eight stay, however long unused, and so do fewer; of ten the two that rest longest go, whatever their order in
    the list."""
    # Catches: a limit that empties the list, or that closes the one just left.
    assert to_close(many(MOST), NOW) == to_close(many(MOST - 1), NOW) == to_close(many(2), NOW) == ()
    ten = many(MOST + 2)
    assert to_close(ten, NOW) == to_close(ten[::-1], NOW) == ("x/0", "x/1")


@pytest.mark.parametrize("change", [{"state": "working"}, {"state": "blocked"}, {"state": None}, {"shown": True},
                                    {"unsent": True}, {"kept": False}], ids=str)
def test_what_never_goes(change):
    """At work, waiting for a person, silent, shown, with words not sent, or whose session would end or could not be
    found again: it stays, however many there are and however long it has been."""
    # Catches: an answer lost while it is written, a session with no way back.
    assert may_close(RESTED) and not may_close(replace(RESTED, **change))
    assert to_close(many(3 * MOST, **change), 100 * REST_S) == ()
    assert to_close([replace(RESTED, key="old", used=-9e9, **change), *many(MOST)], NOW) == ("x/0",)  # another goes


@pytest.mark.parametrize("state", ["idle", "done", "error"])
def test_what_is_at_rest_may_go(state):
    """Each of the three ways to do nothing."""
    # Catches: a turn that ended, kept open for ever because it said «done» and not «idle».
    assert may_close(replace(RESTED, state=state))


def test_nothing_goes_before_it_has_rested():
    """Too many, but all used in the last half hour: they stay, and go one by one as each has rested."""
    # Catches: a view closed while the person goes back and forth between nine sessions.
    views = [replace(RESTED, key=f"x/{n}", used=float(n)) for n in range(MOST + 2)]
    assert to_close(views, REST_S - 0.1) == ()
    assert to_close(views, REST_S) == ("x/0",)                               # the second has a second to go
    assert to_close(views, REST_S + 1) == ("x/0", "x/1")
    assert to_close(views, REST_S + 100) == ("x/0", "x/1")                   # and never more than are too many


def test_what_goes_on_without_a_terminal():
    """Work, and a turn that waits for an answer, whatever it asks for; no rest, no failure, no silence, no sign-in."""
    # Catches: work left behind by a stop; a session that cannot be stopped, for no key signs a person in.
    said = {("working", None): True, ("blocked", "permission"): True, ("blocked", "question"): True,
            ("blocked", None): True, ("blocked", "auth"): False, ("idle", None): False, ("done", None): False,
            ("error", None): False, (None, None): False, ("open", None): False}
    assert {one: goes_on(*one) for one in said} == said


def test_what_is_opened_again():
    """The one that was shown first, whatever it did; then those that worked or waited, in their order; no other."""
    # Catches: every session of the week opened at a start; a question nobody is shown again.
    last = [("x/0", "idle"), ("x/1", "working"), ("x/2", "done"), ("x/3", "blocked"), ("x/4", None), ("x/5", "error")]
    assert to_reopen(last, "x/2") == ("x/2", "x/1", "x/3")
    assert to_reopen(last, "x/3") == ("x/3", "x/1")                          # once
    assert to_reopen(last, None) == to_reopen(last, "another/7") == ("x/1", "x/3")  # none shown, or another CLI's


def test_a_view_of_no_session_goes_when_it_was_left():
    """An overview in which nothing was picked is nobody's: ten seconds after no page shows it, it is closed, however
    few there are. While a page shows it, it stays."""
    # Catches: a program for every look at an overview, kept until the app ends; or one closed under a person's eyes.
    left = replace(RESTED, key="seen", passing=True, kept=False, state="working", used=100.0)
    assert to_close([left], 100 + LEFT_S - 0.1) == () and to_close([left], 100 + LEFT_S) == ("seen",)
    assert to_close([replace(left, shown=True)], 1e9) == ()
    assert to_close([*many(MOST), left], 1e9) == ("seen",)                   # and no session goes in its place
