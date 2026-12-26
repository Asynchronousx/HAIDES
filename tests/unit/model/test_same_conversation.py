"""One conversation under two accounts (`model/same_conversation`): which text goes on, what counts as arrived, who
holds it, and what an account would take it up with. And the options that Claude Code keeps (`model/claude/saved`).
"""
import itertools
from dataclasses import replace

import pytest

from ade.model.carry import at_work
from ade.model.claude.saved import saved
from ade.model.row import Row
from ade.model.same_conversation import MODES, Goes, Stood, agree, alive, arrived, copied, goes_on, lives_at, otherwise

TALK, OTHER = "0000000a-0000-4000-8000-000000000001", "0000000b-0000-4000-8000-000000000002"
STOOD = Stood("plan", "haiku", "low", "/made-up")


def row(key: str = "0000000a", talk: str = TALK, pid: "int | None" = 7, **more) -> Row:
    """A background session as an account lists it."""
    return replace(Row(key=key, kind="background", cwd="/made-up", started_at=1, id=key, session_id=talk, name=None,
                       pid=pid, state="done", status="idle", waiting_for=None, raw={}), **more)


@pytest.mark.parametrize("one, here, there, goes", (
    (True, False, False, Goes.ONE), (False, True, False, Goes.HERE), (False, False, True, Goes.THERE),
    (False, True, True, Goes.HERE), (False, False, False, Goes.NEITHER)))
def test_the_text_that_holds_the_other_goes_on(one, here, there, goes):
    """Never the newer one; two that each hold something of their own are two versions."""
    assert goes_on(one, here, there) is goes


@pytest.mark.parametrize("said, known, rows, came", (
    ("backgrounded · 0000000a", (), [row()], True),                          # it came
    ("backgrounded · 0000000a", ("0000000a",), [row()], True),               # the one that rested here runs
    ("backgrounded · 0000000a", ("0000000a",), [row(pid=None)], False),      # it rests still
    ("backgrounded · 0000000a", (), [row(pid=None)], True),                  # new, and ended since
    ("backgrounded · 0000000b", (), [row()], False),                         # the answer names another one
    ("", (), [row()], True),                                                 # no answer was kept: it is there
    ("ok", (), [row()], True),                                               # another release: other words, no name
    (f"session {TALK} resumed", ("0000000a",), [row()], True),               # by its conversation's id
    ("backgrounded: 0000000a.", (), [row()], True),                          # with signs around it
    (f"session {OTHER} resumed", (), [row()], False),                        # another one's
    ("ok", ("0000000a",), [row(pid=None)], False),                           # no fact says so
    ("backgrounded · 0000000a", (), [row(talk=OTHER)], False),               # another conversation
    ("backgrounded · 0000000a", (), [row(kind="interactive")], False),       # in another terminal
    ("backgrounded · 0000000a", (), [], False)))
def test_it_arrived_when_this_conversation_runs_there(said, known, rows, came):
    """By its own id, with a process, named by the answer."""
    assert (arrived(TALK, said, known, rows) is not None) is came


def test_of_an_old_row_and_the_new_one_the_new_one_came():
    """After a `/clear` an account may hold two rows of one conversation."""
    old, new = row("0000000c", pid=None), row()
    assert arrived(TALK, "", ("0000000c",), [old, new]) is new
    assert arrived(TALK, "restarted 0000000c", ("0000000c",), [replace(old, pid=8)]).key == "0000000c"


def test_a_copy_is_told_by_the_answer_and_no_other_new_session_is():
    """Somebody else's start at the same moment is never taken for it."""
    copy, somebody = row("0000000b", OTHER), row("0000000c", OTHER)
    assert copied(TALK, "backgrounded · 0000000b", (), [somebody, copy]) is copy
    assert copied(TALK, "backgrounded · 0000000a", (), [somebody, row()]) is None
    assert copied(TALK, f"session {OTHER} begun.", (), [row(), copy]) is copy  # by its conversation's id
    assert copied(TALK, "backgrounded · 0000000b", ("0000000b",), [copy]) is None  # it was there before
    assert copied(TALK, "", (), [copy]) is None                              # nobody named it


def test_whoever_has_a_process_holds_it():
    """Of any kind; one that rests holds nothing."""
    assert alive(TALK, [row(pid=None), row(talk=OTHER)]) is None
    assert alive(TALK, [row(kind="interactive", state=None)]) is not None
    assert alive(TALK, [row()], but="0000000a") is None


@pytest.mark.parametrize("home, work, placed, at, also", (
    (7, None, "work", "", ()), (None, 7, "", "work", ()), (None, None, "work", "work", ()),
    (7, 8, "work", "work", ("",)), (7, 8, "", "", ("work",))))
def test_the_row_belongs_where_it_runs(home, work, placed, at, also):
    """It follows a session that was woken elsewhere; alive in both, it stays, and the other is named."""
    assert lives_at(TALK, {"": [row(pid=home)], "work": [row(pid=work)]}, placed) == (at, also)


@pytest.mark.parametrize("was, again", list(itertools.product([*MODES, None], repeat=2)))
def test_no_other_mode_goes_unsaid(was, again):
    """For each pair: the same, or it is not taken up in silence."""
    now, there = replace(STOOD, mode=was), replace(STOOD, mode=again)
    same = was == again and was is not None                                  # one nobody named is never «the same»
    assert agree(now, there) is same
    words = otherwise(now, there, "Claude Code · work")
    assert ("" if same else "Shift+Tab changes it.") in words and bool(words) is not same
    if not same:
        assert words.startswith("With Claude Code · work this conversation stands in «")


def test_a_model_and_a_folder_are_said_too():
    """What a person sees no change of is not said, and still counts."""
    high = replace(STOOD, effort="high")
    assert not agree(STOOD, high) and otherwise(STOOD, high, "w") == ""
    assert "goes on with opus again; it was with haiku" in otherwise(STOOD, replace(STOOD, model="opus"), "w")
    assert "works in /old again; it was in /made-up" in otherwise(STOOD, replace(STOOD, folder="/old"), "w")


@pytest.mark.parametrize("flags, said", (
    (["--effort", "low", "--model", "haiku", "--permission-mode", "plan"],
     {"mode": "plan", "model": "haiku", "effort": "low"}),
    (["--permission-mode=plan", "--permission-mode", "manual"], {"mode": "default"}),
    (["--dangerously-skip-permissions"], {"mode": "bypassPermissions"}),
    (["--model", "--effort", "low"], {"effort": "low"}),
    (None, {}), ([1], {}), ("--model x", {})))
def test_the_options_that_claude_keeps(flags, said):
    """The last word of each; another shape says nothing."""
    assert saved(flags) == said


@pytest.mark.parametrize("state, status, asks", (("done", "busy", True), ("done", "idle", False),
                                                 ("working", "busy", True), ("working", "idle", True)))
def test_one_that_is_busy_is_at_work(state, status, asks):
    """Its turn is over and a command of its own may run on: a stop would end it."""
    assert at_work(row(state=state, status=status)) is asks
