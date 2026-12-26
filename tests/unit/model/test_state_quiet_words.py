"""`model/state.row_state`: a resting row says no words. A row whose model words are «your turn» is pushed with the
words `""` (its dot, dim, already says it does nothing: the person, 17 December: «if "your turn" really needs to stay
when it isn't doing nothing and the grey dot already state that the session isnt doing anything»); every other row
keeps its words; the model's words, the hover's first line, the group and the tone stay as they were. Every expected
value is written out here.
"""
import dataclasses                                                           # enrichment, as the use cases add it

import pytest                                                                # tables of cases

from ade.model import session                                                # the model's words, unchanged
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.state import row_state                                        # under test

NO = object()                                                                # a field left out of the entry


def row(kind="background", state="working", status="busy", pid=4242, waiting_for=NO, has_prompt=True, seen=False,
        recorded=False):
    """A row in the recorded shape (Claude Code 2.1.322), the fields given written over it, enriched as the use cases
    enrich it."""
    if kind == "interactive":                                                # no id, no state
        entry = {"pid": pid, "cwd": "/home/user/project-2", "kind": "interactive", "startedAt": 1794508100000,
                 "sessionId": "00000000-0000-4000-8000-0000000000b1"}       # what such an entry carries
    else:                                                                    # a background entry
        entry = {"pid": pid, "id": "0000000a", "cwd": "/home/user/project-1", "kind": "background",
                 "startedAt": 1794508000000, "sessionId": "00000000-0000-4000-8000-00000000000a",
                 "name": "made-up text a", "status": status, "state": state, "waitingFor": waiting_for}
    entry = {k: v for k, v in entry.items() if v is not NO and v is not None}  # the left-out fields absent
    parsed = row_from_entry(entry)                                           # as read from the list
    return dataclasses.replace(parsed, has_prompt=has_prompt, seen=seen, recorded=recorded)  # as judged


RESTING = [  # (the row, the hover's first line): the model says «your turn» or «at rest», the row no words
    (row(state="done", status="idle"), "your turn: it finished"),
    (row(state="done", status=NO, pid=NO), "your turn: it finished"),
    (row(state="working", status="idle"),
     "at rest: nothing is running (interrupted, just woken, or it goes on by itself later)"),
    (row(state="blocked", status="idle", seen=True), "your turn: it asked a question you have seen"),
]
OTHERS = [  # (the row, its pushed words): every other row keeps its words
    (row(state="working", status="busy"), "working"),
    (row(state="blocked", status="waiting", waiting_for="permission prompt"), "needs approval"),
    (row(state="blocked", status="waiting", waiting_for="input needed"), "asks a question"),
    (row(state="blocked", status="idle"), "needs you"),
    (row(state="blocked", status="idle", has_prompt=False), "waiting for your first prompt"),
    (row(state="failed", status=NO, pid=NO), "failed"),
    (row(state="stopped", status=NO, pid=NO), "stopped"),
    (row(kind="interactive", pid=5151), "open in another terminal"),
    (row(state="done", status="idle", recorded=True), "asleep: a click wakes it"),
]


@pytest.mark.parametrize("r, hint", RESTING)
def test_a_resting_row_is_pushed_with_no_words(r, hint):
    # Catches: «your turn» still drawn on a row that does nothing, or the quiet made in the model (the notices, the
    # filter and the hover read the model's words), or the hover, the group or the dot changed with it.
    pushed = row_state(r, 1)                                                 # as the page draws it
    assert (pushed["words"], pushed["orange"], pushed["group"], pushed["tone"], pushed["hint"]) == (
        "", False, "done", "dim", hint)
    assert session.state_words(r).text == hint.split(":")[0]                 # the model's words say which


@pytest.mark.parametrize("r, words", OTHERS)
def test_every_other_row_keeps_its_words(r, words):
    # Catches: words dropped from a row that works, needs the person, waits for a first prompt, ended, runs elsewhere
    # or sleeps.
    assert row_state(r, 1)["words"] == words == session.state_words(r).text


def test_a_row_that_never_had_a_turn_says_so():
    # Catches: a line typed while the session opens that answers what its CLI asks first; or one kept from a session that
    # had a turn, or of which nobody knows.
    fresh = row(state="blocked", status="idle", has_prompt=False)            # it waits for its first prompt
    again = dataclasses.replace(row(state="stopped", status=NO, pid=NO), unbegun="not begun yet")  # its CLI asked, and ended
    assert row_state(fresh, 1)["unbegun"] is True and row_state(again, 1)["unbegun"] is True
    for one in (row(state="blocked", status="idle"), row(state="blocked", status="idle", has_prompt=None), row()):
        assert "unbegun" not in row_state(one, 1)                            # said only when it is so


def test_a_row_for_which_a_list_would_open_takes_nothing_typed_early():
    # Catches: a letter typed while it opens that is a key of its CLI's own list, and begins or opens something there.
    assert row_state(dataclasses.replace(row(), nameless=True), 1)["unbegun"] is True
