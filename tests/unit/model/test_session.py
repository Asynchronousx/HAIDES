"""`model/session`: one entry of `claude agents --json --all` → a row.

The recorded list (`tests/fixtures/agents-list-run-p.json`, Claude Code 2.1.322) holds only `done` and `working`
background entries; the other states are written here in the same shape, field for field.
"""
import dataclasses                                                           # enrichment, as the use case adds it
import json                                                                  # the fixture
from pathlib import Path                                                     # the fixture's place

import pytest                                                                # tables of cases

from ade.model import session                                                # under test
from ade.model.claude.entry import row_from_entry, row_key                   # a row, from an entry
from ade.model.row import EntryShapeError                                    # an entry of another shape
from ade.model.session import Group, SessionNameError                        # the groups; a name nothing answers to

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"                  # recorded, not produced by the code
LISTED = json.loads((FIXTURES / "agents-list-run-p.json").read_text(encoding="utf-8"))["data"]  # three entries
DROP = object()                                                              # marks a field left out of an entry


def entry(**fields):
    """A background entry in the recorded shape, `fields` written over it (`DROP` leaves one out)."""
    base = {"pid": 4242, "id": "0000000a", "cwd": "/home/user/project-1", "kind": "background",
            "startedAt": 1794508000000, "sessionId": "00000000-0000-4000-8000-00000000000a",
            "name": "made-up text a", "status": "waiting", "state": "blocked"}  # the fixture's field order
    base.update(fields)                                                      # the case's own values
    return {k: v for k, v in base.items() if v is not DROP}                  # the dropped ones left out


def interactive(**fields):
    """An interactive entry: no `id`, no `state`."""
    base = {"pid": 5151, "cwd": "/home/user/project-2", "kind": "interactive", "startedAt": 1794508100000,
            "sessionId": "00000000-0000-4000-8000-0000000000b1"}             # what such an entry carries
    base.update(fields)                                                      # the case's own values
    return {k: v for k, v in base.items() if v is not DROP}                  # the dropped ones left out


def row(has_prompt=None, **fields):
    """A row from `entry(**fields)`, with `has_prompt` as the use case would add it."""
    return dataclasses.replace(row_from_entry(entry(**fields)), has_prompt=has_prompt)  # enriched


def test_row_carries_raw_state_status_waiting_for():
    """Each row holds exactly its entry's `state`, `status`, `waitingFor` and the entry itself."""
    # Catches: a row that drops, renames or replaces the raw values with the derived group or words.
    rows = [row_from_entry(e) for e in LISTED]                               # the recorded poll
    assert [(r.state, r.status, r.waiting_for) for r in rows] == [
        ("done", "idle", None), ("done", "idle", None), ("working", "busy", None)]  # as recorded
    assert [r.raw for r in rows] == LISTED                                   # the entries themselves, untouched
    assert [r.key for r in rows] == ["00000001", "00000002", "00000003"]     # keyed by the short id
    assert rows[0].cwd == "/home/user/project-1" and rows[0].started_at == 1794508137025  # always-present fields
    assert rows[0].pid == 3820315 and rows[0].name == "made-up text 1"       # optional fields, parsed
    assert rows[0].session_id == "00000000-0000-4000-8000-000000000001"      # the conversation's id
    blocked = row_from_entry(entry(waitingFor="permission prompt"))          # a row whose words differ from its state
    assert (blocked.state, blocked.status, blocked.waiting_for) == ("blocked", "waiting", "permission prompt")
    assert session.state_words(blocked).text == "needs approval" and blocked.state == "blocked"  # derived beside raw
    novel = row_from_entry(entry(waitingFor="a value 2.1.322 never wrote"))  # an unknown waitingFor
    assert novel.waiting_for == "a value 2.1.322 never wrote"                # kept as written, never normalised
    assert novel.raw["waitingFor"] == "a value 2.1.322 never wrote"          # and in the raw entry


