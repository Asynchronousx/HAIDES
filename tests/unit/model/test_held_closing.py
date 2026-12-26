"""What the app would end by closing (`model/held/closing`): which sessions, in which words. Would catch: a session that is
lost with nobody asked, and a question about one that loses nothing.
"""
from ade.model.held.closing import WORDS_UNSENT, Alone, lost                 # under test
from ade.model.row import Row                                                # a session
from ade.model.session_name import shown_name                                # what the list calls it

REST, TEXT = Alone(), Alone(unsent=True)                                     # its program speaks: nothing typed; a text


def row(key: str, state: str, **said) -> Row:
    """A session, named after its key."""
    return Row(key=key, kind="background", id=key, session_id=None, name=said.pop("name", f"no {key}"), cwd="/work",
               started_at=1, pid=1, state=state, status=None, waiting_for=None, raw={}, **said)


def said(rows, alone) -> "list[tuple]":
    """Each as (name, words, orange)."""
    return [(one["name"], one["words"], one["orange"]) for one in lost(rows, alone)]


def test_work_a_wait_and_a_text_are_each_said_in_their_word():
    """In the order of the list, which is not the order of anything else."""
    # Catches: a word that is another one than the list's, orange for work, or the names in another order.
    rows = [row("3", "working"), row("1", "blocked"), row("2", "idle"), row("4", "done")]
    assert said(rows, {"1": REST, "2": TEXT, "3": REST, "4": TEXT}) == [
        ("no 3", "working", False), ("no 1", "needs you", True), ("no 2", WORDS_UNSENT, False), ("no 4", WORDS_UNSENT, False)]


def test_what_runs_outranks_what_is_typed():
    """One word for each session: the greater loss."""
    # Catches: a session that waits for its person, said to hold a text and nothing more.
    assert said([row("1", "working"), row("2", "blocked")], {"1": TEXT, "2": TEXT}) == [
        ("no 1", "working", False), ("no 2", "needs you", True)]


def test_one_at_rest_or_kept_elsewhere_is_not_asked_about():
    """At rest it comes back by itself; kept by a server or by another terminal it goes on."""
    # Catches: a question at every close; a question about Claude Code's sessions, which go on.
    rows = [row(str(n), state) for n, state in enumerate(("idle", "done", "failed", "stopped", "error", "open"))]
    assert said(rows, {one.key: REST for one in rows}) == []
    assert said(rows, {one.key: Alone(sent=True) for one in rows}) == []     # it was sent something, and is done
    assert said([row("1", "working"), row("2", "blocked"), row("3", "open")], {}) == []


def test_a_program_that_says_nothing_is_asked_about_once_something_was_sent_in_it():
    """Nobody knows whether it works on that, so it is named, in the list's word; not one that was only opened."""
    # Catches: work ended without a question because its program is a silent one; a box at every close, for a session
    # nobody ever wrote to, which a person learns to press away unread.
    never, sent = Alone(silent=True), Alone(silent=True, sent=True)
    assert said([row("1", "open"), row("2", "open")], {"1": never, "2": sent}) == [("no 2", "open", False)]
    assert said([row("1", "idle")], {"1": sent}) == [("no 1", "open", False)]  # what it said in its last terminal
    typing = Alone(unsent=True, sent=True, silent=True)
    assert said([row("1", "open")], {"1": typing}) == [("no 1", WORDS_UNSENT, False)]  # that much is known


def test_those_of_which_nobody_knows_come_last():
    """A box names five: first the ones that are sure to lose something, each group in the list's order."""
    # Catches: work hidden behind «and 3 more» by sessions that may well be at rest.
    sent = Alone(silent=True, sent=True)
    rows = [row("1", "open"), row("2", "working"), row("3", "open"), row("4", "done"), row("5", "blocked")]
    assert [words for _, words, _ in said(rows, {"1": sent, "2": REST, "3": sent, "4": TEXT, "5": REST})] == [
        "working", WORDS_UNSENT, "needs you", "open", "open"]
    assert [name for name, words, _ in said(rows, {"1": sent, "3": sent})] == ["no 1", "no 3"]


def test_the_name_is_the_one_that_the_list_shows():
    """The person's, then its CLI's, then the first signs of its id: never its folder's."""
    # Catches: a session that the person cannot find in the list by the name in the box.
    assert said([row("1", "working", name="its own", label="mine")], {"1": REST}) == [("mine", "working", False)]
    unnamed = row("0123456789abcdef", "working", name=None)                  # as nobody has named it yet
    assert said([unnamed], {unnamed.key: REST}) == [("01234567", "working", False)] and shown_name(unnamed) == "01234567"
