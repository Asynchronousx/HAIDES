"""A session goes on with another account of its CLI (`usecases/carry`): what the one that comes takes over, what a move
refuses before anything is done, and what every failed step leaves behind: the first session as it was.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from ade.model.carry import Kept, Under
from ade.model.command_line import CliError, CliResult, CommandLine
from ade.model.groups import Group
from ade.model.session import Group as Does, group_of
from ade.model.source import LINE, LOGIN, PROGRAM, Capabilities, Check, Verdict, conversation_of, full_key, own_row
from ade.model.view import select
from ade.usecases.carry import ONE_AT_A_TIME, AtWork, NotMoved
from ade.usecases.commands.table import PAGE_CALLER
from tests.fakes.source import UNTRUSTED
from tests.usecases.carry_rig import FIRST, HOME_ONE, WORK, Two, on_a_loop

OLD = full_key(HOME_ONE, FIRST)
BUSY = {"state": "working", "status": "busy"}
ASKS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}


async def begun(tmp_path, **fields) -> Two:
    """The app, started, with the one session."""
    return await Two(tmp_path, **fields).begin()


def as_it_was(rig: Two, alive: int = 1) -> None:
    """The first session is drawn, with no other, says nothing of a move, and nothing else lives."""
    assert [row.key for row in rig.drawn()] == [OLD]
    assert not rig.drawn()[0].moving
    assert rig.alive() == alive
    assert (rig.one.rows[0].pid is not None) == bool(alive)
    assert rig.adapters.carry.kept.under is None
    assert max(alive for alive, _ in rig.seen) <= 1 and {drawn for _, drawn in rig.seen[2:]} <= {1}


async def refused(rig: Two, **how) -> str:
    """The words a move ends with."""
    with pytest.raises(NotMoved) as said:
        await rig.carry(**how)
    return str(said.value)


@on_a_loop
async def test_the_new_one_stands_where_the_first_stood(tmp_path):
    """Name, pin, number, group and selection go over; the first is hidden; never two alive, never two or none drawn."""
    rig = await begun(tmp_path)
    record = rig.sessions.record_of(OLD)
    sid = rig.one.rows[0].session_id
    await record.label(sid, "the bill, mended")
    await record.pin(sid, True)
    rig.sessions.groups.change([Group("group:1", "Bills", (conversation_of(rig.drawn()[0]),), 0.0)])
    rig.hub.apply(lambda view: select(view, OLD))
    rig.join()
    first = rig.drawn()[0].started_at
    new = await rig.carry()
    assert new.key == full_key(WORK, rig.two.rows[0].key)
    assert [row.key for row in rig.drawn()] == [new.key]
    shown = rig.drawn()[0]
    assert (shown.label, shown.first_started_at) == ("the bill, mended", first)
    assert rig.sessions.record_of(new.key).entry(own_row(new).session_id).pinned_at is not None
    assert [g.members for g in rig.sessions.groups.all()] == [(conversation_of(new),)]
    assert rig.hub.view.selected == new.key
    assert record.entry(sid).state == "hidden"
    assert rig.alive() == 1 and rig.one.rows[0].pid is None
    again = await Two(tmp_path / "again", rig).begin()                       # and the next start draws it there too
    assert [(row.key, row.label, row.first_started_at) for row in again.drawn()] == [
        (new.key, "the bill, mended", first)]
    assert max(alive for alive, _ in rig.seen) == 1
    assert {drawn for _, drawn in rig.seen[2:]} == {1}
    assert rig.two.lines[-1].argv[:3] == ("made-up", "carry", "/one/first.jsonl")
    assert rig.adapters.carry.kept.under is None


@on_a_loop
async def test_the_rest_of_the_list_stays_as_it_is(tmp_path):
    """Another selection stays, another session is not touched."""
    rig = Two(tmp_path)
    other = rig.one.begin("another")
    await rig.begin()
    theirs = full_key(HOME_ONE, other.key)
    rig.hub.apply(lambda view: select(view, theirs))
    new = await rig.carry(key=OLD)
    assert rig.hub.view.selected == theirs
    assert {row.key for row in rig.drawn()} == {theirs, new.key}


@on_a_loop
async def test_while_it_moves_its_row_says_so_and_refuses_every_act(tmp_path):
    """«moving…», and nothing stops, wakes, hides or attaches it."""
    rig = await begun(tmp_path, **ASKS)
    rig.two.late = 9
    task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(WORK, ""), True))
    for _ in range(3):
        for _ in range(20):
            await asyncio.sleep(0)
        await rig.clock.advance(1.0)
    row = rig.drawn()[0]
    assert row.key == OLD and row.moving and row.waiting_since is None
    page = next(one for one in rig.hub.state()["rows"] if one["key"] == OLD)
    assert (page["words"], page["actions"], page["attachable"]) == ("moving…", ["select"], False)
    rig.join()
    assert (await rig.table.call("select", {"session": OLD}, PAGE_CALLER))["ok"]  # looked at: it says so, no attach
    assert rig.hub.state()["terminal"]["card"]["title"].startswith("Going on with ") and rig.ptys == []
    for command in ("stop", "restart", "delete", "hide"):
        answer = await rig.table.call(command, {"session": OLD}, PAGE_CALLER)
        assert "is moving to another account" in answer["error"], answer
    hidden = await rig.table.call("hide-all", {}, PAGE_CALLER)               # it stays, whatever else goes
    assert hidden["ok"] and rig.sessions.record_of(OLD).entry(row.session_id.split("/")[-1]).state == "open"
    assert group_of(rig.sessions.shown_rows()[0]) is Does.DONE
    kept = await rig.table.call("account-forget", {"source": WORK}, PAGE_CALLER)  # nor does either account leave
    assert "a session is moving to or from this account" in kept["error"], kept
    assert rig.carrying.uses(HOME_ONE) and rig.carrying.uses(WORK) and not rig.carrying.uses("")
    assert await refused(rig) == ONE_AT_A_TIME
    await rig.until(task)
    assert len(rig.drawn()) == 1 and not rig.drawn()[0].moving


@on_a_loop
async def test_a_session_asleep_moves_too(tmp_path):
    """The stop is asked for all the same: a pane, or a start a moment ago, may be waking it."""
    rig = await begun(tmp_path, pid=None, status=None)
    new = await rig.carry()
    assert rig.one.acts == [("stop", FIRST)] and [row.key for row in rig.drawn()] == [new.key]


@pytest.mark.parametrize("fields", [BUSY, ASKS], ids=["at work", "at a question"])
@on_a_loop
async def test_one_at_work_is_moved_only_when_a_person_said_so(tmp_path, fields):
    """Refused first with nothing done; the second time it is stopped and moved."""
    rig = await begun(tmp_path, **fields)
    with pytest.raises(AtWork, match="at work"):
        await rig.carry()
    assert rig.one.acts == [] and rig.adapters.carry.writes == []
    new = await rig.carry(stop=True)
    assert rig.one.acts == [("stop", FIRST)] and rig.drawn()[0].key == new.key


@on_a_loop
async def test_there_and_back(tmp_path):
    """Back on the first account it is a third session; the two before it are in History."""
    rig = await begun(tmp_path)
    await rig.carry()
    back = await rig.carry(to=HOME_ONE)
    assert [row.key for row in rig.drawn()] == [back.key] and rig.alive() == 1
    assert back.key != OLD and rig.one.lines[-1].argv[2].startswith("/two/")


@on_a_loop
async def test_moved_again_with_no_prompt_since(tmp_path):
    """Its CLI wrote no file of its own yet: the one it came with is carried on."""
    rig = await begun(tmp_path)
    write = rig.two.begin

    def unwritten(*args, **fields):
        """A session whose file comes with its first prompt."""
        row = write(*args, **fields)
        del rig.two.files[row.session_id]
        return row
    rig.two.begin = unwritten
    new = await rig.carry()
    assert rig.sessions.record_of(new.key).entry(own_row(new).session_id).origin.file == "/one/first.jsonl"
    await rig.carry(to=HOME_ONE)
    assert rig.one.lines[-1].argv[2] == "/one/first.jsonl"


# ---- refused before anything is done --------------------------------------------------------------------------------

@on_a_loop
async def test_an_account_that_cannot_be_used_is_refused_first(tmp_path):
    """Signed out, no program: said, and the session was never stopped. One used with nobody signed in is used."""
    rig = await begun(tmp_path)
    rig.two.checked = Check(Verdict("x", "it is missing", "", (), lacks=LOGIN))
    assert "sign in there first" in await refused(rig)
    rig.two.checked = Check(Verdict("x", "it is missing", "", (), lacks=PROGRAM))
    assert "cannot be used now" in await refused(rig)
    assert rig.one.acts == [] and rig.adapters.carry.writes == []
    as_it_was(rig)


@on_a_loop
async def test_what_cannot_move_is_refused_first(tmp_path):
    """The same account, another CLI, a CLI that carries nothing, a session with no conversation, a list unread."""
    rig = await begun(tmp_path)
    assert "is no other account" in await refused(rig, to=HOME_ONE)
    assert "is no other account" in await refused(rig, to="")
    rig.one.files = {}
    assert "nothing to take along" in await refused(rig)
    rig.one.files = {rig.one.rows[0].session_id: "/one/first.jsonl"}
    rig.two.error = CliError("no list", CliResult(CommandLine(("made-up",), "/"), 1, "", "no list"))
    assert "could not be read" in await refused(rig)
    assert rig.one.acts == []
    other = await Two(tmp_path / "b", can=Capabilities(LINE)).begin()
    assert "cannot go on with a conversation" in await refused(other)


@on_a_loop
async def test_a_disk_that_refuses_stops_it_before_anything_is_done(tmp_path):
    """Without the file no move begins: an end of the app in its middle would lose it."""
    rig = await begun(tmp_path)
    rig.adapters.carry.unwritable = "no space left"
    assert "could not write down" in await refused(rig)
    assert rig.one.acts == []
    as_it_was(rig)


# ---- each step's failure --------------------------------------------------------------------------------------------

@on_a_loop
async def test_a_stop_that_fails_leaves_it_alive(tmp_path):
    """Its CLI refuses: nothing was started there."""
    rig = await begun(tmp_path)
    rig.one.outcomes["stop"] = (1, "", "it does not listen")
    assert "it does not listen" in await refused(rig)
    assert rig.two.lines == []
    as_it_was(rig)


@on_a_loop
async def test_a_stop_that_ends_nothing_starts_nothing(tmp_path):
    """Its CLI says yes and its process lives on: never a second one."""
    rig = await begun(tmp_path)
    rig.one.stubborn = True
    assert "it did not end" in await refused(rig)
    assert rig.two.lines == []
    as_it_was(rig)


@on_a_loop
async def test_a_line_that_fails_starts_the_first_again(tmp_path):
    """The other account's CLI refuses, or cannot start."""
    rig = await begun(tmp_path)
    rig.two.outcomes["run"] = (1, "", "it cannot read it.")
    assert await refused(rig) == "Not moved: it cannot read it. It is here as it was; try again in a moment."
    assert rig.one.acts == [("stop", FIRST), ("restart", FIRST)]
    rig.two.outcomes["run"] = CliError("gone", CliResult(CommandLine(("made-up",), "/"), None, "", "gone"))
    await refused(rig)
    as_it_was(rig)


