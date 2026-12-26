"""`model/apart`: which sessions can be shown in a window of their own, where one is after each read of the list, and
what its window's page may ask."""
import pytest                                                                # tables of cases

from ade.model.apart import COMMANDS, Place, after_read, page_refusal, refusal, runs  # under test
from ade.model.session import Row                                            # a session

KEY, TALK = "0000000a", "00000000-0000-4000-8000-00000000000a"               # a row's key; its conversation


def row(key: str = KEY, pid: "int | None" = 42, talk: "str | None" = TALK, **more) -> Row:
    """A session of the app's own that runs, unless told otherwise."""
    said = dict(key=key, id=key, kind="background", name="made-up", state="working", cwd="/home/user/p", pid=pid,
                session_id=talk, started_at=None, status=None, waiting_for=None, raw={})  # what a list gives
    return Row(**{**said, **more})                                           # the case's own


def test_every_one_that_can_be_opened_can_go_out():
    # Catches: a session that sleeps and cannot go out; a window over one that another terminal holds, or that is moved.
    assert refusal(row()) is None and runs(row())                            # it runs
    for asleep in (row(pid=None), row(pid=None, recorded=True), row(pid=None, recorded=True, id=None)):
        assert refusal(asleep) is None and not runs(asleep)                  # started in its window
    assert "in another terminal" in refusal(row(kind="interactive", id=None))  # elsewhere
    assert "another account" in refusal(row(moving=True))                    # on its way
    assert "no conversation" in refusal(row(pid=None, recorded=True, talk=None))  # nothing to go on with


@pytest.mark.parametrize("rows, unread, there", [
    ((row(),), False, Place(KEY, TALK)),                                     # as it was
    ((), True, Place(KEY, TALK)),                                            # the list was not read
    ((), False, None),                                                       # hidden, or forgotten
    ((row(pid=None),), False, Place(KEY, TALK, True)),                       # a restart may be under way
    ((row(pid=None, recorded=True),), False, None),                          # asleep
    ((row(pid=None, recorded=True), row("0000000b")), False, Place("0000000b", TALK)),  # woken under another key
    ((row("0000000b"), row("0000000c")), False, None),                       # two could be it: never guessed
    ((row("0000000b", talk="another"),), False, None),                       # another conversation
])
def test_where_it_is_after_a_read(rows, unread, there):
    # Catches: a window left open over nothing; one closed because a list could not be read; a guess between two.
    assert after_read(Place(KEY, TALK), rows, unread) == there


def test_a_stopped_one_comes_back_at_the_second_read_and_a_restarted_one_stays():
    # Catches: a restart that closes the window; a stopped session whose window stays for ever.
    once = after_read(Place(KEY, TALK), (row(pid=None),), False)             # its process is gone
    assert after_read(once, (row(pid=None),), False) is None                 # and still is
    assert after_read(once, (row(pid=43),), False) == Place(KEY, TALK)       # another process: it stays


def test_one_that_went_out_asleep_stays_until_it_has_run_once():
    # Catches: a window closed while its session is being started, or over the words that say why it could not be.
    waits, drawn = Place(KEY, TALK, waits=True), row(pid=None, recorded=True)  # it stands in the record alone
    for listed in (drawn, row(pid=None)):
        assert after_read(waits, (listed,), False) == waits                  # however many reads
    assert after_read(waits, (drawn, row("0000000b")), False) == Place("0000000b", TALK)  # it runs, under another key
    assert after_read(waits, (row(),), False) == Place(KEY, TALK)            # or its own: as any other from now on
    assert after_read(waits, (), False) is None                              # hidden, or forgotten


def test_a_conversation_nobody_knows_is_never_followed():
    # Catches: two rows with no conversation taken for the same one.
    assert after_read(Place(KEY, None), (row("0000000b", talk=None),), False) is None


def test_its_page_may_send_a_few_commands_for_its_own_session_alone():
    # Catches: a `stop`, a `select` or a drop on another session let through from a session's own window.
    for name in COMMANDS:                                                    # each of the few
        assert page_refusal(name, {"session": KEY}, KEY) is None             # its own
        assert page_refusal(name, {"session": "0000000b"}, KEY)              # another one
        assert page_refusal(name, {}, KEY)                                   # whoever is selected
    for name in ("zoom-in", "zoom-out", "zoom-reset"):
        assert page_refusal(name, {}, KEY) is None                           # every window's
    for name in ("select", "stop", "zoom", "delete", "setting", "reference", "account-login", "out-of-table"):
        assert page_refusal(name, {"session": KEY}, KEY)                     # the main window's
