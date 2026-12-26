"""`model/elsewhere_state.py`: a session outside the app as the new-session panel's last
section draws it. Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row with a label

from ade.model.claude.entry import row_from_entry                            # what a read gives
from ade.model.elsewhere_state import elsewhere_state                        # under test


def test_a_plain_terminals_session_is_called_by_its_id_when_it_has_no_name():
    # Catches: a row with no name drawn with an empty name, or words of a background session for a plain terminal's.
    row = row_from_entry({"kind": "interactive", "cwd": "/home/user/shop", "startedAt": 1, "pid": 7301,
                          "sessionId": "6fd0a1b4-0000-4000-8000-0000000000e1"})
    assert elsewhere_state(row, "~/shop") == {"key": "sid:6fd0a1b4-0000-4000-8000-0000000000e1", "name": "6fd0a1b4",
                                              "folder": "~/shop", "words": "open in another terminal"}


def test_a_background_session_says_it_started_outside_the_app_and_its_state_as_the_list_words_it():
    # Catches: a made-up state word («idle»), or the raw state instead of the list's words.
    row = row_from_entry({"id": "000000e3", "kind": "background", "cwd": "/home/user/books", "startedAt": 1,
                          "state": "blocked", "waitingFor": "input needed", "name": "nightly numbers", "pid": 1})
    assert elsewhere_state(row, "~/books")["words"] == "started outside the app · asks a question"
    assert elsewhere_state(replace(row, label="mine"), "~/books")["name"] == "mine"  # a label first
    done = replace(row, state="done", waiting_for=None, status="idle")      # its turn
    assert elsewhere_state(done, "~/books") == {"key": "000000e3", "name": "nightly numbers", "folder": "~/books",
                                                "words": "started outside the app"}  # at rest: no words
    # Catches: «started outside the app · at rest» for one whose CLI still says «working» while nothing of it runs.
    quiet = replace(done, state="working")                                   # its process is idle
    assert elsewhere_state(quiet, "~/books")["words"] == "started outside the app"