@on_a_loop
async def test_one_that_was_asleep_is_not_started_by_a_failure(tmp_path):
    """As it was: at rest."""
    rig = await begun(tmp_path, pid=None, status=None)
    rig.two.outcomes["run"] = (1, "", "no")
    await refused(rig)
    assert rig.one.acts == [("stop", FIRST)]                                 # and no start
    as_it_was(rig, alive=0)


@on_a_loop
async def test_one_that_never_comes_to_the_list(tmp_path):
    """The line ended well and nothing is listed: taken back."""
    rig = await begun(tmp_path)
    rig.two.begin = lambda *args, **fields: rig.one.rows[0]                  # begins nothing
    assert "did not list it" in await refused(rig)
    as_it_was(rig)


@on_a_loop
async def test_one_that_comes_and_cannot_be_opened_again_is_ended(tmp_path):
    """Listed with no conversation to open: it goes, the first is started again."""
    rig = await begun(tmp_path)
    rig.two.typed = lambda row: None
    assert "did not list it" in await refused(rig)
    assert rig.two.acts[-1][0] == "delete" and rig.two.rows == ()
    as_it_was(rig)


@on_a_loop
async def test_the_first_stays_at_rest_when_the_new_one_cannot_be_ended(tmp_path):
    """Two alive is worse than one at rest: said."""
    rig = await begun(tmp_path)
    rig.two.typed = lambda row: None
    rig.two.outcomes["delete"] = (1, "", "not now")
    words = await refused(rig)
    assert "could not be started again" in words and "not now" in words
    assert rig.one.rows[0].pid is None and rig.one.acts == [("stop", FIRST)]


