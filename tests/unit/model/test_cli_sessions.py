"""The sessions a described CLI lists itself (`model/cli_sessions`): one answer of its line as rows of the list, and
what is said of an entry that is none. The table that names the keys is read in `test_cli_description.py`."""
import json                                                                  # an answer

import pytest                                                                # the tables

from ade.model.cli_sessions import STATES, Sessions, sessions_in, with_words  # under test
from ade.model.path_form import WINDOWS                                      # another system's paths
from ade.model.session import (WAITING_INPUT, WAITING_PERMISSION, WAITING_SIGN_IN, WAITING_UNSAID, Group, group_of,
                               state_words)                                  # what a row says in the list

LINES = {"listed": ("sessions",), "attach": ("attach", "{id}")}              # the two that each such CLI has
LEAST = Sessions(**LINES, id="id", state="state", folder="folder")           # its words are ours, its list the answer
FULL = Sessions(**LINES, at="data.sessions", id="key", state="status.is", folder="where", reason="status.why",
                name="title", started="begun", updated="changed", process="pid",
                states=(("running", "working"), ("waiting", "blocked"), ("asks", "question"), ("true", "idle"),
                        ("7", "stopped"), ("done", "error")), reasons=(("approval", "permission"),))
AT = 1_766_390_400                                                           # 22 December 2025, 8:00 in UTC


def least(**more) -> dict:
    """An entry of the smallest kind."""
    return {"id": "ab12", "state": "idle", "folder": "/work/shop", **more}


def full(is_: object = "running", why: object = None, **more) -> dict:
    """An entry with every key."""
    return {"key": "ab12", "status": {"is": is_, "why": why}, "where": "/work/shop", "title": "Fix the bill",
            "begun": AT, "changed": AT + 60, "pid": 4711, **more}


def read(*entries: object, by: Sessions = FULL, **how):
    """What an answer with these entries gives."""
    return sessions_in(json.dumps({"data": {"sessions": list(entries)}} if by.at else list(entries)), by, **how)


def one(entry: object, by: Sessions = FULL, **how):
    """The one row of an answer with this entry alone."""
    (row,), bad = read(entry, by=by, **how)
    assert bad == ()
    return row


def why(entry: object, by: Sessions = FULL) -> str:
    """The reason for which this entry is no session, beside one that is."""
    rows, (error,) = read(entry, full(key="other") if by.at else least(id="other"), by=by)
    assert [row.key for row in rows] == ["other"] and error.raw == entry     # it hides no other, and is shown as it is
    return error.reason


def test_an_entry_with_everything():
    """Each key of the file in its place of the row, under the CLI's own id."""
    # Catches: two keys swapped; an id that its lines do not take.
    row = one(full())
    assert (row.key, row.id, row.session_id, row.kind) == ("ab12", "ab12", "ab12", "background")
    assert (row.cwd, row.name, row.started_at, row.pid) == ("/work/shop", "Fix the bill", AT * 1000, 4711)
    assert (row.state, row.status, row.waiting_for, row.waiting_since) == ("working", "busy", None, None)
    assert row.raw == full() and not row.said_name and row.has_prompt is None


def test_the_least_an_entry_can_say():
    """An id, a state in our words and a folder; the answer is the list. What is not named is not known: no guess."""
    # Catches: a process that nobody named (a stop would be offered), a name made of the id, a start of 1970.
    row = one(least(pid=4711, name="x", started=1), by=LEAST, first=lambda id: {"ab12": 77}[id])
    assert (row.pid, row.status, row.name, row.started_at, row.state) == (None, None, None, 77, "idle")
    assert read(by=LEAST) == ((), ())                                        # none, and that is an answer


@pytest.mark.parametrize("said, state, words", [
    ("running", "working", "working"), ("idle", "idle", "at rest"), (True, "idle", "at rest"),
    (7, "stopped", "stopped"), ("stopped", "stopped", "stopped"),
    ("done", "error", "stopped on an error"),                                # the file's meaning before ours
])
def test_its_words_in_ours(said, state, words):
    """As the file says, whatever kind of word it is; one of ours that the file does not name is itself."""
    # Catches: a number or a `true` that a file can never name, and a word of ours that is read past the file.
    row = one(full(said, pid=None))
    assert row.state == state and state_words(row).text.startswith(words)


@pytest.mark.parametrize("said, reason, waits, words", [
    ("waiting", "approval", WAITING_PERMISSION, "needs approval"), ("asks", None, WAITING_INPUT, "asks a question"),
    ("waiting", "auth", WAITING_SIGN_IN, "needs a sign-in"),
    ("permission", "auth", WAITING_PERMISSION, "needs approval"),            # the state's own word first
    ("waiting", None, WAITING_UNSAID, "needs you"), ("waiting", "the moon", WAITING_UNSAID, "needs you"),
    ("blocked", {"x": 1}, WAITING_UNSAID, "needs you"),
])
def test_one_that_waits_needs_a_person_whatever_for(said, reason, waits, words):
    """In a word of its own or with a reason beside it; a reason nobody knows still waits, since the last change."""
    # Catches: a session that waits for a yes, drawn as one at rest because its reason is new.
    row = one(full(said, reason))
    assert (row.state, row.waiting_for, row.status, row.waiting_since) == ("blocked", waits, None, AT + 60)
    assert group_of(row) is Group.NEEDS_YOU and state_words(row).text == words


def test_every_state_there_is_can_be_drawn():
    """Each word of ours, with a process and without one."""
    # Catches: a state that a file may name and the list refuses to draw.
    for state in STATES:
        for pid in (None, 4711):
            assert state_words(one(full(state, pid=pid))).text, state


