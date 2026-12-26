"""`model/session` and what reads it, for a row stamped «ready» (`Row.ready`, set by `model/ready_mark` on the rows
pushed): its words are `ready`, its tone `ready`, its hover says it in a line; orange outranks; the row draws its word;
the filter stays literal. Every expected value is written out here, never produced by the code.
"""
import dataclasses                                                           # a row stamped

import pytest                                                                # tables of cases

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row as read
from ade.model.search import matching_rows                                   # the filter's rule
from ade.model.session import Group                                          # the groups
from ade.model.state import row_state                                        # what a page draws

DONE = {"state": "done", "status": "idle"}                                   # «your turn»
STATES = {"your turn": DONE, "working": {"state": "working", "status": "busy"},
          "needs approval": {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"},
          "failed": {"state": "failed"}}                                     # each case by its words
HINT = "ready: it finished and you have not looked at it yet"                # the hover's first line


def row(key: str = "0000000a", words: str = "your turn", ready: bool = False, name: str = "made-up text a"):
    """A background row in the recorded shape, as read, then stamped when `ready`."""
    entry = {"pid": 4242, "id": key, "cwd": "/home/user/project-1", "kind": "background",
             "startedAt": 1794508000000, "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}",
             "name": name, **STATES[words]}                                  # the case's state
    return dataclasses.replace(row_from_entry(entry), ready=ready)           # as pushed


def test_a_ready_row_reads_ready_with_a_tone_of_its_own_and_a_line_that_says_it():
    # Catches: a finished unread row drawn as an idle one (grey, no words), orange used for it, or its hover silent.
    r = row(ready=True)                                                      # stamped
    words = session.state_words(r)                                           # its second line
    assert (words.text, words.orange, session.tone_of(r), session.hint_of(r)) == ("ready", False, "ready", HINT)
    # Catches: the group changed (rows never move; the counter and the order read the group).
    assert session.group_of(r) is Group.DONE


@pytest.mark.parametrize("words, tone", [("needs approval", "orange"), ("working", "alive"), ("failed", "dim")])
def test_only_a_row_at_its_turn_is_ready_orange_outranks(words, tone):
    # Catches: a stamp that hides «needs you» or «working» under the ready mark.
    r = row(words=words, ready=True)                                         # stamped, but not at its turn
    assert (session.state_words(r).text, session.tone_of(r)) == (words, tone)


def test_a_ready_row_draws_its_word_where_a_row_at_rest_draws_none():
    # Catches: «ready» hidden by the rule that a row at rest says no words (that rule is about «your turn»).
    drawn, rest = row_state(row(ready=True), 1), row_state(row(), 2)          # stamped; the same row, not
    assert (drawn["words"], drawn["tone"], drawn["orange"], drawn["group"]) == ("ready", "ready", False, "done")
    assert (rest["words"], rest["tone"]) == ("", "dim")                      # at rest: no words, the dim dot


def test_the_filter_stays_literal():
    # Catches: `ready` not finding the ready row, `working` finding it, or `turn` finding it (its word is no longer
    # «your turn»; the idle row's still is).
    ready, idle = row("0000000a", ready=True, name="made-up a"), row("0000000b", name="made-up b")  # names without
    busy = row("0000000c", "working", name="made-up c")                       # the words typed
    rows = [ready, idle, busy]                                               # in the list's order
    assert [r.key for r in matching_rows(rows, "ready")] == ["0000000a"]
    assert [r.key for r in matching_rows(rows, "working")] == ["0000000c"]
    assert [r.key for r in matching_rows(rows, "turn")] == ["0000000b"]