@on_a_loop
async def test_a_disk_that_refuses_at_the_last_step(tmp_path):
    """What came is ended, the first is started again."""
    rig = await begun(tmp_path)
    write, count = rig.adapters.carry.write, []

    async def fourth_fails(kept):
        """The write that names the new one."""
        count.append(kept)
        if len(count) == 4:
            raise OSError(28, "no space left")
        await write(kept)
    rig.adapters.carry.write = fourth_fails
    assert "the disk is full: free some space" in await refused(rig)
    assert rig.two.rows == ()
    as_it_was(rig)


@on_a_loop
async def test_a_new_session_of_somebody_else_is_never_taken_nor_ended(tmp_path):
    """Nothing says which of two is ours, not even the name: neither is taken, neither is ended."""
    rig = await begun(tmp_path)
    rig.two.silent = True
    begin = rig.two.begin
    rig.two.begin = lambda *args, **fields: (begin("the bill"), begin(*args, **fields))[1]
    await refused(rig)
    assert len(rig.two.rows) == 2 and rig.two.acts == []


@on_a_loop
async def test_one_that_somebody_else_begins_there_meanwhile(tmp_path):
    """Listed first, in the same folder: the session is the one its CLI named, later."""
    rig = await begun(tmp_path)
    begin = rig.two.begin

    def both(*args, **fields):
        """Theirs is there at once, ours a while later."""
        begin("the bill")
        rig.two.late = 4
        return begin(*args, **fields)
    rig.two.begin = both
    new = await rig.carry()
    assert own_row(new).key == rig.two.rows[-1].key and len(rig.two.rows) == 2
    assert not any(verb == "delete" for verb, _ in rig.two.acts)


