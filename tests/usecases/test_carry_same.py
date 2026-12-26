"""A conversation goes on under another account as ITSELF (`usecases/carry`, `carry_same`), there and back: one id, one
row, one text; what is refused before anything is stopped; what is taken back; and what is said when it could not go
on as it stood.
"""
from __future__ import annotations

import asyncio
import random
from dataclasses import replace

import pytest

from ade.model.command_line import CliError, CliResult, CommandLine
from ade.model.same_conversation import MODES, Stood
from ade.model.source import conversation_of, full_key
from ade.model.view import select
from ade.usecases.carry import AtWork, NotMoved
from ade.usecases.commands.table import PAGE_CALLER
from ade.usecases.history import hidden
from tests.usecases.carry_rig import HOME_ONE, WORK, on_a_loop
from tests.usecases.same_rig import One
from tests.usecases.test_carry_any_moment import _after, _Frozen, _killed, _sound, _turns

HERE, THERE = full_key(HOME_ONE, "0000000a"), full_key(WORK, "0000000a")
BROKEN = CliError("no list", CliResult(CommandLine(("made-up",), "/"), 1, "", "no list"))


async def begun(tmp_path, **fields) -> One:
    """The app, started, with the one session, looked at."""
    rig = await One(tmp_path, **fields).begin()
    rig.join()
    rig.hub.apply(lambda view: select(view, HERE))
    return rig


async def refused(rig: One, **how) -> str:
    """The words a move ends with."""
    with pytest.raises(NotMoved) as said:
        await rig.carry(**how)
    return str(said.value)


def one_of_it(rig: One, at: str, alive: int = 1) -> None:
    """One row, one process at most, never two at any read, and nothing left under way."""
    assert [row.key for row in rig.drawn()] == [at] and not rig.drawn()[0].moving
    assert (rig.alive(), rig.twice) == (alive, 0) and rig.adapters.carry.kept.under is None
    assert max(alive for alive, _ in rig.seen) <= 1 and {drawn for _, drawn in rig.seen[2:]} <= {1}


@on_a_loop
async def test_there_and_back_twice_it_is_one_conversation(tmp_path):
    """The same id, the same row in its place, nothing in the History, and each side has the other's words."""
    rig = await begun(tmp_path)
    await rig.sessions.record_of(HERE).label(rig.talk, "the bill, mended")
    await rig.sessions.record_of(HERE).pin(rig.talk, True)
    first = rig.drawn()[0].started_at
    for turn in range(2):
        for to, at, account in ((WORK, THERE, rig.two), (HOME_ONE, HERE, rig.one)):
            new = await rig.carry(to=to)
            assert new.key == at == rig.hub.view.selected and new.session_id == rig.talk
            one_of_it(rig, at)
            row = rig.drawn()[0]
            assert (row.label, row.first_started_at, row.state) == ("the bill, mended", first, "done")
            assert rig.sessions.record_of(at).entry(rig.talk).pinned_at is not None
            assert hidden(rig.sessions) == ()                                # not even the row that is left
            account.says(rig.talk, f"{to} {turn}")
    assert rig.one.same.texts[rig.talk] is rig.two.same.texts[rig.talk]
    assert rig.one.same.texts[rig.talk] == ["one", "two 0", "one 0", "two 1", "one 1"]
    assert [line.argv[1:] for line in rig.two.lines] == [("go", rig.talk, "default"), ("go", rig.talk)]
    assert [line.argv[1:] for line in rig.one.lines] == [("go", rig.talk)] * 2
    assert len(rig.one.rows) == len(rig.two.rows) == 1 and ("helped", rig.talk) in rig.two.same.done
    assert [fields["outcome"] for kind, fields in rig.log.events if kind == "carry"] == ["moved", "helpers"] * 4
    again = await One(tmp_path / "again", rig).begin()                       # and the next start draws it so too
    assert [(row.key, row.label) for row in again.drawn()] == [(HERE, "the bill, mended")]