GROUP_CASES = [                                                              # (fields, has_prompt) → (group, words, orange)
    ({"state": "working", "status": "busy"}, None, (Group.WORKING, "working", False)),
    ({"state": "done", "status": "idle"}, None, (Group.DONE, "your turn", False)),
    ({"state": "failed", "status": DROP, "pid": DROP}, None, (Group.ENDED, "failed", False)),
    ({"state": "stopped", "status": DROP, "pid": DROP}, None, (Group.ENDED, "stopped", False)),
    ({"waitingFor": "permission prompt"}, None, (Group.NEEDS_YOU, "needs approval", True)),
    ({"waitingFor": "input needed"}, None, (Group.NEEDS_YOU, "asks a question", True)),
    ({}, False, (Group.DONE, "waiting for your first prompt", False)),       # the first-prompt wait: calm
    ({}, None, (Group.NEEDS_YOU, "needs you", True)),                        # transcript not read: never calm
    ({}, True, (Group.NEEDS_YOU, "needs you", True)),                        # a prompt was given
    ({"waitingFor": "permission prompt"}, False, (Group.NEEDS_YOU, "needs approval", True)),  # waitingFor wins
    ({"waitingFor": "something new"}, False, (Group.NEEDS_YOU, "needs you", True)),  # any other blocked: orange
]


@pytest.mark.parametrize("fields, has_prompt, expected", GROUP_CASES)
def test_group_and_orange_for_each_state(fields, has_prompt, expected):
    """The group, the words and the orange mark for each state; orange only for the three."""
    # Catches: orange on a calm state, the first-prompt wait counted as «needs you», `has_prompt` None read as
    # «no prompt» (a blocked session shown calm by mistake), or a group that disagrees with the words.
    r = row(has_prompt, **fields)                                            # the row as the use case enriches it
    words = session.state_words(r)                                           # its second line
    assert (session.group_of(r), words.text, words.orange) == expected       # written out above
    assert words.orange == (session.group_of(r) is Group.NEEDS_YOU)          # orange means «needs you», nothing else


def test_interactive_row_is_read_only_and_never_orange():
    """An interactive session: its own group, «open in another terminal», keyed by `sessionId`, else by `pid`."""
    r = row_from_entry(interactive())                                        # no id, no state
    assert (session.group_of(r), session.state_words(r)) == (
        Group.INTERACTIVE, session.Words("open in another terminal", False))  # the row's words
    assert r.key == "sid:00000000-0000-4000-8000-0000000000b1" and r.id is None and r.state is None
    assert row_key(interactive(sessionId=DROP)) == "pid:5151"                # no sessionId: its process
    assert row_key(interactive(sessionId="")) == "pid:5151"                  # an empty one names nothing
    assert session.actions_for(r) == ("select", "hide", "rename")            # no terminal, no stop, restart, delete;
                                                                             # hidden and renamed
    assert session.actions_for(row_from_entry(interactive(sessionId=DROP))) == ("select",)  # `pid:`: no hide


SHAPE_CASES = [                                                              # an entry whose shape changed
    entry(cwd=DROP), entry(cwd=7), entry(cwd=""), entry(kind=DROP), entry(kind="remote"),
    entry(startedAt=DROP), entry(startedAt="1794508000000"), entry(startedAt=True), entry(startedAt=1.5),
    entry(id=DROP), entry(id=""), entry(state=DROP), entry(state="paused"), entry(pid="4242"),
    entry(status=3), entry(waitingFor=["permission prompt"]), entry(name=12),
    interactive(sessionId=DROP, pid=DROP), interactive(state="paused"),
]


@pytest.mark.parametrize("bad", SHAPE_CASES)
def test_changed_shape_raises_with_the_raw_entry(bad):
    """A field the shape promises missing, of another type, or a `kind`/`state` this version does not know."""
    # Catches: a default put in place of a missing or unknown value (never a silent state).
    with pytest.raises(EntryShapeError) as caught:                           # the typed error
        row_from_entry(bad)                                                  # parsed
    assert caught.value.raw == bad                                           # the entry, raw, for `rows_problem`