# ---- after an end of the app in the middle --------------------------------------------------------------------------

async def _cut_short(tmp_path, *names: str, before: tuple[str, ...] = ()) -> "tuple[Two, Two]":
    """An app that ended with a move under way: the first session was stopped, the other account's CLI had begun those
    of `names` since, and those of `before` had begun earlier."""
    rig = await begun(tmp_path / "1")
    row = rig.drawn()[0]
    for name in before:
        rig.two.begin(name)
    await rig.clock.advance(60)
    rig.adapters.carry.kept = Kept(Under(OLD, conversation_of(row), WORK, row.cwd, "/one/first.jsonl", True,
                                         int(rig.clock.now() * 1000), "the bill", (), sent=True))
    await rig.clock.advance(5)
    for name in names:
        rig.two.begin(name)
    await rig.one.act("stop", own_row(row))
    return rig, Two(tmp_path / "2", rig)


async def _quiet(rig: Two) -> None:
    """The start went on to its end."""
    for _ in range(60):
        for _ in range(20):
            await asyncio.sleep(0)
        await rig.clock.advance(1.0)
    await rig.read()


@on_a_loop
async def test_the_next_start_waits_for_one_that_comes_late(tmp_path):
    """Its CLI was starting it as the app ended: the first is not started again beside it."""
    rig, again = await _cut_short(tmp_path)
    rig.two.late, rig.two.clock = 8, rig.clock                               # begun by the run that ended
    rig.two.begin("the bill")
    await again.begin()
    await _quiet(again)
    assert [row.key.split("/")[0] for row in again.drawn()] == [WORK] and again.alive() == 1
    assert rig.one.acts[-1][0] == "stop"


