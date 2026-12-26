"""Who has the control (`model/control`): whose call it is, who can be given it, what ends it."""
from dataclasses import replace                                              # another state of a row

import pytest                                                                # the tables

from ade.model.control import NO_ID, SHARED, ended, is_session, refusal      # under test
from tests.usecases.lead_rig import row                                      # a session at rest

ROW, OWN, MINE = row(), "its-own-id", "CODEX_SESSION_ID"


@pytest.mark.parametrize("ids, its", [
    ({MINE: OWN}, True), ({MINE: OWN, "AGENT": "1", "AI_AGENT": "codex_2", "CLAUDECODE": "1"}, True),
    ({MINE: OWN, "AI_AGENT": "codex_3"}, True),                              # after its update
    ({MINE: "another"}, False), ({MINE: ""}, False), ({}, False), ({"AI_AGENT": OWN}, False),
    ({"PI_SESSION_ID": OWN}, False),                                         # its id, by another CLI's name
    ({MINE: OWN, "PI_SESSION_ID": "x"}, False),                              # a CLI started inside it, or around it
    ({MINE: OWN, "PI_SESSION_ID": OWN}, False), ({MINE: OWN, "MADE_UP": ""}, False),
    ({MINE: f"{OWN} "}, False), ({MINE: OWN[:-1]}, False), ({MINE.lower(): OWN}, False),
])
def test_a_call_is_its_when_its_own_variable_has_its_id_and_no_other_cli_is_there(ids, its):
    # Catches: a program inside a session taken for the session; part of an id; a name that says nothing taken for one.
    assert is_session(ids, MINE, OWN) is its


def test_nobody_is_known_by_nothing():
    # Catches: a session without an id, or a CLI without a variable, that every caller passes for.
    assert not is_session({}, "", "") and not is_session({"": ""}, "", "") and not is_session({MINE: ""}, MINE, "")


def test_a_shared_name_that_is_a_clis_own_is_looked_at():
    # Catches: a CLI whose file names «AGENT» for its id, whose every session then has the control.
    assert is_session({SHARED[2]: OWN}, SHARED[2], OWN) and not is_session({SHARED[2]: "other"}, SHARED[2], OWN)


@pytest.mark.parametrize("more, stopped, own, why", [
    ({}, False, OWN, None), ({}, False, None, NO_ID), ({}, True, OWN, "a person stopped it"),
    ({"state": "working", "status": "busy"}, False, OWN, None), ({"state": "error"}, False, OWN, None),
    ({"state": "failed"}, False, OWN, "it ended with an error"), ({"kind": "interactive"}, False, OWN, "it is open in another terminal"),
    ({"moving": True}, False, OWN, "it is on its way to another account"),
])
def test_who_can_be_given_it(more, stopped, own, why):
    # Catches: a control that ends again at the next read, with no word at the press.
    assert refusal(replace(ROW, **more), stopped, own) == why


@pytest.mark.parametrize("now, unread, stopped, called, over", [
    (ROW, False, False, OWN, False), (ROW, False, False, None, False), (ROW, False, False, "after-clear", True),
    (ROW, False, True, OWN, True), (None, False, False, None, True), (None, True, False, None, False),
    (replace(ROW, state="error"), False, False, OWN, False), (replace(ROW, state="stopped"), False, False, OWN, True),
])
def test_what_ends_it(now, unread, stopped, called, over):
    # Catches: a control that goes on in another conversation; one lost to a list that could not be read.
    assert ended(now, unread, stopped, called, OWN) is over
