"""The app's label («Rename should rename the session in the pane»): its bounds, a pure rule of `model/record.py`;
the label set and cleared in an entry; a row's two names as
pushed (`RowState.name` the label, `listed_name` Claude Code's); a notification's title. Pure: every expected value is
written out here. A label kept across a wake that changes the key is `test_record_hide.py`'s first case.
"""
from dataclasses import replace                                              # a row, labelled

import pytest                                                                # cases

from ade.model import record                                                 # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.notify import FINISHED, event                                 # a notification's words
from ade.model.record import Record                                          # the record
from ade.model.session import Row                                            # what a read gives
from ade.model.state import row_state                                        # a row, pushed

T, NOW = 1794508000000, 1_800_000_000.0                                      # a made-up start (ms); the wall clock
SID = "00000000-0000-4000-8000-00000000000a"                                 # A's conversation


def background(short: str, name: str) -> Row:
    """A listed background row named `name`."""
    n = int(short, 16)                                                       # its conversation
    return row_from_entry({"id": short, "kind": "background", "cwd": "/home/user/project-1", "startedAt": T + n,
                           "sessionId": f"00000000-0000-4000-8000-{n:012x}", "name": name, "state": "done"})


A, B = background("0000000a", "made-up parser"), background("0000000b", "made-up other")  # two listed rows
I = row_from_entry({"kind": "interactive", "cwd": "/home/user/p", "startedAt": T, "pid": 5151,
                    "sessionId": "00000000-0000-4000-8000-0000000000b1"})  # keyed `sid:…`


@pytest.mark.parametrize("text, kept", [("my parser", "my parser"), ("  my parser  ", "my parser"), ("", None),
                                        ("   ", None), (None, None), ("made-up parser", None), ("x" * 80, "x" * 80),
                                        ("café ✓ 漢字", "café ✓ 漢字")])
def test_a_label_is_kept_trimmed_and_an_empty_one_or_its_own_name_gives_the_name_back(text, kept):
    # Catches: a label of spaces kept (a row with no name drawn), the name not given back, a label of 80 refused.
    assert record.checked_label(text, A, [A, B, I], "Claude Code") == kept


@pytest.mark.parametrize("text, words", [
    ("x" * 81, "rename: a label is at most 80 characters, not 81"),
    ("my\nparser", "rename: a label holds no control character (a line break, a tab, …)"),
    ("tab\there", "rename: a label holds no control character (a line break, a tab, …)"),
    ("nul\x00", "rename: a label holds no control character (a line break, a tab, …)"),
    ("-x", "rename: a label never starts with «-» (Claude Code would read it as an option)"),
    ("--help", "rename: a label never starts with «-» (Claude Code would read it as an option)"),
    ("0000000b", "rename: «0000000b» already names a listed session (its id, key or name)"),
    ("made-up other", "rename: «made-up other» already names a listed session (its id, key or name)"),
    ("sid:00000000-0000-4000-8000-0000000000b1",
     "rename: «sid:00000000-0000-4000-8000-0000000000b1» already names a listed session (its id, key or name)")])
def test_each_bound_of_a_label_is_refused_in_words(text, words):
    # Catches: a label that breaks the pushed row or the record (a line break, a NUL), one `claude`
    # reads as an option on `--name`, or one that makes another row's id, key or name ambiguous for an outside caller.
    with pytest.raises(ValueError) as refused:
        record.checked_label(text, A, [A, B, I], "Claude Code")
    assert str(refused.value) == words


def test_a_refused_option_names_the_cli_that_would_read_it():
    # Catches: a person told of Claude Code while the session runs on another CLI.
    with pytest.raises(ValueError, match="Made-up CLI would read it as an option"):  # the row's own
        record.checked_label("-x", A, [A, B, I], "Made-up CLI")


def test_a_label_is_set_and_cleared_in_its_entry():
    # Catches: a rename that changes another entry, or a cleared label left behind.
    rec = record.merge(Record("/c", {}), [A, B], NOW, whole=True, first_read=True,
                       claimed=frozenset({A.key, B.key}))                     # both own (B), open
    named = record.labelled(rec, SID, "my parser")
    assert named.entries[SID].label == "my parser" and named.entries[B.session_id].label is None
    assert record.labelled(named, SID, None).entries[SID].label is None
    assert record.labelled(rec, "00000000-0000-4000-8000-0000000000ff", "x") == rec  # no entry: unchanged


def test_a_row_s_two_names_as_pushed_and_a_notification_s_title():
    # Catches: the label kept off the pane's line (it reads `name`), Claude Code's name lost from the
    # hover, or a notification still titled with Claude Code's name.
    named = replace(A, label="my parser")                                    # labelled
    drawn, plain = row_state(named, 1), row_state(A, 2)                      # pushed
    assert (drawn["name"], drawn["listed_name"]) == ("my parser", "made-up parser")
    assert (plain["name"], plain["listed_name"]) == ("made-up parser", "made-up parser")
    assert event("1-1", FINISHED, named)["title"] == "my parser finished"
