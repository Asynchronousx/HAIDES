"""Where a conversation of two accounts really runs (`usecases/carry_follow`): its row follows it, two of it are said,
and a text that parted after the arrival brings it back; and what the terminal's place says of a move (`carry_card`).
"""
from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace

import pytest

from ade.model.command_line import CliError, CliResult, CommandLine
from ade.model.source import full_key
from ade.model.pane import going_on
from ade.usecases.carry import NotMoved
from ade.usecases.carry_card import GoingCard
from ade.usecases.history import hidden
from ade.usecases.own import begun_outside
from tests.usecases.carry_rig import HOME_ONE, WORK, on_a_loop
from tests.usecases.same_rig import One
from tests.usecases.test_carry_same import HERE, THERE, begun


async def settles(rig: One, seconds: int = 4) -> None:
    """Some reads, with what they begin."""
    for _ in range(seconds):
        await rig.read()
        for _ in range(40):
            await asyncio.sleep(0)
        await rig.clock.advance(1.0)


def runs(account, pid: int | None, **fields) -> None:
    """Its session starts, or ends, behind the app's back."""
    account.rows = tuple(replace(row, pid=pid, **fields) for row in account.rows)


def pane(rig: One) -> dict:
    """The terminal's part of the page's state."""
    return rig.hub.state()["terminal"]


@on_a_loop
async def test_the_row_follows_it_to_the_account_where_it_was_started_again(tmp_path):
    """Its name, its pin and the selection with it; and not at all when that program only looks like it."""
    rig = await begun(tmp_path)
    await rig.sessions.record_of(HERE).label(rig.talk, "the bill, mended")
    await rig.carry()
    runs(rig.two, None, state="done")                                        # it rests there
    runs(rig.one, 41)                                                        # and somebody opens it in the first one
    await settles(rig)
    assert [(row.key, row.label) for row in rig.drawn()] == [(HERE, "the bill, mended")]
    assert rig.hub.view.selected == HERE and hidden(rig.sessions) == () and rig.twice == 0
    again = await One(tmp_path / "again", rig).begin()
    assert [row.key for row in again.drawn()] == [HERE]


@on_a_loop
async def test_a_terminal_that_has_it_counts_as_any_program(tmp_path):
    """Claude Code's `claude --resume` in the account that was left."""
    rig = await begun(tmp_path)
    await rig.carry()
    runs(rig.two, None, state="done")
    rig.one.rows += (replace(rig.one.rows[0], key="p41", kind="interactive", id=None, pid=41),)
    await settles(rig)
    shown = {row.key: row for row in rig.sessions.shown_rows()}              # as that account alone would show it
    assert set(shown) == {HERE, full_key(HOME_ONE, "p41")} and hidden(rig.sessions) == ()
    assert "just now: end it there first" in await rig.backend.lifecycle.one_alive.barred(shown[HERE])


@on_a_loop
async def test_one_that_runs_in_both_says_so_until_one_has_ended(tmp_path):
    """On the row, what it is and what to do, and beside its terminal; it counts among those that need their person."""
    rig = await begun(tmp_path)
    await rig.carry()
    runs(rig.one, 41)
    await settles(rig)
    [row] = rig.drawn()
    page = rig.hub.state()["rows"][0]
    after = await One(tmp_path / "again", rig).begin()                       # the next start of the app too
    await settles(after)
    also = f"also runs under \u00ab{rig.one.source.label}\u00bb: stop one of them"
    assert after.hub.state()["rows"][0]["words"] == also
    assert (row.key, page["words"], page["orange"], page["group"]) == (THERE, also, True, "needs_you")
    assert page["hint"].startswith("needs you: it also runs under") and "neither of the two hears" in pane(rig)["note"]
    assert rig.hub.state()["need_you"] == 1
    rig.one.watch, rig.two.watch, reads = rig.count, rig.count, len(rig.seen)
    await rig.read()
    for _ in range(40):
        await asyncio.sleep(0)
    assert len(rig.seen) == reads + 2                                        # known: no list is read a second time
    with pytest.raises(NotMoved, match="runs with"):
        await rig.carry(to=HOME_ONE, stop=True)
    runs(rig.one, None)
    await settles(rig)
    assert rig.hub.state()["rows"][0]["words"] != also and not pane(rig)["note"]
    runs(rig.one, 41)
    await settles(rig)
    runs(rig.two, None, state="done")                                        # this time the other one ends
    await settles(rig)
    assert [row.key for row in rig.drawn()] == [HERE] and rig.terminal.kept == {}