@pytest.mark.parametrize("keeps", (False, True), ids=("an empty row", "one that holds something"))
@pytest.mark.parametrize("kept", ["default", "plan", "bypassPermissions", None])
@pytest.mark.parametrize("stands", MODES)
@on_a_loop
async def test_never_in_silence_with_another_mode(tmp_path, stands, kept, keeps):
    """On the way back the row there was kept in one mode and the conversation stands in another: it begins as it
    stands, or, where the row may not be taken away, one line says which it is."""
    rig = await begun(tmp_path)
    await rig.carry()
    rig.one.same.kept["0000000a"] = Stood(kept, None, None, "/home/user/project-1", keeps)
    rig.two.same.stands[rig.talk] = Stood(stands, None, None, "/home/user/project-1")
    await rig.carry(to=HOME_ONE)
    one_of_it(rig, HERE)
    note, mode = rig.hub.state()["terminal"]["note"], rig.one.same.kept["0000000a"].mode
    if keeps:                                                                # its person's files are never taken away
        assert ("delete", "0000000a") not in rig.one.acts and mode == kept
    assert mode == stands or f"it was in «{MODES[stands]}». Shift+Tab changes it." in note
    assert (note is None) == (mode == stands)


# ---- refused before anything is stopped -----------------------------------------------------------------------------

@on_a_loop
async def test_one_that_runs_there_too_is_refused_first(tmp_path):
    """Of any kind, also in a terminal; nothing is stopped."""
    for kind in ("background", "interactive"):
        rig = await begun(tmp_path / kind)
        rig.two.same.texts[rig.talk] = rig.one.same.texts[rig.talk]
        rig.two.rows = (replace(rig.one.rows[0], kind=kind, key="other", pid=77),)
        assert "it runs with Made-up CLI just now" in await refused(rig)
        assert rig.one.acts == rig.two.acts == [] and rig.two.lines == []


@on_a_loop
async def test_two_versions_are_both_left(tmp_path):
    """Neither holds the other: said, with nothing stopped, replaced or put aside."""
    rig = await begun(tmp_path)
    rig.two.same.texts[rig.talk] = ["one", "another"]
    rig.one.same.texts[rig.talk].append("two")
    assert "there are two versions of this conversation" in await refused(rig)
    assert rig.one.acts == [] and rig.two.same.texts[rig.talk] == ["one", "another"]
    one_of_it(rig, HERE)


@pytest.mark.parametrize("fields", ({"status": "busy"}, {"state": "working"}), ids=("busy", "working, idle"))
@on_a_loop
async def test_a_command_it_left_running_is_asked_about(tmp_path, fields):
    """Its turn may be over and its command not."""
    rig = await begun(tmp_path, **fields)
    with pytest.raises(AtWork):
        await rig.carry()
    assert rig.one.acts == []
    await rig.carry(stop=True)
    one_of_it(rig, THERE)


@pytest.mark.parametrize("fails", (False, True), ids=("goes", "is taken back"))
@pytest.mark.parametrize("first", ("carry", "delete"))
@pytest.mark.parametrize("back", (False, True), ids=("there", "on the way back"))
@on_a_loop
async def test_a_delete_in_the_instant_of_a_move(tmp_path, back, first, fails):
    """The two presses meet: what was deleted is gone, in both accounts, and nothing of it runs."""
    rig = await begun(tmp_path)
    if back:
        await rig.carry()
    at, to, comes = (THERE, HOME_ONE, rig.one) if back else (HERE, WORK, rig.two)
    comes.same.parts = fails
    presses = {"carry": lambda: rig.table.call("carry", {"session": at, "source": to, "stop": True}, PAGE_CALLER),
               "delete": lambda: rig.table.call("delete", {"session": at}, PAGE_CALLER)}
    tasks = {}
    for name in (first, *(presses.keys() - {first})):
        tasks[name] = asyncio.ensure_future(presses[name]())
    deleted = await rig.until(tasks["delete"])
    await rig.until(tasks["carry"])
    await _turns(rig, 400)
    await rig.read()
    assert deleted["ok"], deleted
    assert rig.drawn() == [] and rig.one.rows == rig.two.rows == () and rig.twice == 0