@pytest.mark.parametrize("said, seconds", [
    (AT, AT), (AT * 1000, AT), (AT + 0.5, AT + 0.5), ("2025-12-22T08:00:00Z", AT), ("2025-12-22T09:00:00+01:00", AT),
    ("2025-12-22 08:00:00.250+00:00", AT + 0.25), (0, 0),
])
def test_an_instant_in_any_of_the_usual_forms(said, seconds):
    """Seconds, milliseconds, or a date."""
    # Catches: a session started in the year 57000, or in January 1970.
    row = one(full("waiting", begun=said, changed=said))
    assert (row.started_at, row.waiting_since) == (int(seconds * 1000), seconds)


@pytest.mark.parametrize("entry, reason", [
    (full(key=None), "`key` is no id"), (full(key="--yes"), "`key` is no id"), (full(key="a b"), "`key` is no id"),
    (full(key="a/b"), "`key` is no id"), (full(key=["a"]), "`key` is no id"), (full(key="x" * 129), "`key` is no id"),
    (full(where=None), "`where` is no whole path"), (full(where="~/shop"), "no whole path"),
    (full(where="shop"), "no whole path"), (full(where=7), "no whole path"),
    (full("paused"), "`status.is` is «paused», and `states` does not say"), (full(None), "`status.is` is no word"),
    (full(status="running"), "`status.is` is no word"), (full("evil\u202e\x1b[31m"), "«evil[31m»"),
    (full(begun="soon"), "`begun` is no date"), (full(begun=True), "`begun` is no date"),
    (full(begun=-1), "`begun` is no date"), (full(changed=1e300), "`changed` is no date"),
    (full(changed=[]), "`changed` is no date"), (full(changed=False), "`changed` is no date"),
    (full(pid=True), "`pid` is no number of a process"), (full(pid="4711"), "`pid` is no number"),
    (full(pid=-1), "`pid` is no number"), (full(pid=2 ** 40), "`pid` is no number"),
    (full(pid=1.5), "`pid` is no number"),
    ("ab12", "it is no object"), ([full()], "it is no object"), (None, "it is no object"),
])
def test_an_entry_that_is_no_session_is_told_and_hides_no_other(entry, reason):
    """The key by the name it has in the answer, and what is wrong with it; the others are read."""
    # Catches: an option taken for an id, a session drawn as at rest because its state is new, a list that is empty
    # because of one entry.
    assert reason in why(entry)


def test_two_of_one_id_are_one_and_a_complaint():
    """Which of the two would `stop ab12` mean?"""
    # Catches: a row that is drawn twice under one key, and acts on the other.
    rows, (error,) = read(full(), full("idle", title="Another"))
    assert [row.name for row in rows] == ["Fix the bill"] and error.reason == "there are two of the id ab12"


@pytest.mark.parametrize("pid", [None, 0, False])
def test_one_that_does_not_run_has_no_process(pid):
    """However it is written that there is none."""
    # Catches: process 0, which the list would take for one that runs.
    row = one(full("stopped", pid=pid))
    assert (row.pid, row.status) == (None, None)


def test_a_name_is_made_safe_to_show():
    """On one line, without what turns or colours a text; one that nobody can see is none."""
    # Catches: a title that draws over the row beside it.
    assert one(full(title="a\x1b[31m\nb\u202e")).name == "a[31m b" and one(full(title="\u200b")).name is None
    assert one(full(title=None)).name is None and one(full(title=12)).name == "12"


@pytest.mark.parametrize("printed, by, reason", [
    ("", LEAST, "printed no JSON: "), ("No sessions.", LEAST, "printed no JSON: "),
    ("[] []", LEAST, "printed no JSON: "), ("[" * 100_000, LEAST, "printed no JSON: "),
    ("9" * 5000, LEAST, "printed no JSON: "),
    ('{"data": {}}', FULL, "printed JSON with no list under `data.sessions`"),
    ('{"data": {"sessions": {"a": 1}}}', FULL, "no list under `data.sessions`"), ("[]", FULL, "no list under"),
    ('{"sessions": []}', LEAST, "printed JSON with no list as the whole of it"), ("null", LEAST, "with no list"),
])
def test_an_answer_that_holds_no_list_is_none(printed, by, reason):
    """Said as a line that failed, never as «no sessions»."""
    # Catches: every session gone from the list because the CLI printed a sentence.
    with pytest.raises(ValueError, match=reason):
        sessions_in(printed, by)


def test_a_folder_is_read_as_its_system_writes_it():
    """In the inner form of the paths of that system."""
    # Catches: a session whose folder is another one's because it is spelled another way.
    assert one(full(where="C:\\work\\shop"), host=WINDOWS).cwd == "C:/work/shop"
    assert "no whole path" in read(full(where="C:\\work"))[1][0].reason       # it is none here


@pytest.mark.parametrize("line, words", [
    (("start",), ("start", "-m", "x")), (("start", "--", "{prompt}"), ("start", "-m", "x", "--", "{prompt}")),
    (("session", "new", "{prompt}"), ("session", "new", "-m", "x", "{prompt}")), ((), ("-m", "x")),
    (("--background", "--prompt={prompt}"), ("-m", "x", "--background", "--prompt={prompt}")),
])
def test_the_words_for_a_model_stand_behind_the_command(line, words):
    """Before its options, and before the `--` that nothing after it is read as one."""
    # Catches: `madeup --model x start`, which a program with commands refuses, and a model inside the prompt.
    assert with_words(line, ("-m", "x")) == words and with_words(line, ()) == line
