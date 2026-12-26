"""What a session is called (`model/session_name.py`): the person's own name, its CLI's, and while it has neither the first
signs of its id, the same word wherever the app names one. Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row or an entry, changed

import pytest                                                                # cases

from ade.model import search, session_name                                   # the filter; under test
from ade.model.claude.entry import row_from_entry                            # a row, as Claude Code lists it
from ade.model.cli_sessions import Sessions, sessions_in                     # a CLI that lists its sessions itself
from ade.model.elsewhere_state import elsewhere_state                        # the sessions outside the app
from ade.model.held.entry import Entry as Held                               # a session of a CLI that lists none
from ade.model.held.entry import row_of                                      # its row
from ade.model.history_state import hidden_state                             # the history
from ade.model.notify import event                                           # a notice
from ade.model.record import HIDDEN, Entry                                   # what the app keeps of a session
from ade.model.resumable import Opening, resumable_row                       # the past conversations
from ade.model.state import row_state                                        # the list

NOW = 1_800_000_000.0                                                        # the wall clock
TALK, OTHER = "3cc41e53-7b1d-4c02-9a6e-0f2d51c8e744", "9f2b7a10-2c4e-4d1b-8a55-1e7c90d3b6aa"  # two conversations
FOLDER = "/home/user/ade"                                                    # one folder for all of them


def listed(**fields):
    """A background session of Claude Code's, new: it has no name yet."""
    return row_from_entry({"kind": "background", "id": "3cc41e53", "sessionId": TALK, "cwd": FOLDER, "startedAt": 5,
                           "state": "blocked", "waitingFor": "permission prompt", **fields})


def kept(**fields) -> Entry:
    """The same one, as the app keeps it once it is hidden."""
    return replace(Entry(session_id=TALK, id="3cc41e53", pid=None, kind="background", name=None, label=None, cwd=FOLDER,
                         first_started_at=5, last_listed=NOW, state=HIDDEN, hidden_at=NOW), **fields)


@pytest.mark.parametrize("label, name, called", [
    (None, None, "3cc41e53"), (None, "", "3cc41e53"), (None, "fix the parser", "fix the parser"),
    ("mine", "fix the parser", "mine"), ("mine", None, "mine")])
def test_the_person_s_name_then_the_cli_s_then_the_id(label, name, called):
    # Catches: a name the person gave replaced by the CLI's, the id shown beside a name, an empty name drawn as one.
    row = replace(listed(), label=label, name=name)
    assert session_name.shown_name(row) == session_name.shown_name(kept(label=label, name=name)) == called
    assert session_name.given_name(row) == (None if called == "3cc41e53" else called)


def test_three_new_sessions_of_one_folder_are_told_apart():
    # Catches: the folder's name for each of them, as it was.
    rows = [listed(id=short, sessionId=f"{short}{TALK[8:]}") for short in ("3cc41e53", "9f2b7a10", "07d1c2aa")]
    assert [row_state(row, 1)["name"] for row in rows] == ["3cc41e53", "9f2b7a10", "07d1c2aa"]
    assert {row_state(row, 1)["folder"] for row in rows} == {"ade"}          # it stands on the line below


def test_what_it_is_called_stays_while_its_other_ids_change():
    # Catches: another word under the person's eyes after a `/clear`, or once a CLI has told its own id; and the CLI's
    # id shown for one that the app knows by its own.
    assert session_name.shown_name(listed(sessionId=OTHER)) == "3cc41e53"    # another conversation, the same row
    start = Held("5e0c91d7" + "0" * 24, FOLDER, 5)                           # started now: its CLI has said nothing
    learnt = replace(start, id=OTHER, begun=True)                            # its first answer is there, and its id
    names = [session_name.shown_name(row_of(one, None, NOW)) for one in (start, learnt)]
    assert names == ["5e0c91d7", "5e0c91d7"]


def test_a_session_of_a_plain_terminal():
    # Catches: `sid:` and the whole id drawn as a name; a session of no conversation yet with no name at all, or with a
    # part of its process's number, which would be another process's.
    entry = {"kind": "interactive", "cwd": FOLDER, "startedAt": 5, "pid": 1234567}
    assert session_name.shown_name(row_from_entry({**entry, "sessionId": TALK})) == "3cc41e53"
    assert session_name.shown_name(row_from_entry(entry)) == "pid:1234567"


