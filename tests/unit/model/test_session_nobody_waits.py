"""`model/session.nobody_waits`: why `w` has
nowhere to go, in the backend's words, asked when `next_waiting` gives None: `no other session needs you` when the
selected row is the one orange row, `no session needs you` when no row is orange. Every expected value is written out
here.
"""
import dataclasses                                                           # a seen question

import pytest                                                                # a table of cases

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry

A, CALM = "0000000a", "0000000e"                                             # an orange row, a calm one


def bg(key: str, orange: bool = True) -> session.Row:
    """A background row, orange (a permission prompt) or calm (your turn)."""
    fields = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"} if orange else \
        {"state": "done", "status": "idle"}                                  # needs approval, or your turn
    return row_from_entry({"pid": 4242, "id": key, "cwd": "/home/user/project-1", "kind": "background",
                           "startedAt": 1794508000000, "name": f"made-up {key}",
                           "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}", **fields})


@pytest.mark.parametrize("rows, selected, words", [
    ([], None, "no session needs you"),                                      # an empty list
    ([bg(CALM, orange=False)], None, "no session needs you"),                # nothing selected, nobody orange
    ([bg(CALM, orange=False)], CALM, "no session needs you"),                # a calm row selected
    ([bg(A), bg(CALM, orange=False)], A, "no other session needs you"),      # the only orange row is the selected one
])
def test_nobody_waits_says_which(rows, selected, words):
    # Catches: one sentence for both cases (the person cannot tell «you are on it» from «nobody»), or the two swapped.
    assert session.next_waiting(rows, selected) is None                      # only asked when `w` has nowhere to go
    assert session.nobody_waits(rows, selected) == words


def test_a_seen_question_selected_is_not_the_one_that_waits():
    # Catches: «no other session needs you» said on a question already looked at (it is calm: «your turn»).
    seen = dataclasses.replace(bg(A, orange=False), state="blocked", waiting_for=None, has_prompt=True, seen=True)
    assert session.nobody_waits([seen], A) == "no session needs you"
