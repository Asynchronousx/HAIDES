"""`model/session`: a session that is idle is not «working», one phrase for the person's turn, the dot's tone and the
hover's first line. Claude Code lists a background session interrupted
with Esc, just woken, simply over, or between two rounds of a `/loop`, as `state: working, status: idle` with a `pid`
(measured on 2026-11-20 and 2026-12-24); such a row reads «at rest», whatever its conversation
says. One table over (kind, state, status, pid, waitingFor, has_prompt, seen)
gives (group, words, orange, tone, hint); every expected value is written out here, never produced by the code.
"""
import dataclasses                                                           # enrichment, as the use cases add it

import pytest                                                                # tables of cases

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.session import Group                                          # the groups

NO = object()                                                                # a field left out of the entry


def row(kind="background", state="working", status="busy", pid=4242, waiting_for=NO, has_prompt=True, seen=False):
    """A row in the recorded shape (Claude Code 2.1.322), the fields given written over it, enriched as the use cases
    enrich it (`has_prompt`, `seen`; no `settled`)."""
    if kind == "interactive":                                                # no id, no state
        entry = {"pid": pid, "cwd": "/home/user/project-2", "kind": "interactive", "startedAt": 1794508100000,
                 "sessionId": "00000000-0000-4000-8000-0000000000b1"}       # what such an entry carries
    else:                                                                    # a background entry
        entry = {"pid": pid, "id": "0000000a", "cwd": "/home/user/project-1", "kind": "background",
                 "startedAt": 1794508000000, "sessionId": "00000000-0000-4000-8000-00000000000a",
                 "name": "made-up text a", "status": status, "state": state, "waitingFor": waiting_for}
    entry = {k: v for k, v in entry.items() if v is not NO and v is not None}  # the left-out fields absent
    parsed = row_from_entry(entry)                                           # as read from the list
    return dataclasses.replace(parsed, has_prompt=has_prompt, seen=seen)  # as judged


NEEDS = Group.NEEDS_YOU                                                      # short names for the table
CASES = [  # (the row) → (group, words, orange, tone, hint)
    # the hover's eleven lines, one row each
    (row(state="blocked", status="waiting", waiting_for="permission prompt"),
     (NEEDS, "needs approval", True, "orange", "needs you: a permission prompt is waiting")),
    (row(state="blocked", status="waiting", waiting_for="input needed"),
     (NEEDS, "asks a question", True, "orange", "needs you: it asks a question")),
    (row(state="blocked", status="idle"),
     (NEEDS, "needs you", True, "orange", "needs you: it stopped and waits for you")),
    (row(state="blocked", status="waiting", waiting_for="a value 2.1.322 never wrote"),
     (NEEDS, "needs you", True, "orange", "needs you: it stopped and waits for you")),
    (row(state="blocked", status="idle", seen=True),                        # calm at once
     (Group.DONE, "your turn", False, "dim", "your turn: it asked a question you have seen")),
    (row(state="done", status="idle"),
     (Group.DONE, "your turn", False, "dim", "your turn: it finished")),
    (row(state="done", status=NO, pid=NO),
     (Group.DONE, "your turn", False, "dim", "your turn: it finished")),
    (row(state="working", status="idle"),
     (Group.DONE, "at rest", False, "dim",
      "at rest: nothing is running (interrupted, just woken, or it goes on by itself later)")),
    (row(state="done", status="busy"),                                      # a command of its own still runs: over
     (Group.DONE, "your turn", False, "dim", "your turn: it finished")),
    (row(state="blocked", status="idle", has_prompt=False),
     (Group.DONE, "waiting for your first prompt", False, "dim", "waiting for your first prompt")),
    (row(state="working", status="busy"),
     (Group.WORKING, "working", False, "alive", "working")),
    (row(state="failed", status=NO, pid=NO),
     (Group.ENDED, "failed", False, "dim", "failed: not running")),
    (row(state="stopped", status=NO, pid=NO),
     (Group.ENDED, "stopped", False, "dim", "stopped: not running")),
    (row(kind="interactive", pid=5151),
     (Group.INTERACTIVE, "open in another terminal", False, "dim", "open in another terminal")),
    # the pairs point 1 leaves unchanged: `working` with `busy`, `waiting`, no `status`, or no `pid`
    (row(state="working", status="waiting"),
     (Group.WORKING, "working", False, "alive", "working")),
    (row(state="working", status=NO),
     (Group.WORKING, "working", False, "alive", "working")),
    (row(state="working", status="idle", pid=NO),
     (Group.WORKING, "working", False, "alive", "working")),
    (row(state="working", status="busy", pid=NO),
     (Group.WORKING, "working", False, "alive", "working")),
    # an unseen question stays «needs you»; a seen one that is not a question at the end of a turn is not calmed
    (row(state="blocked", status="waiting", waiting_for="permission prompt", seen=True),
     (NEEDS, "needs approval", True, "orange", "needs you: a permission prompt is waiting")),
]