def test_an_entry_that_is_not_an_object_raises():
    """A list where an object should be: the typed error, with what was there."""
    with pytest.raises(EntryShapeError) as caught:                           # not a mapping
        row_from_entry(["not", "an", "entry"])                               # what a changed list might hold
    assert caught.value.raw == ["not", "an", "entry"]                        # kept raw


def test_order_by_the_first_start_newest_first_then_key():
    """Newest first by the start first seen, whatever the group (rows never move); the key breaks a tie."""
    rows = [row(None, id="a1", state="done", startedAt=10), row(None, id="a2", state="working", startedAt=5),
            row(None, id="a3", startedAt=1), row(None, id="a4", state="done", startedAt=30),
            row(False, id="a5", startedAt=20),                                # the first-prompt wait
            row(None, id="a6", state="stopped", startedAt=99), row_from_entry(interactive(startedAt=1000)),
            row(None, id="a0", state="done", startedAt=10)]                   # ties a1 on started_at
    assert [r.key for r in session.order_rows(rows)] == [
        "sid:00000000-0000-4000-8000-0000000000b1", "a6", "a4", "a5", "a0", "a1", "a2", "a3"]


def test_actions_follow_pid_and_kind():
    """`stop` only while the process lives; restart and delete for any background row; hide and rename for any row that
    names a conversation."""
    assert session.actions_for(row(None)) == ("select", "logs", "stop", "restart", "delete", "hide",
                                              "rename")                      # pid present
    assert session.actions_for(row(None, pid=DROP, state="stopped", status=DROP)) == (
        "select", "logs", "restart", "delete", "hide", "rename")     # no process: no stop


def test_the_known_folders_go_by_their_latest_start_the_one_in_front_first():
    """Catches: an order by how many sessions run there, which nobody sees any more; a folder twice; the selected
    session's folder not the first; a folder forgotten once every session of it is asleep."""
    rows = [row(None, id="a1", cwd="/p/a", startedAt=10), row(None, id="a2", cwd="/p/a", startedAt=20),
            row(None, id="b1", cwd="/p/b", startedAt=30), row(None, id="c1", cwd="/p/c", startedAt=20),
            dataclasses.replace(row(None, id="d1", cwd="/p/d", startedAt=40), recorded=True)]  # asleep, and the last one started
    assert session.known_folders(rows) == ("/p/d", "/p/b", "/p/a", "/p/c")   # a tie goes by path
    assert session.known_folders(rows, "/p/c") == ("/p/c", "/p/d", "/p/b", "/p/a")  # in front: before them all
    assert session.known_folders(rows, "/p/new")[0] == "/p/new"              # even with no session in it
    assert session.known_folders([]) == ()                                   # nothing listed, nothing in front


def test_shown_path_writes_a_home_as_the_person_reads_it():
    """`~` for a home, `~/rest` under one, the path unchanged otherwise. A folder that merely starts with the same
    letters is not under it; the second home (the first resolved on disk) counts too; a trailing slash names the
    same folder. Would catch: `/home/annabel` shown as `~bel`, or a session written through the link left absolute."""
    homes = ("/home/anna", "/var/home/anna")                                  # as given; resolved on disk
    assert session.shown_path("/home/anna", homes) == "~"                     # the home itself
    assert session.shown_path("/home/anna/code/billing", homes) == "~/code/billing"  # under it
    assert session.shown_path("/home/annabel", homes) == "/home/annabel"      # a look-alike prefix: not under it
    assert session.shown_path("/home/annabel/code", homes) == "/home/annabel/code"
    assert session.shown_path("/var/home/anna/code", homes) == "~/code"       # under the second home
    assert session.shown_path("/var/home/anna", homes) == "~"                 # the second home itself
    assert session.shown_path("/srv/code", homes) == "/srv/code"              # outside every home: unchanged
    assert session.shown_path("/home/anna/code/", homes) == "~/code"          # a trailing slash on the path
    assert session.shown_path("/home/anna/", homes) == "~"                    # on the home itself
    assert session.shown_path("/home/anna/code", ("/home/anna/",)) == "~/code"  # on a home as given
    assert session.shown_path("/home/anna/code", ()) == "/home/anna/code"     # no home known
    assert session.shown_path("/home/anna", ("/", "", "home/anna")) == "/home/anna"  # the root, nothing, relative


