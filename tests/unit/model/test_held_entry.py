"""What is kept of a session of a described CLI, and its row (`model/held/entry`). Would catch: a row that says
«working» of a program that is gone, an orange row nobody can answer, a session that is lost at a restart, or one kept
for ever that opens nothing.
"""
from dataclasses import fields, replace                                      # one thing changed; what is kept
from datetime import datetime                                                # an hour of the test's own

import pytest                                                                # the tables

from ade.model.held.entry import (NAME_MAX, Entry, Terminal, began, ended, heard, hour, lasts, named, row_of,  # under test
                                  unheard)
from ade.model.held.first import NOT_BEGUN, NOT_BEGUN_ENDED, NOT_SAID, First  # one that has not begun
from ade.model.session import group_of, state_words                          # what the list makes of it
from ade.model.state import row_state                                        # what a page is given
from ade.model.terminal.program_status import Record                         # what a program says

NOON = datetime(2026, 12, 22, 12, 0).timestamp()                             # on this machine's clock
NEW = Entry("0123456789abcdef0123456789abcdef", "/work", 1_000, at=NOON)     # started, and nothing said yet
KNOWN = replace(NEW, id="theirs")                                            # its CLI's id is known
LIVE = Terminal(pid=42, spoken=True)                                         # open, and it has spoken


def said(state: str, kind: "str | None" = None, **more) -> Record:
    """A program's word."""
    return Record(id=None, state=state, kind=kind, **more)


@pytest.mark.parametrize("prompt, name", [
    ("mend the bill", "mend the bill"), ("  mend \t the   bill \n and more", "mend the bill"), (None, ""), ("", ""),
    ("\n \n\nfirst words\n", "first words"), ("x" * NAME_MAX, "x" * NAME_MAX), ("x" * 81, "x" * 79 + "…"),
    ("y" * 78 + "  z", "y" * 78 + " z"), ("y" * 78 + " zz", "y" * 78 + "…")])
def test_the_name_is_the_first_line_that_says_something(prompt, name):
    """The person's own words, on one line, and cut with a sign where they are long."""
    # Catches: an empty name for a prompt that starts with a blank line, or a list line of a thousand characters.
    assert named(prompt) == name and len(named(prompt)) <= NAME_MAX


def test_a_word_is_kept_with_its_hour_and_the_same_word_keeps_its_own():
    """The state, what it waits for and when it said so; the same word said again says nothing new."""
    # Catches: a turn that seems to have begun with its last report; an approval that reads as a question.
    waits = heard(KNOWN, said("blocked", "permission"), NOON + 5)
    assert (waits.state, waits.kind, waits.at) == ("blocked", "permission", NOON + 5)
    assert heard(waits, said("blocked", "permission", title="other"), NOON + 9) is waits
    asks = heard(waits, said("blocked", "question"), NOON + 9)
    assert (asks.kind, asks.at) == ("question", NOON + 9)
    assert heard(asks, None, NOON + 10) is asks                              # it has not spoken since it was opened


def test_nothing_a_cli_said_in_words_is_in_an_entry():
    """Neither the title nor the text of a word gets here."""
    # Catches: a conversation's subject on the disk.
    word = said("working", title="a private title", msg=b"rm -rf /secret")
    assert "private" not in repr(heard(KNOWN, word, NOON)) and "secret" not in repr(heard(KNOWN, word, NOON))
    assert {field.name for field in fields(Entry)} == {"session", "folder", "started", "id", "name", "state", "kind",
                                                       "at", "begun", "open",  # a new one is thought about here:
                                                       "model", "effort",    # a person's own choice at the start
                                                       "first"}              # and their own prompt, until it has begun


@pytest.mark.parametrize("state, begun", [("idle", False), ("blocked", False), ("error", False), ("working", True),
                                          ("done", True)])
def test_a_turn_makes_a_session(state, begun):
    """It has been worked in once it worked: a question about the folder or a sign-in is no turn."""
    # Catches: an empty session kept for ever, or one that worked thrown away.
    assert heard(NEW, said(state), NOON).begun is begun
    assert heard(replace(NEW, begun=True), said(state), NOON).begun


@pytest.mark.parametrize("before, after", [("working", "idle"), ("blocked", "idle"), ("open", "idle"), ("idle", "idle"),
                                           ("done", "done"), ("error", "error")])
def test_a_program_that_ended_works_no_more(before, after):
    """A session that can be opened by its id is then at rest; what had ended before keeps its word and its hour."""
    # Catches: «working» or «needs approval» for ever, once the program is gone.
    entry = replace(KNOWN, state=before, kind="permission" if before == "blocked" else None)
    over = ended(entry, NOON + 60)
    assert (over.state, over.kind) == (after, None) and (over.at == NOON) == (before in ("idle", "done", "error"))


