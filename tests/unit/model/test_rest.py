"""Whether a session is at rest for a line of ours (`model/rest`), by what its CLI lists."""
import pytest                                                                # the pairs

from ade.model.rest import goes_on, rest_of                                  # under test
from tests.usecases.lead_rig import row                                      # a session


def test_a_quiet_process_is_at_rest_whatever_its_list_calls_it():
    """Claude Code lists a session at work whose turn ended with «I wait for the answer»."""
    # Catches: a lead that ends its turn as it is told to, and never hears of an answer.
    assert rest_of(row(state="working", status="idle")).now


@pytest.mark.parametrize("more", [dict(status="busy"), dict(status="idle", pid=None), dict(status=None),
                                  dict(status="idle", waiting_for="permission"), dict(status="waiting")])
def test_the_others_at_work_are(more):
    """Its process works, asks, or says nothing."""
    # Catches: a line typed over a turn, or into a question.
    assert not rest_of(row(**{"state": "working", **more})).now


def test_one_that_goes_on_with_another_account_is_left_alone():
    """Stopped here, not there yet: whoever waits for it waits on."""
    # Catches: an order typed into a session that is being moved, which would start the first one again.
    found = rest_of(row(state="done", status="idle", moving=True))
    assert (found.now, found.ever, found.why) == (False, True, "it is on its way to another account")


def test_a_command_that_runs_on_after_the_turn_is_no_turn():
    """Claude Code lists such a session `done` and `busy`: a server that it started, say."""
    # Catches: an order that waits for as long as a server runs.
    served = row(state="done", status="busy")
    assert rest_of(served).now and not goes_on(served)
    assert not rest_of(row(state="done", status="busy", waiting_for="permission prompt")).now
    assert not rest_of(row(state="blocked", status="busy")).now              # it says nothing of an end


@pytest.mark.parametrize("more, on", [
    (dict(state="working", status="busy"), True), (dict(state="working", status=None), True),
    (dict(state="blocked", status="waiting", waiting_for="permission prompt"), True),
    (dict(state="working", status="idle"), False), (dict(state="blocked", status="idle"), False),
    (dict(state="done", status="idle"), False), (dict(state="idle", status="idle"), False),
    (dict(state="failed", status=None, pid=None), False),
])
def test_whether_a_turn_is_under_way(more, on):
    """At work, or in the middle of its work it asks."""
    # Catches: an answer nobody looks for, because the process is busy; or a record read at each look of a long turn.
    assert goes_on(row(**more)) is on