@pytest.mark.parametrize("r, expected", CASES)
def test_group_words_orange_tone_and_hint_of_each_row(r, expected):
    # Catches: a session interrupted with Esc (`working`, `idle`, a pid) still read «working» with a working dot (it
    # waits for the person); a seen question with a second phrase for the person's turn; a dot coloured by a rule
    # of its own instead of the words and the group; a hover that does not say in words what the dot means.
    words = session.state_words(r)                                           # the second line
    got = (session.group_of(r), words.text, words.orange, session.tone_of(r), session.hint_of(r))  # all five
    assert got == expected                                                   # written out above


def test_four_tones_only():
    # Catches: a fifth tone given to a dot (the text colour, «plain», which the person could not tell from dim), or a
    # working row still green («green reminds me of go, not working»): working is `alive`, the accent, breathing; the
    # fourth, `ready`, is a finished row nobody looked at yet (18 December), stamped on the rows pushed.
    ready = dataclasses.replace(row(state="done", status="idle"), ready=True)  # finished, not looked at yet
    tones = {session.tone_of(r) for r, _ in CASES} | {session.tone_of(ready)}  # every tone the table gives, and it
    assert tones == {"orange", "alive", "dim", "ready"}                      # the four tones the sheets draw


def test_the_idle_row_is_placed_by_its_first_start_like_any_other():
    # Catches: an interrupted session placed by its state (rows never move: placed by the first start seen).
    busy = dataclasses.replace(row(state="working", status="busy"), key="0000000b", started_at=1)  # oldest
    idle = dataclasses.replace(row(state="working", status="idle"), key="0000000c", started_at=3)  # newest
    done = dataclasses.replace(row(state="done", status="idle"), key="0000000d", started_at=2)
    order = [r.key for r in session.order_rows([done, idle, busy])]          # the list's order
    assert order == ["0000000c", "0000000d", "0000000b"]                     # newest first, whatever the state


def test_words_seen_is_gone():
    # Catches: the second phrase for the person's turn kept in the model (the person: «the difference between
    # waiting for your answer and your turn?»).
    assert not hasattr(session, "WORDS_SEEN")                                # one phrase: `WORDS_YOUR_TURN`


def test_a_row_on_its_way_to_another_account_has_a_mark_of_its_own():
    """Whatever was read of it: not at work, not asking."""
    for state in ("working", "blocked", "done"):
        assert session.tone_of(dataclasses.replace(row(state=state), moving=True)) == "moving"


def test_one_that_runs_under_two_accounts_says_so_before_anything_else():
    """Whatever it does here: which other one it runs under, and what to do."""
    for state in ("working", "blocked", "done"):
        found = session.state_words(dataclasses.replace(row(state=state), also="mine"))
        assert found == session.Words("also runs under «mine»: stop one of them", True)
        assert session.tone_of(dataclasses.replace(row(state=state), also="mine")) == "orange"