@on_a_loop
async def test_what_is_found_anew_at_each_start_is_not_on_the_disk(tmp_path):
    """Nobody looks: that it runs in both is said again by the next start, or is so no more."""
    rig = await One(tmp_path).begin()
    await rig.carry()
    runs(rig.one, 41)
    await settles(rig)
    await rig.terminal.kept.flushed()
    assert "also runs under" in rig.terminal.kept[THERE] and rig.adapters.lines.lines == {}


@on_a_loop
async def test_two_versions_of_one_id_are_two_rows(tmp_path):
    """One that went on by itself in the account it left, with a text of its own, is not hidden behind the other."""
    rig = await begun(tmp_path)
    await rig.carry()
    rig.one.same.texts[rig.talk] = ["another"]
    runs(rig.one, 41)
    await settles(rig)
    assert {row.key for row in rig.drawn()} == {HERE, THERE}


@pytest.mark.parametrize("ended", (True, False), ids=("it rests there", "it runs there"))
@on_a_loop
async def test_an_older_copy_never_takes_the_row(tmp_path, ended):
    """Two disks: a program takes the copy up that was left. What the row has shown stays its own; the older one has a row
    that says what it is, also at the next start, and goes without the other."""
    rig = await begun(tmp_path)
    rig.one.same.links = rig.two.same.links = False
    await rig.carry()
    rig.two.says(rig.talk, "two")
    if ended:
        runs(rig.two, None, state="done")
    runs(rig.one, 41)
    await settles(rig)
    for one in (rig, await One(tmp_path / "again", rig).begin()):
        await settles(one)
        named = {row.key: row.label or row.name for row in one.drawn()}
        assert named == {THERE: "the bill", HERE: "the bill · from an earlier point"} and hidden(one.sessions) == ()
    assert {row.key for row in rig.drawn() if begun_outside(rig.sessions, row)} == {HERE}  # another program began that one
    assert "goes on here from an earlier point" in rig.terminal.kept[HERE] and set(rig.terminal.kept) == {HERE}
    assert rig.hub.view.selected == THERE and rig.two.same.texts[rig.talk] == ["one", "two"]
    runs(rig.one, None, state="done")
    runs(rig.two, None, state="done")
    await settles(rig)
    older = next(row for row in rig.drawn() if row.key == HERE)
    assert (await rig.lifecycle.delete(older)).deleted
    await settles(rig)
    assert [row.key for row in rig.drawn()] == [THERE] and rig.two.acts == []


@on_a_loop
async def test_a_copy_that_lacks_nothing_is_followed(tmp_path):
    """Two disks, and nothing was said since the move: the row goes where it runs."""
    rig = await begun(tmp_path)
    rig.one.same.links = rig.two.same.links = False
    await rig.carry()
    runs(rig.two, None, state="done")
    runs(rig.one, 41)
    await settles(rig)
    assert [row.key for row in rig.drawn()] == [HERE] and rig.terminal.kept == {}


@on_a_loop
async def test_a_text_that_cannot_be_read_changes_no_row(tmp_path):
    """Nobody knows whether it lacks something: the row stays, and the next read asks again."""
    rig = await begun(tmp_path)
    await rig.carry()
    runs(rig.two, None, state="done")
    runs(rig.one, 41)
    holds = rig.one.same.holds

    async def unread(file):
        """The disk gives no answer."""
        raise OSError("no answer")
    rig.one.same.holds = unread
    await settles(rig)
    assert [row.key for row in rig.drawn()] == [THERE]
    rig.one.same.holds = holds
    await settles(rig)
    assert [row.key for row in rig.drawn()] == [HERE]


@pytest.mark.parametrize("at_work", (False, True), ids=("at rest", "at work"))
@on_a_loop
async def test_a_text_that_parts_after_the_arrival_brings_it_back(tmp_path, at_work):
    """Its CLI wrote a file of its own there: back it goes, or it is said while a turn is under way."""
    rig = await begun(tmp_path)
    await rig.carry()
    rig.two.same.parts = True
    if at_work:
        runs(rig.two, 9010, state="working", status="busy")
    await settles(rig, 12)
    at = THERE if at_work else HERE
    assert [row.key for row in rig.drawn()] == [at] and rig.twice == 0 and rig.alive() == 1
    said = pane(rig)["note"]
    assert ("nothing more was changed: end it there before" if at_work else "it goes on here again, whole") in said


@on_a_loop
async def test_it_is_looked_at_once_more_when_its_person_leaves_it(tmp_path):
    """Long after the arrival."""
    rig = await begun(tmp_path)
    await rig.carry()
    await settles(rig, 12)
    looks = rig.two.same.done.count(("whole", rig.talk))
    rig.two.same.parts = True
    await settles(rig, 2)
    assert rig.two.same.done.count(("whole", rig.talk)) == looks             # nobody asks at every read
    for told in rig.sessions._followers._moved:                              # as a click on another row
        told(rig.drawn()[0])
        told(None)
    await settles(rig, 6)
    assert [row.key for row in rig.drawn()] == [HERE]