# ---- taken back -----------------------------------------------------------------------------------------------------

@on_a_loop
async def test_a_copy_is_ended_and_the_move_taken_back(tmp_path):
    """Its CLI began another conversation: that one goes, and nobody sees it."""
    rig = await begun(tmp_path)
    rig.two.copies = True
    assert "began a copy of it instead; the copy was ended" in await refused(rig)
    assert rig.two.rows == () and [verb for verb, _ in rig.two.acts] == ["stop", "delete"]
    one_of_it(rig, HERE)


@pytest.mark.parametrize("words", ("ok", "", "session {talk} resumed", "began: {id}.", "went on as 0badf00d"))
@on_a_loop
async def test_the_facts_count_whatever_its_cli_answers(tmp_path, words):
    """Another release words its answer anew: it runs there and its text is there, so it went on, there and back; and a
    copy is ended all the same."""
    rig = await begun(tmp_path)
    for account in (rig.one, rig.two):
        account.words = words
    await rig.carry()
    one_of_it(rig, THERE)
    await rig.carry(to=HOME_ONE)
    one_of_it(rig, HERE)
    if words == "ok":                                                        # it names nobody: its name tells the copy
        rig.two.copies = True
        rig.two.rows = ()
        assert "began a copy of it instead; the copy was ended" in await refused(rig)
        assert rig.two.rows == ()
        one_of_it(rig, HERE)


@pytest.mark.parametrize("back", (False, True), ids=("there", "on the way back"))
@on_a_loop
async def test_a_text_that_parts_is_taken_back(tmp_path, back):
    """The account put its name aside: its session ends, and the other goes on where it was."""
    rig = await begun(tmp_path)
    if back:
        await rig.carry()
    leaves, comes, to, at = (rig.two, rig.one, HOME_ONE, THERE) if back else (rig.one, rig.two, WORK, HERE)
    comes.same.parts = True
    assert "did not take the conversation up" in await refused(rig, to=to)
    assert comes.acts[-1][0] == "stop" and leaves.acts[-1][0] == "restart"
    one_of_it(rig, at)
    comes.same.parts = False                                                 # and the next try finds nothing in its way
    await rig.carry(to=to)
    one_of_it(rig, THERE if at == HERE else HERE)


@on_a_loop
async def test_a_disk_that_refuses_the_name_changes_nothing(tmp_path):
    """No place for it: here as it was."""
    rig = await begun(tmp_path)
    rig.two.same.gone = "no space left"
    assert await refused(rig) == "Not moved: the disk is full: free some space. It is here as it was; try again in a moment."
    assert rig.two.lines == []
    one_of_it(rig, HERE)


@on_a_loop
async def test_what_was_said_there_comes_along_when_it_is_taken_back(tmp_path):
    """On a volume with no links the text there is the longer one."""
    rig = await begun(tmp_path)
    rig.two.same.links = False
    whole = rig.two.same.whole

    async def parted(talk):
        """A line is written there, and then something is wrong."""
        rig.two.same.texts[talk].append("there")
        await whole(talk)
        return False
    rig.two.same.whole = parted
    await refused(rig)
    assert rig.one.same.texts[rig.talk] == ["one", "there"]
    one_of_it(rig, HERE)