def test_another_account_s_is_called_by_its_own_id():
    # Catches: `work/3cc`, the account's name read as the beginning of an id.
    assert session_name.shown_name(kept(id=None, session_id=f"work/{TALK}")) == "3cc41e53"  # as the history holds it
    assert session_name.shown_name(replace(listed(), key="work/3cc41e53")) == "3cc41e53"  # and the list
    bare = replace(listed(), key="work/pid:42", id=None, session_id=None)    # one of no conversation yet
    assert session_name.shown_name(bare) == "pid:42"


def test_a_cli_that_lists_its_sessions_itself():
    # Catches: an id of 128 signs drawn whole, or one of four signs taken for none.
    by = Sessions(("list",), ("attach", "{id}"), "id", "state", "folder", name="title")
    answer = '[{"id": "%s", "state": "idle", "folder": "/home/user/ade", "title": ""}]'
    names = [session_name.shown_name(sessions_in(answer % one, by)[0][0]) for one in ("b81f03d2c4", "a1")]
    assert names == ["b81f03d2", "a1"]


@pytest.mark.parametrize("label, called", [(None, "3cc41e53"), ("the parser", "the parser")])
def test_every_place_says_the_same_word(label, called):
    # Catches: the folder's name left in one of them, so that a person looks for a session under a name it no longer has.
    row, entry = replace(listed(), label=label), kept(label=label)
    past = Opening(TALK, FOLDER, "fix it", NOW)                              # its transcript, among the folder's
    said = [row_state(row, 1)["name"], elsewhere_state(row, "~/ade")["name"], hidden_state(entry, NOW)["name"],
            resumable_row(past, entry, NOW)["name"]]
    assert said == [called] * 4
    assert resumable_row(past, None, NOW)["name"] == "3cc41e53"              # one the app has never kept


def test_a_notice_says_the_folder_beside_an_id_and_nothing_beside_a_name():
    # Catches: «3cc41e53 needs you», which outside the window says nothing; a folder added to a name that says enough.
    bare, named = event("1-1", "needs", listed()), event("1-2", "needs", replace(listed(), label="the parser"))
    assert (bare["title"], bare["name"], bare["body"]) == ("3cc41e53 in ade needs you", "3cc41e53 in ade",
                                                           "ade, needs approval")
    assert (named["title"], named["name"], named["body"]) == ("the parser needs you", "the parser",
                                                              "ade, needs approval")
    assert event("1-3", "finished", replace(listed(), name="fix it"))["title"] == "fix it finished"


def test_the_page_is_told_that_nobody_has_named_it():
    # Catches: an id offered in the rename field as a name to edit; «named here» said of a session nobody named.
    assert row_state(listed(), 1)["unnamed"] is True and row_state(listed(), 1)["listed_name"] is None
    for one in (replace(listed(), name="fix it"), replace(listed(), label="mine")):
        assert "unnamed" not in row_state(one, 1)                            # said only when it is so


def test_the_filter_finds_it_by_its_id_and_by_its_folder():
    # Catches: a word that stands in the list and that the filter does not know; the folder no longer found.
    new, other = listed(), listed(id="9f2b7a10", sessionId=OTHER, name="fix it")
    for typed, found in (("3cc4", [new]), ("ADE", [new, other]), ("ade 3CC41E53", [new]), ("9f2b", [])):
        assert list(search.matching_rows([new, other], typed)) == found, typed  # by what is drawn
    hidden = [kept(), kept(session_id=OTHER, id="9f2b7a10", name="fix it")]
    for typed, found in (("3cc41e53", hidden[:1]), ("ade", hidden), ("9f2b", [])):
        assert list(search.matching_entries(hidden, typed)) == found, typed


def test_no_sign_in_a_name_turns_the_line_round_that_names_it():
    # Catches: «stop: evil gnp.exe has words …» read from the right, by a name that a program gave.
    plain = row_from_entry({"kind": "background", "id": "3cc41e53", "sessionId": TALK, "cwd": FOLDER, "startedAt": 5,
                            "state": "done"})
    names = ("tidy \u202egnp\u202c up\u200f", "\u202e", None)                 # turned; nothing but a turn; none
    assert [session_name.shown_name(replace(plain, name=name)) for name in names] == ["tidy gnp up", "3cc41e53", "3cc41e53"]
