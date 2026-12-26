"""`model/session`: a question at the end of a turn that the person has seen.
The words, the orange mark and the group for each case; the rows are the recorded shape (Claude Code 2.1.322) with
`seen` as `usecases/seen` gives it (no `settled`: a seen question is calm at once, rows never move).
Every expected value is written out here.
"""
import dataclasses                                                           # enrichment, as the use cases add it

import pytest                                                                # tables of cases

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.session import Group                                          # the groups

DROP = object()                                                              # marks a field left out of an entry


def row(has_prompt=True, seen=False, **fields):
    """A blocked background row (the recorded shape, `fields` written over it) as the use cases enrich it."""
    base = {"pid": 4242, "id": "0000000a", "cwd": "/home/user/project-1", "kind": "background",
            "startedAt": 1794508000000, "sessionId": "00000000-0000-4000-8000-00000000000a",
            "name": "made-up text a", "status": "idle", "state": "blocked"}  # the fixture's field order
    base.update(fields)                                                      # the case's own values
    entry = {k: v for k, v in base.items() if v is not DROP}                 # the dropped ones left out
    return dataclasses.replace(row_from_entry(entry), has_prompt=has_prompt, seen=seen)


SEEN_CASES = [                                                               # (row) → (group, words, orange)
    (row(), (Group.NEEDS_YOU, "needs you", True)),                           # a question nobody looked at
    (row(has_prompt=None), (Group.NEEDS_YOU, "needs you", True)),            # its transcript unread: never calm
    (row(seen=True), (Group.DONE, "your turn", False)),                      # looked at: calm at once
    (row(has_prompt=None, seen=True), (Group.DONE, "your turn", False)),     # unread is a prompt
    (row(seen=True, waitingFor="permission prompt"), (Group.NEEDS_YOU, "needs approval", True)),
    (row(seen=True, waitingFor="input needed"), (Group.NEEDS_YOU, "asks a question", True)),
    (row(seen=True, waitingFor="something new"), (Group.NEEDS_YOU, "needs you", True)),
    (row(has_prompt=False, seen=True), (Group.DONE, "waiting for your first prompt", False)),
    (row(seen=True, state="done"), (Group.DONE, "your turn", False)),        # not blocked: as always
    (row(seen=True, state="working", status="busy"), (Group.WORKING, "working", False)),
]


@pytest.mark.parametrize("r, expected", SEEN_CASES)
def test_words_group_and_orange_of_a_seen_question(r, expected):
    # Catches: a seen question still orange, counted or kept in «needs you», a pending dialog (`waitingFor` set)
    # calmed by a look, or the first-prompt wait changed.
    words = session.state_words(r)                                           # its second line
    assert (session.group_of(r), words.text, words.orange) == expected       # written out above


def test_a_question_at_the_end_of_a_turn_is_the_one_block_a_look_settles():
    # Catches: a look that would settle a permission prompt, an input asked, the first-prompt wait or a row that is
    # not blocked: the agent is then stopped in the middle of its work, or nothing was asked.
    assert session.answer_awaited(row()) and session.answer_awaited(row(has_prompt=None))  # a question
    assert not session.answer_awaited(row(waitingFor="permission prompt"))   # a pending dialog
    assert not session.answer_awaited(row(waitingFor="input needed"))
    assert not session.answer_awaited(row(has_prompt=False))                 # the first-prompt wait
    assert not session.answer_awaited(row(state="done"))                     # your turn
    interactive = row_from_entry({"pid": 5151, "cwd": "/home/user/project-2", "kind": "interactive",
                                  "startedAt": 1794508100000})               # read-only, no state
    assert not session.answer_awaited(interactive)


def test_seen_is_false_unless_the_use_case_says_so():
    # Catches: a row read from the list that starts seen (every question calm at start).
    plain = row_from_entry({"pid": 4242, "id": "0000000a", "cwd": "/home/user/project-1",
                            "kind": "background", "startedAt": 1794508000000, "state": "blocked"})
    assert plain.seen is False and not hasattr(plain, "settled")             # `settled` went


def test_a_seen_question_keeps_its_place_and_is_calm_at_once():
    # Catches: the marked row moving when it is seen (rows never move), or kept in «needs you».
    asks = row(id="0000000b", startedAt=1794508000002)                       # a question, between the two
    other = row(id="0000000c", startedAt=1794508000001)                      # an unseen question
    done = row(id="0000000d", startedAt=1794508000003, state="done")         # your turn, newest of all
    order = lambda *rows: [r.key for r in session.order_rows(rows)]          # the list's order
    assert order(other, done, asks) == ["0000000d", "0000000b", "0000000c"]  # by their starts, newest first
    seen = dataclasses.replace(asks, seen=True)                              # looked at
    assert order(other, done, seen) == ["0000000d", "0000000b", "0000000c"]  # it keeps its place
    assert session.group_of(seen) is Group.DONE                              # with «your turn» at once
