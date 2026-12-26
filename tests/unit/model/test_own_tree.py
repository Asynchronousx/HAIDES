"""Which sessions are to have a worktree of their own (`model/own_tree`), over the reads of a list. Every expected value
is written out here.
"""
from ade.model.own_tree import followed, named                               # under test
from ade.model.row import Row                                                # a listed session

HAS, NEW = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"  # two conversations


def row(key: str = "000000a1", session: "str | None" = None, **more) -> Row:
    """One listed in the background."""
    return Row(key, "background", "/work", 1, key, session, None, 7, "running", None, None, {}, **more)


def test_a_session_goes_by_its_conversation_and_by_its_row_until_it_has_one():
    # Catches: a session with no first prompt that nobody finds again once it has a conversation.
    assert named((row(), row("000000a2", HAS))) == {"000000a1", HAS}
    wished = frozenset({"000000a1"})
    assert followed(wished, (row(),), {}, {"000000a1"}) == wished            # nothing said in it yet
    assert followed(wished, (row(session=NEW),), {}, {NEW}) == {NEW}         # its first prompt
    assert followed(wished, (row(session=NEW, recorded=True),), {}, {"000000a1"}) == wished  # drawn, not listed


def test_an_interactive_one_is_followed_when_its_key_changes_with_its_first_conversation():
    # Catches: a terminal's session that was opened into the list before its first prompt, forgotten at that prompt.
    listed = Row(f"sid:{NEW}", "interactive", "/work", 1, None, NEW, None, 7, "idle", None, None, {})
    assert followed(frozenset({"pid:7"}), (listed,), {}, {NEW}) == {NEW}
    assert followed(frozenset({"pid:8"}), (listed,), {}, {NEW}) == frozenset()


def test_the_next_conversation_of_its_row_has_it_too_and_one_that_is_gone_is_forgotten():
    # Catches: a `/clear` after which the session edits in the folder; names that are kept for ever.
    wished = frozenset({HAS})
    assert followed(wished, (row(session=NEW),), {NEW: HAS}, {HAS, NEW}) == {HAS, NEW}
    assert followed(wished, (), {}, {HAS}) == wished                         # asleep: it can be taken up again
    assert followed(wished, (), {}, ()) == followed(frozenset(), (row(session=NEW),), {}, {NEW}) == frozenset()