# ---- the app ends anywhere ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("back", (False, True), ids=("there", "on the way back"))
@pytest.mark.parametrize("ran", (True, False), ids=("alive", "at rest"))
@pytest.mark.parametrize("late", (0, 9), ids=("at once", "late"))
@on_a_loop
async def test_an_end_of_the_app_at_any_moment(tmp_path, ran, late, back):
    """Killed after each number of turns of its loop: the next start ends the move, or takes it back."""
    ends = set()
    for turns in range(0, 190, 2):
        rig = await One(tmp_path / f"{turns}", **({} if ran else {"pid": None, "status": None})).begin()
        if back:
            await rig.carry()
            if not ran:
                await rig.lifecycle.stop(rig.drawn()[0])
                await rig.read()
        rig.one.late = rig.two.late = late
        disk = _Frozen(rig)
        task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(HOME_ONE if back else WORK, ""), True))
        await _turns(rig, turns)
        disk.stop()
        await _killed(task)
        disk.back()
        again = await One(tmp_path / f"{turns}-again", rig).begin()
        await _turns(again, 1200)
        await again.read()
        _sound(rig), _sound(again)
        assert len(again.drawn()) == 1 and not again.drawn()[0].moving and again.adapters.carry.kept.under is None
        went = again.drawn()[0].key.startswith(HOME_ONE if back else WORK)
        assert again.alive() == int(ran or went) and again.twice == rig.twice == 0
        assert hidden(again.sessions) == ()
        ends.add(went)
    assert ends == {True, False}                                             # both: taken back, and ended


@pytest.mark.parametrize("seed", range(40))
@on_a_loop
async def test_any_presses_and_restarts(tmp_path, seed):
    """Presses on either account, steps that fail, ends of the app: one conversation, never two programs in it, and
    every word that was said in it still there."""
    dice, said = random.Random(seed), ["one"]
    rig = await One(tmp_path / "0").begin()
    rig.one.same.links = rig.two.same.links = dice.random() < 0.5
    for step in range(8):
        for account in (rig.one, rig.two):
            fails = [verb for verb in ("stop", "run", "restart") if dice.random() < 0.15]
            account.outcomes = {verb: (1, "", "it fails") for verb in fails}
            account.late, account.silent = dice.choice((0, 0, 2, 4)), dice.random() < 0.3
            account.copies, account.same.parts = dice.random() < 0.15, dice.random() < 0.15
            if account.copies:                                               # one that cannot be ended is said, and stays
                account.outcomes.pop("stop", None)
        tasks = [asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(dice.choice((HOME_ONE, WORK)), ""),
                                                          dice.random() < 0.7)) for _ in range(dice.choice((1, 1, 2)))]
        await _turns(rig, dice.randrange(0, 400))
        if dice.random() < 0.4:
            disk = _Frozen(rig)
            disk.stop()
            await _killed(*tasks)
            disk.back()
            _sound(rig)
            rig = One(tmp_path / f"{step + 1}", rig)
            await rig.begin()
        await _turns(rig, 1200)
        await asyncio.gather(*tasks, return_exceptions=True)
        await rig.read()
        _sound(rig)
        assert len(rig.drawn()) == 1 and rig.twice == 0, (seed, step)
        assert {conversation_of(row).split("/")[1] for row in rig.drawn()} == {rig.talk}
        account = rig.one if rig.drawn()[0].key.startswith(HOME_ONE) else rig.two
        account.outcomes = {}
        if not rig.alive():                                                  # as a click on it would do
            await rig.lifecycle.restart(rig.drawn()[0])
            await rig.read()
        assert rig.alive() == 1, (seed, step)
        account.says(rig.talk, f"word {step}")
        said.append(f"word {step}")
        assert account.same.texts[rig.talk] == said, (seed, step)


@on_a_loop
async def test_the_other_one_starts_only_once_the_process_itself_is_gone(tmp_path, monkeypatch):
    """Its list forgets the process first; and its CLI still says «already running» for a moment after that."""
    rig = await begun(tmp_path)
    told, acts, runs = [], rig.one.act, rig.two.run

    async def act(verb, row):
        """When it was stopped."""
        told.append(rig.clock.now())
        return await acts(verb, row)

    async def run(line):
        """When the other began."""
        told.append(rig.clock.now())
        return await runs(line)
    rig.one.act, rig.two.run = act, run
    monkeypatch.setattr("ade.launcher.hosted.alive", lambda pid, host: not told or rig.clock.now() < told[0] + 3.0)
    await rig.carry()
    assert len(told) == 2 and told[1] - told[0] >= 3.0 + 1.2, told