@on_a_loop
async def test_the_place_says_one_card_until_the_terminal_has_drawn(tmp_path):
    """One title from the press on, with the moment of the press, and nothing of it left; the same on the way back."""
    rig = await begun(tmp_path)
    seen, put = [], rig.hub.put
    rig.hub.put = lambda part, value: (seen.append(value["card"]) if part == "terminal" else None, put(part, value))[1]
    for to, label in ((WORK, rig.two.source.label), (HOME_ONE, rig.one.source.label)):
        seen.clear()
        pressed = int(rig.clock.now() * 1000)
        await rig.carry(to=to)
        cards = [card for card in seen if card]
        assert cards and all(card == going_on(label, pressed) for card in cards), cards
        await rig.clock.advance(4.0)
        assert pane(rig)["card"] is None


@on_a_loop
async def test_one_that_is_taken_back_says_so_and_no_card_stays(tmp_path):
    """Its terminal cannot open again either: its place says what is so, and not that something is under way."""
    rig = await begun(tmp_path)
    seen, put = [], rig.hub.put
    rig.hub.put = lambda part, value: (seen.append(value["card"]) if part == "terminal" else None, put(part, value))[1]

    async def no(line):
        """Neither CLI starts anything any more."""
        raise CliError(CliResult(line, 1, "", "no"))
    rig.one.run = rig.two.run = no
    acts = rig.one.act

    async def act(verb, row):
        """It stops, and does not start again."""
        return await acts(verb, row) if verb == "stop" else CliResult(CommandLine((), row.cwd), 1, "", "no")
    rig.one.act = act
    with pytest.raises(RuntimeError):
        await rig.carry()
    await rig.clock.advance(1.0)
    titles = list(dict.fromkeys(card["title"] for card in seen if card))
    assert f"Taking it back to {rig.one.source.label}…" in titles
    assert pane(rig)["card"]["title"] == "Asleep", titles


def test_the_first_account_is_called_by_its_name_too():
    """Its key is an empty one, which is no missing one."""
    one = SimpleNamespace(source=SimpleNamespace(cli_label="Claude Code", label="Claude Code", account="", number=1))
    said = []
    shows = SimpleNamespace(cover=lambda keys, card: said.append(card))
    card = GoingCard(SimpleNamespace(of=lambda key: one), lambda key: shows, SimpleNamespace(now=lambda: 1.5))
    card.begins("work/a", "")
    card.back("a")
    assert [one["title"] for one in said] == ["Going on with Claude Code…", "Taking it back to Claude Code…"]
    assert {one["since"] for one in said} == {1500}


@on_a_loop
async def test_a_session_that_only_came_is_not_called_asleep(tmp_path):
    """Its CLI may list it for a moment with no process. A press on it is no part of the move."""
    rig = await begun(tmp_path)
    card, row = going_on("the other", 1), replace(rig.drawn()[0], pid=None)
    rig.terminal.use_going(lambda key: card)
    for one in (row, replace(row, recorded=True)):
        await rig.terminal.attach(one, explicit=False)
        assert pane(rig)["card"]["title"] == card["title"]
    rig.terminal.use_going(lambda key: None)
    await rig.terminal.attach(row, explicit=False)
    assert pane(rig)["card"]["title"] == "Asleep"


@on_a_loop
async def test_a_move_that_is_refused_gives_the_terminal_back(tmp_path):
    """As it was: nothing was closed."""
    rig = await begun(tmp_path)
    await rig.terminal.attach(rig.drawn()[0], explicit=True)
    await rig.clock.advance(4.0)
    opened = len(rig.ptys)
    assert pane(rig)["card"] is None and opened
    rig.two.same.texts[rig.talk] = ["another"]
    with pytest.raises(RuntimeError, match="two versions"):
        await rig.carry()
    assert pane(rig)["card"] is None and len(rig.ptys) == opened


@on_a_loop
async def test_what_is_different_there_stays_said_until_it_is_pressed_away(tmp_path):
    """Whatever is looked at meanwhile."""
    rig = await begun(tmp_path)
    rig.terminal.keep_note(HERE, "it stands in another mode.")
    row = rig.drawn()[0]
    await rig.terminal.attach(row, explicit=True)
    assert pane(rig)["note"].startswith("it stands in another mode. Click to") and pane(rig)["note_click"] == "redraw"
    await rig.terminal.attach(None)
    assert not pane(rig)["note"]
    await rig.terminal.attach(row, explicit=True)
    assert pane(rig)["note"].startswith("it stands in another mode")
    assert rig.terminal.retell() and not pane(rig)["note"]
