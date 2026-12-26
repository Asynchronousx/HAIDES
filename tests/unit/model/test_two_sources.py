"""The pure rules of several sources' rows side by side (`model/source`, `model/merge`, and the lookups of
`model/session` and `model/pin`): whose row a key is, what a whole read of one list drops, one list out of many, a row
named among them. Would catch: a mark dropped because another CLI's list was read, a row moved by another list's row, a
command that lands on another account's session of the same id. Every expected value is written out here.
"""
from dataclasses import replace                                              # a row, changed

import pytest                                                                # one case a key

from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.merge import UNREAD, SourceList, bar_problem, first_problem, holders, merged  # under test
from ade.model.pin import is_pinned, pinned_first                            # the pins, whichever source's
from ade.model.session import SessionNameError, find_row, followed_key       # a row found; followed
from ade.model.source import LOGIN, PROGRAM, conversation_of, full_row, source_of, stays  # whose; what goes
from tests.usecases.rig import entry, interactive                            # made-up entries, recorded shape

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three short ids
OTHER = "made-up"                                                            # the second source
SID_A = "00000000-0000-4000-8000-00000000000a"                               # A's conversation, in either source


def here(id: str, **fields):
    """A row of the default source."""
    return row_from_entry(entry(id, **fields))                               # its key as ever


def there(id: str, **fields):
    """A row of the second source, as the app holds it."""
    return full_row(OTHER, row_from_entry(entry(id, **fields)))              # with its source's id


@pytest.mark.parametrize("key, source", [(None, ""), ("", ""), (A, ""), ("pid:5151", ""), ("sid:x", ""),
                                         (f"{OTHER}/{A}", OTHER), (f"{OTHER}/", OTHER), ("a@b/c/d", "a@b")])
def test_a_key_says_whose_row_it_is(key, source):
    """With no row, the default's; the first separator only."""
    assert source_of(key) == source


def test_a_whole_read_speaks_for_its_own_source():
    """What is kept under a key goes when its own source was read whole without it, and only then."""
    listed = {"": {A}}                                                       # one read of the default source
    assert [stays(key, listed) for key in (A, B, f"{OTHER}/{A}", f"{OTHER}/{B}")] == [True, False, True, True]
    listed[OTHER] = {f"{OTHER}/{A}"}                                         # and one of the other
    assert [stays(key, listed) for key in (A, B, f"{OTHER}/{A}", f"{OTHER}/{B}")] == [True, False, True, False]
    assert stays(B, {}) and not stays(A, {"": set()})                        # no read yet; a list with nothing in it


def test_a_conversation_is_told_from_another_accounts_of_the_same_id():
    """The default's keep the id they have; a row with no conversation has none."""
    assert conversation_of(here(A)) == SID_A and conversation_of(there(A)) == f"{OTHER}/{SID_A}"
    assert conversation_of(full_row(OTHER, row_from_entry(interactive(sessionId=None)))) is None
    assert holders([here(A), there(A), there(B, sessionId=None)]) == {SID_A: A, f"{OTHER}/{SID_A}": f"{OTHER}/{A}"}


def test_many_lists_are_one_in_the_lists_own_order():
    """By start, newest first, whichever list a row is of; one instant goes by key; a list alone keeps its order."""
    rows = merged([[here(C), here(A)], [], [there(B), replace(there(A), started_at=here(A).started_at)]])
    assert [r.key for r in rows] == [C, f"{OTHER}/{B}", A, f"{OTHER}/{A}"]   # not one list after the other
    assert merged([(here(C), here(A))]) == (here(C), here(A))                # as today
    assert merged([]) == () and (UNREAD.read, UNREAD.failed, SourceList().read) == (False, False, True)


def test_the_bar_says_one_problem_the_first():
    """The default's before any other's; none when every list was read whole."""
    first, other = {"kind": "list", "message": "one", "raw": None}, {"kind": "shape", "message": "two", "raw": None}
    assert first_problem([first, other]) is first and first_problem([None, other]) is other
    assert first_problem([None, None]) is None and first_problem([]) is None


def test_several_accounts_signed_out_are_one_line_that_counts_them():
    """One is said in its own words, two are counted, at the first one's place: what is wrong before them is said
    first, and an account of which nothing is said, or that lacks its program, is not one of them."""
    one, two = {"kind": "claude", "message": "one", "raw": None}, {"kind": "login", "message": "two", "raw": None}
    gone = {"kind": "absent", "message": "three", "raw": None}               # its program is not there
    counted = {"kind": "accounts", "message": "2 accounts are signed out", "raw": None}  # the page opens their list
    assert bar_problem([(one, LOGIN), (None, None)]) is one and bar_problem([]) is None  # as today
    assert bar_problem([(None, None), (one, LOGIN), (gone, PROGRAM), (two, LOGIN)]) == counted
    assert bar_problem([(gone, PROGRAM), (one, LOGIN), (two, LOGIN)]) is gone  # the first there is
    assert bar_problem([(one, LOGIN), (None, LOGIN)]) is one                 # nobody uses the other


def test_a_name_finds_one_row_and_a_key_the_row_it_is_of():
    """Claude Code's id is its row's key: it names that row though another CLI's row bears the same id. A name or a
    prefix that both have names neither."""
    rows = [here(A), here(B), there(A, name="only there"), there(C, name=f"made-up text {B}")]
    assert find_row(rows, A).key == A and find_row(rows, f"{OTHER}/{A}").key == f"{OTHER}/{A}"  # each by its key
    assert find_row(rows, C).key == f"{OTHER}/{C}" and find_row(rows, "only there").key == f"{OTHER}/{A}"  # one has it
    for shared, both in ((f"made-up text {B}", {B, f"{OTHER}/{C}"}), ("0000000", {r.key for r in rows})):
        with pytest.raises(SessionNameError) as said:
            find_row(rows, shared)
        assert set(said.value.candidates) == both                            # listed, never guessed


def test_the_selection_follows_a_conversation_inside_its_source():
    """`/bg` typed in the other source's terminal: its row, under its key; the key of the default source as ever."""
    sid = "00000000-0000-4000-8000-0000000000b1"                             # `interactive`'s conversation
    assert followed_key([there(B, sessionId=sid)], f"{OTHER}/sid:{sid}") == f"{OTHER}/{B}"
    assert followed_key([here(B, sessionId=sid)], f"sid:{sid}") == B
    assert followed_key([there(B, sessionId=sid)], f"{OTHER}/{A}") is None   # a background row is not followed


def test_a_pin_is_of_one_conversation_of_one_account():
    """The last pinned first, whichever source it is of; the same id elsewhere is not pinned."""
    rows = (here(C), there(A), here(A))                                      # as ordered
    pins = {SID_A: 1.0}                                                      # Claude Code's A alone
    assert [is_pinned(row, pins) for row in rows] == [False, False, True]
    assert [r.key for r in pinned_first(rows, pins)] == [A, C, f"{OTHER}/{A}"]
    assert [r.key for r in pinned_first(rows, pins | {f"{OTHER}/{SID_A}": 2.0})] == [f"{OTHER}/{A}", A, C]