def test_one_with_no_way_back_is_over():
    """Its program ended before anybody knew its id: there is nothing to open."""
    # Catches: a row that offers to open a session it cannot find.
    for state in ("open", "working", "blocked", "done"):
        over = ended(replace(NEW, state=state, begun=True), NOON + 60)
        assert (over.state, lasts(over)) == ("stopped", False)


@pytest.mark.parametrize("state, words", [("blocked", NOT_BEGUN), ("idle", NOT_BEGUN), ("stopped", NOT_BEGUN_ENDED),
                                          ("open", NOT_SAID)])
def test_one_that_has_not_begun_says_so_and_how_it_goes_on(state, words):
    """Its terminal is gone: never orange, dim, nothing to stop, whatever it asked. With its terminal open the row says
    what its program says."""
    # Catches: an orange row for a question that no program asks any more; a stop that opens a terminal.
    entry = replace(NEW, state=state, kind="permission" if state == "blocked" else None, first=First("mend it"))
    shown = row_state(row_of(entry, None, NOON), 1)
    assert (shown["words"], shown["orange"], shown["group"], shown["tone"]) == (words, False, "ended", "dim")
    assert shown["hint"] == f"{words}: ↵ or a click starts it again with the same first prompt"
    assert "stop" not in shown["actions"] and lasts(entry)
    assert row_of(entry, LIVE, NOON).unbegun == ""


def test_what_it_was_given_is_dropped_once_it_has_begun():
    """At its first turn, by whichever word that is told."""
    # Catches: a person's words on the disk for longer than they are needed.
    entry = replace(NEW, first=First("mend it"))
    for state in ("working", "done"):
        assert heard(entry, said(state), NOON).first is None
    for state in ("blocked", "idle", "error"):
        assert heard(entry, said(state), NOON).first == First("mend it")
    assert began(entry).begun and began(entry).first is None


def test_what_is_kept_for_the_next_start():
    """One with an id, whatever it did; one that worked, for a person can find it in its CLI's own list; no other."""
    # Catches: a session lost at a restart; an empty one kept for ever.
    assert lasts(KNOWN) and lasts(replace(KNOWN, state="working")) and not lasts(NEW)
    assert lasts(replace(NEW, state="working", begun=True)) and not lasts(replace(NEW, state="blocked"))


def test_nothing_is_known_of_one_nobody_follows():
    """Its reading failed, or it took back what it said: «open», and that alone."""
    # Catches: the last state of a program that is not listened to any more, shown as if it were of now.
    lost = unheard(replace(KNOWN, state="blocked", kind="permission", begun=True), NOON + 5)
    assert (lost.state, lost.kind, lost.at, lost.begun) == ("open", None, NOON + 5, True)
    assert unheard(lost, NOON + 9) is lost


def test_its_row_goes_by_the_app_s_own_id():
    """The key and the conversation are the app's, whatever its CLI calls it, today and after a restart."""
    # Catches: a pin or a place in the list that is lost when the CLI tells its id, or when the person says `/new`.
    row = row_of(NEW, LIVE, NOON)
    assert (row.key, row.id, row.session_id) == ("01234567", "01234567", NEW.session)
    for other in (KNOWN, replace(KNOWN, id="another", state="done", begun=True)):
        again = row_of(other, None, NOON)
        assert (again.key, again.id, again.session_id) == (row.key, row.id, row.session_id)
    assert row_of(KNOWN, LIVE, NOON).raw == {"id": "theirs", "state": "open"} and row.kind == "background"


@pytest.mark.parametrize("state, kind, words, group", [
    ("open", None, "open", "done"), ("idle", None, "at rest", "done"), ("working", None, "working", "working"),
    ("done", None, "your turn", "done"), ("error", None, "stopped on an error", "ended"),
    ("blocked", "permission", "needs approval", "needs_you"), ("blocked", "question", "asks a question", "needs_you"),
    ("blocked", "auth", "needs a sign-in", "needs_you"), ("blocked", None, "needs you", "needs_you"),
    ("blocked", "something new", "needs you", "needs_you")])
def test_what_a_program_says_is_what_the_row_says(state, kind, words, group):
    """Each word of the protocol in the app's words and in its place; only what waits for a person is orange."""
    # Catches: a question that is not orange, or «waiting for your first prompt» for a program that waits for a yes.
    row = row_of(replace(KNOWN, state=state, kind=kind), LIVE, NOON)
    assert (state_words(row).text, state_words(row).orange) == (words, group == "needs_you")
    assert group_of(row).value == group
    assert (row.state, row.said_at, row.pid) == (state, "", 42)


