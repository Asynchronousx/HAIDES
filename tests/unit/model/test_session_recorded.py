"""A row drawn from the app's record: every rule of `model/session` that reads a row decides it first
(a background row with no state would raise in `_background_state`): never orange, never «needs you», never for `w`,
the group, tone and hint of a session that is not running, only `select`, never counted in the folder table; and the
follow of a drawn row's conversation to the row it is listed under. Pure: every expected value is written out here.
"""
from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.session import Group, Row, Words                              # a row; the group; the words

T = 1794508000000                                                            # a made-up start, milliseconds
SID = "00000000-0000-4000-8000-0000000000c1"                                 # its conversation


def recorded(key: str = "000000c1", short: "str | None" = "000000c1") -> Row:
    """A drawn row, as `model.record.as_row` builds one."""
    return Row(key=key, kind="background", cwd="/home/user/p", started_at=T, id=short, session_id=SID, name=None,
               pid=None, state=None, status=None, waiting_for=None, raw={}, first_started_at=T, recorded=True)


def listed(key: str, sid: str, kind: str = "background", **fields) -> Row:
    """A listed row of the conversation `sid`."""
    entry = {"kind": kind, "cwd": "/home/user/q", "startedAt": T + 1, "sessionId": sid, "pid": 4242, **fields}
    return row_from_entry({**entry, **({"id": key, "state": "done"} if kind == "background" else {})})


def test_every_rule_reads_a_recorded_row_as_asleep_and_never_raises():
    # Catches: a drawn row that breaks the list (`EntryShapeError` from a rule that reads its state), drawn orange or
    # green, offered stop, restart, delete or a terminal; its folder forgotten by New session.
    row = recorded()                                                         # a background one
    plain = recorded(f"sid:{SID}", None)                                     # an interactive one
    for r in (row, plain):                                                   # both kinds of drawn row
        assert session.group_of(r) is Group.ENDED and session.tone_of(r) == "dim"
        assert session.state_words(r) == Words("asleep: a click wakes it", False)
        assert session.hint_of(r) == "asleep: it was open when the app or the machine stopped; ↵ or a click wakes it"
        assert session.actions_for(r) == ("select", "hide", "rename") and session.answer_awaited(r) is False  # C
    assert session.next_waiting([row, plain], None) is None                  # never where `w` goes
    assert session.nobody_waits([row], row.key) == session.NOBODY_WAITS      # and never the one that waits
    assert set(session.known_folders([row, listed("000000d1", "x")])) == {row.cwd, "/home/user/q"}


def test_the_selection_follows_a_drawn_rows_conversation_to_one_listed_row_of_either_kind():
    # Catches: the selection left on a key nobody lists once the conversation is listed again, or a guess between two
    # rows of one conversation.
    drawn = {"000000c1": SID}                                                # the drawn row's key → its conversation
    woken = listed("000000f1", SID)                                          # under another short id
    plain = listed("", SID, kind="interactive")                              # open in a plain terminal
    assert session.followed_conversation([woken], "000000c1", drawn) == "000000f1"
    assert session.followed_conversation([plain], "000000c1", drawn) == f"sid:{SID}"
    assert session.followed_conversation([woken, plain], "000000c1", drawn) is None  # two: never a guess
    assert session.followed_conversation([woken, listed("000000c1", "y")], "000000c1", drawn) is None  # key listed
    assert session.followed_conversation([woken], "000000e1", drawn) is None  # not a drawn row's key
    assert session.followed_conversation([woken], None, drawn) is None       # nothing selected