def test_find_row_by_id_prefix_name_and_key():
    """A session is named by its id, a unique prefix of it, its exact name, or its row key."""
    rows = [row_from_entry(e) for e in LISTED] + [row_from_entry(interactive())]
    assert session.find_row(rows, "00000002").key == "00000002"              # the id
    assert session.find_row(rows, "made-up text 3").key == "00000003"        # the exact name
    assert session.find_row(rows, "sid:00000000-0000-4000-8000-0000000000b1").kind == "interactive"  # the key
    unique = [row_from_entry(entry(id="abc12345")), row_from_entry(entry(id="abd99999"))]
    assert session.find_row(unique, "abc").key == "abc12345"                 # a prefix only one id has
    exact_first = [row_from_entry(entry(id="abc")), row_from_entry(entry(id="abcd"))]
    assert session.find_row(exact_first, "abc").key == "abc"                 # an exact id before a prefix


def test_a_name_that_the_person_gave_is_the_name():
    """The list shows it, so a command finds it; the CLI's own name still answers while no row is called so."""
    # Catches: «no single session is named …» for the name that stands in the list; or a command that acts on a session
    # whose hidden old name is what another one is called now.
    one, two, three = (row_from_entry(entry(id=f"0000000{n}", name=name)) for n, name in
                       ((1, "fix the bill"), (2, "a second one"), (3, "a second one")))
    given = dataclasses.replace(one, label="builder")
    assert [session.find_row([given, two], name).key for name in ("builder", "fix the bill")] == [one.key, one.key]
    other = dataclasses.replace(two, label="fix the bill")                               # the old name of the first
    assert session.find_row([given, other], "fix the bill").key == two.key
    twice = dataclasses.replace(two, label="builder")                        # two are called so
    were = [dataclasses.replace(two, label="x"), dataclasses.replace(three, label="y")]  # two were called so
    for rows, name in (([given, twice], "builder"), (were, "a second one")):
        with pytest.raises(session.SessionNameError) as refused:
            session.find_row(rows, name)
        assert len(refused.value.candidates) == 2


@pytest.mark.parametrize("name, candidates", [
    ("0000000", ["00000001", "00000002", "00000003"]),                       # a prefix three ids share
    ("twin", ["00000001", "00000002"]),                                      # a name two rows carry
    ("00000003", ["00000003", "00000001"]),                                  # an id that is also another's name
    ("nobody", []), ("", []), ("made-up", []),                               # unknown, empty, a prefix of a name
])
def test_find_row_refuses_ambiguous_or_unknown(name, candidates):
    """Refused with the candidates when several rows answer, with none when no row does."""
    # Catches: `keys` or `delete` landing on one of several sessions a name could mean.
    rows = [row_from_entry(e) for e in LISTED]                               # the recorded rows
    if name == "twin":                                                       # two rows with the same name
        rows = [dataclasses.replace(r, name="twin") if r.key in ("00000001", "00000002") else r for r in rows]
    if name == "00000003":                                                   # a name equal to another row's id
        rows = [dataclasses.replace(r, name="00000003") if r.key == "00000001" else r for r in rows]
    with pytest.raises(SessionNameError) as caught:                          # refused
        session.find_row(rows, name)                                         # looked up
    assert sorted(caught.value.candidates) == sorted(candidates)             # with the candidates