@on_a_loop
async def test_the_next_start_ends_it(tmp_path):
    """One row from the first list on, that says it moves; then the one that came."""
    _, again = await _cut_short(tmp_path, "the bill")
    await again.begin()
    assert [(row.key, row.moving) for row in again.drawn()] == [(OLD, True)]
    assert await refused(again) == ONE_AT_A_TIME
    await _quiet(again)
    assert [row.key.split("/")[0] for row in again.drawn()] == [WORK] and again.alive() == 1


@on_a_loop
async def test_the_first_was_started_again_meanwhile(tmp_path):
    """In a terminal, as the app was closed: it ends before the other takes its place."""
    rig, again = await _cut_short(tmp_path, "the bill")
    await rig.one.act("restart", rig.one.rows[0])
    await again.begin()
    await _quiet(again)
    assert again.alive() == 1 and again.one.rows[0].pid is None and len(again.drawn()) == 1


@on_a_loop
async def test_the_next_start_takes_it_back(tmp_path):
    """Nothing of it came: another name, or one that began before, is somebody else's."""
    _, again = await _cut_short(tmp_path, "theirs", before=("the bill",))
    await again.begin()
    await _quiet(again)
    assert again.one.rows[0].pid is not None and OLD in {row.key for row in again.drawn()}
    assert {row.pid is not None for row in again.two.rows} == {True} and len(again.two.rows) == 2


@on_a_loop
async def test_an_account_that_was_forgotten_meanwhile(tmp_path):
    """Nothing to end, and the next move is free."""
    rig, again = await _cut_short(tmp_path)
    kept = rig.adapters.carry.kept
    again.adapters.carry.kept = Kept(replace(kept.under, to="gone"))
    await again.begin()
    assert not again.drawn()[0].moving and not again.carrying.uses(HOME_ONE)
    await again.carry()


# ---- a folder that is not trusted there -----------------------------------------------------------------------------

async def _asked(rig: Two, answer: int):
    """The move of the selected session, whose folder the other account asks about, answered with `answer`."""
    rig.hub.apply(lambda view: select(view, OLD))
    rig.join()
    rig.two.outcomes["run"] = (1, "", UNTRUSTED)
    line = []

    async def launch(command, env):
        """The CLI's question in the pane; a yes begins the session."""
        line.append(command)
        if answer == 0:
            rig.two.begin("the bill", command.cwd)
        return answer
    rig.terminal.launch = launch
    task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(WORK, ""), False))
    return task, line


@on_a_loop
async def test_a_folder_is_asked_about_in_the_pane_and_the_move_goes_on(tmp_path):
    """The same line, where a person answers."""
    rig = await begun(tmp_path)
    task, line = await _asked(rig, 0)
    new = await rig.until(task)
    assert line == rig.two.lines[-1:] and rig.drawn()[0].key == new.key


@on_a_loop
async def test_a_no_or_another_selection_takes_it_back(tmp_path):
    """Not trusted: the first is here as it was."""
    rig = await begun(tmp_path)
    task, _ = await _asked(rig, 1)
    with pytest.raises(NotMoved, match="was not told to trust"):
        await rig.until(task)
    as_it_was(rig)
    rig.hub.apply(lambda view: select(view, None))
    assert "asks whether you trust" in await refused(rig)
    as_it_was(rig)


@on_a_loop
async def test_the_page_that_asked_may_go(tmp_path):
    """Its request is cancelled: the move goes on to its end."""
    rig = await begun(tmp_path)
    task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(WORK, ""), False))
    await asyncio.sleep(0)
    task.cancel()
    for _ in range(30):
        await asyncio.sleep(0)
        await rig.clock.advance(1.0)
    assert rig.drawn()[0].key.startswith(WORK) and rig.alive() == 1