@pytest.mark.parametrize("state, status", [("working", "busy"), ("done", "idle"), ("idle", "idle"), ("blocked", None),
                                           ("error", "idle"), ("open", None)])
def test_a_program_that_asks_nothing_is_told_as_a_process_is(state, status):
    """In the words that the rule for a text put in a session's input knows (`model.input_text`), and only of now."""
    # Catches: a file's name typed into a program that asks something, or that nobody has heard yet; one refused by a
    # session whose turn failed, which asks nothing.
    entry = replace(KNOWN, state=state, kind="permission" if state == "blocked" else None)
    assert row_of(entry, LIVE, NOON).status == status
    assert row_of(entry, None, NOON).status is None and row_of(entry, Terminal(42, False), NOON).status is None


@pytest.mark.parametrize("terminal", [None, Terminal(pid=42, spoken=False)])
@pytest.mark.parametrize("state, drawn", [
    ("idle", "at rest, 12:00"), ("done", "at rest, 12:00"), ("working", "working, 12:00"),
    ("blocked", "needs approval, 12:00"), ("error", "stopped on an error, 12:00")])
def test_a_word_that_is_not_of_now_has_its_hour_and_is_never_orange(terminal, state, drawn):
    """Its terminal is gone, or it was opened again and has not spoken yet: what it said last, and when."""
    # Catches: an orange row whose approval was given long ago; «working» of an hour that is over.
    entry = replace(KNOWN, state=state, kind="permission" if state == "blocked" else None)
    shown = row_state(row_of(entry, terminal, NOON + 60), 1)
    assert (shown["words"], shown["orange"], shown["group"]) == (drawn, False, "ended")
    assert shown["hint"] == f"{drawn}: its terminal is closed; ↵ or a click opens it"


def test_open_is_said_of_a_terminal():
    """One that never said anything is «open» while its terminal is; with that gone it rests. «stopped» has no hour."""
    # Catches: «open» of something that is not; an hour that reads as if a click brought it back.
    assert row_state(row_of(KNOWN, Terminal(42, spoken=False), NOON), 1)["words"] == "open"
    assert row_state(row_of(KNOWN, None, NOON), 1)["words"] == "at rest, 12:00"
    over = row_state(row_of(replace(NEW, state="stopped"), None, NOON), 1)
    assert (over["words"], over["hint"]) == ("stopped", "stopped: not running")


def test_a_row_that_ends_with_the_window_says_so():
    """Beside what it does, and alone where that says nothing; not once its terminal is closed."""
    # Catches: a session lost with the window that nobody was told of.
    alone = replace(LIVE, alone=True)
    works = row_state(row_of(replace(KNOWN, state="working"), alone, NOON), 1)
    assert works["words"] == "working · ends with the window"
    assert row_state(row_of(replace(KNOWN, state="done"), alone, NOON), 1)["words"] == "ends with the window"
    assert row_of(KNOWN, alone, NOON).ends_with_window and not row_of(KNOWN, None, NOON).ends_with_window


def test_a_name_in_the_cli_s_words_is_said_so():
    """Its row says whose words its name is, so that nothing writes them."""
    # Catches: a title on the disk by way of the app's record.
    assert row_of(KNOWN, None, NOON, "a private title").said_name
    mine = replace(KNOWN, name="mine")
    assert not row_of(KNOWN, None, NOON, "").said_name and not row_of(mine, None, NOON, "a title").said_name


def test_the_name_is_the_person_s_own_before_the_cli_s():
    """The first prompt, else what its CLI called it last, else none."""
    # Catches: a row whose name changes under the person's eyes, or one with an empty name.
    for terminal in (LIVE, None):
        assert row_of(replace(KNOWN, name="mend the bill"), terminal, NOON, "its CLI's").name == "mend the bill"
        assert row_of(KNOWN, terminal, NOON, "its CLI's").name == "its CLI's"
        assert row_of(KNOWN, terminal, NOON).name is None


def test_an_instant_as_a_person_reads_it():
    """The hour today, the day before that."""
    # Catches: an hour of yesterday that reads as one of today.
    assert hour(NOON, NOON + 60) == "12:00" and hour(NOON, NOON + 86_400) == "22 Dec"
    assert hour(datetime(2026, 2, 3, 23, 59).timestamp(), datetime(2026, 2, 4, 0, 1).timestamp()) == "3 Feb"
    assert group_of(row_of(KNOWN, LIVE, NOON)).value == "done"               # nothing is asked of anybody
