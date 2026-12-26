"""`model/session`: how long a row has waited, in words, and which waiting row `w` goes to.
`waited_words` rounds down: nothing under a minute, then minutes, an hour at 60 minutes, a day at 24
hours. `next_waiting` takes the orange rows longest wait first (equal instants in the list's order, a row with no
instant last), the one after the selected row, the first when the selected row is not orange, round after the
last; None with no orange row, or with the only one already selected. Every expected value is written out here.
"""
import dataclasses                                                           # a row as the use cases judge it

import pytest                                                                # tables of cases

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry


@pytest.mark.parametrize("seconds, words", [(0, ""), (59, ""), (60, "1m"), (179, "2m"), (3599, "59m"), (3600, "1h"),
                                            (86399, "23h"), (86400, "1d"), (200000, "2d")])
def test_waited_words_round_down(seconds, words):
    # Catches: a wait rounded up (`3m` after 2 min 1 s), a minute shown under sixty seconds, or the hour and the day
    # reached at another bound than 60 minutes and 24 hours.
    assert session.waited_words(seconds) == words


def test_a_negative_wait_says_nothing():
    # Catches: a wall clock set back after the wait began, drawn as a wait (or a minus sign).
    assert session.waited_words(-30) == ""


def bg(key: str, since: "float | None", orange: bool = True) -> session.Row:
    """A background row, orange (a permission prompt) or calm (your turn), waiting since `since` (None: no instant)."""
    fields = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"} if orange else \
        {"state": "done", "status": "idle"}                                  # needs approval, or your turn
    entry = {"pid": 4242, "id": key, "cwd": "/home/user/project-1", "kind": "background", "startedAt": 1794508000000,
             "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}", "name": f"made-up {key}", **fields}
    return dataclasses.replace(row_from_entry(entry), waiting_since=since)   # as `usecases/seen` gives it


A, B, C, D, CALM = "0000000a", "0000000b", "0000000c", "0000000d", "0000000e"  # the rows' keys
ROWS = [bg(CALM, None, orange=False), bg(A, 300.0), bg(B, 100.0), bg(C, None), bg(D, 300.0)]  # in the list's order
# by the wait: B (100), then A and D (300, the list's order), then C (no instant), never CALM


@pytest.mark.parametrize("rows, selected, expected", [
    (ROWS, None, B),                                                         # nothing selected: the longest wait
    (ROWS, CALM, B),                                                         # a calm row selected: the longest wait
    (ROWS, "0000ffff", B),                                                   # a selection not listed: the same
    (ROWS, B, A),                                                            # then the next by the wait
    (ROWS, A, D),                                                            # equal instants: the list's order
    (ROWS, D, C),                                                            # a row with no instant last
    (ROWS, C, B),                                                            # round after the last
    ([bg(CALM, None, orange=False)], None, None),                            # no orange row: nowhere to go
    ([bg(A, 5.0), bg(CALM, None, orange=False)], A, None),                   # the only one, selected: nothing changes
    ([bg(A, 5.0), bg(CALM, None, orange=False)], CALM, A),                   # the only one, from elsewhere
    ([], None, None),                                                        # an empty list
])
def test_next_waiting(rows, selected, expected):
    # Catches: `w` going by the list's order instead of the wait, to a calm row, to a row with no instant before one
    # with an instant, never round, or re-selecting the only waiting row.
    assert session.next_waiting(rows, selected) == expected


def test_a_seen_question_is_not_waiting():
    # Catches: `w` going to a question the person has looked at (it is calm: «your turn»).
    seen = dataclasses.replace(bg(A, 5.0, orange=False), state="blocked", waiting_for=None, has_prompt=True, seen=True)
    assert session.next_waiting([seen, bg(B, 9.0)], None) == B and session.next_waiting([seen], None) is None
