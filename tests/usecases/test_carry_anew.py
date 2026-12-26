"""A session that came from another account and had no prompt since (`usecases/carry`): its CLI has nothing of it on the
disk and would open it empty, so that it is begun anew from what it came with; and what it came with is kept until then
(`usecases/removal`).
"""
from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from ade.model.groups import Group
from ade.model.record import Origin
from ade.model.session import drawn_words, tone_of
from ade.model.source import conversation_of, full_key, own_row
from ade.model.view import select
from ade.usecases.carry import NotMoved
from ade.usecases.commands.table import PAGE_CALLER
from tests.usecases.carry_rig import FIRST, HOME_ONE, WORK, Two, on_a_loop

OLD = full_key(HOME_ONE, FIRST)


class Unsent(Two):
    """Both CLIs write a file of a session that came only at its first prompt, as Claude Code does."""

    def __init__(self, root, before=None, **fields):
        """The first session has one."""
        super().__init__(root, before, **fields)
        if before is None:
            for account in (self.one, self.two):
                account.begin = self._unwritten(account, account.begin)

    @staticmethod
    def _unwritten(account, begin):
        """A session with no file."""
        def one(*args, **fields):
            """As it begins."""
            row = begin(*args, **fields)
            del account.files[row.session_id]
            return row
        return one


async def quiet(rig: Two, seconds: int = 12) -> None:
    """Everything that waits on the clock goes on; both lists are read."""
    for _ in range(seconds):
        for _ in range(20):
            await asyncio.sleep(0)
        await rig.clock.advance(1.0)
    await rig.read()


async def moved(tmp_path) -> Unsent:
    """The session is on the other account, in front, in a group and pinned; no prompt since."""
    rig = await Unsent(tmp_path).begin()
    rig.join()
    rig.hub.apply(lambda view: select(view, OLD))
    rig.sessions.groups.change([Group("group:1", "Bills", (conversation_of(rig.drawn()[0]),), 0.0)])
    await rig.sessions.record_of(OLD).pin(own_row(rig.drawn()[0]).session_id, True)
    await rig.carry()
    await quiet(rig)
    return rig


def ends(rig: Two) -> None:
    """Its CLI ends the process of one at rest, as Claude Code does after an hour."""
    rig.two.rows = tuple(replace(row, pid=None, status=None) for row in rig.two.rows)


def stands_anew(rig: Two, was) -> None:
    """One row, another session from the first file, with all that its person gave it; the empty one is nowhere."""
    [row] = rig.drawn()
    assert row.key.startswith(WORK) and row.key != was.key and row.pid is not None and rig.alive() == 1
    assert rig.two.lines[-1].argv[:3] == ("made-up", "carry", "/one/first.jsonl")
    entry = rig.sessions.record_of(row.key).entry(own_row(row).session_id)
    assert entry.origin == Origin(rig.origin, "/one/first.jsonl") and entry.pinned_at is not None
    assert row.first_started_at == was.first_started_at and row.label == was.label
    assert [group.members for group in rig.sessions.groups.all()] == [(conversation_of(row),)]
    assert rig.sessions.record_of(row.key).entry(own_row(was).session_id) is None
    assert rig.hub.view.selected == row.key and row.id in rig.ptys[-1].opened.argv
    assert not any(verb == "restart" for verb, _ in rig.two.acts)
    assert not any(was.id in pty.opened.argv for pty in rig.ptys[rig.panes:] if pty.opened)  # never opened empty


async def about_to(tmp_path):
    """The moved session with no process, and what it was."""
    rig = await moved(tmp_path)
    ends(rig)
    await rig.read()
    rig.panes, rig.origin = len(rig.ptys), full_key(HOME_ONE, rig.one.rows[0].session_id)
    return rig, rig.drawn()[0]


@pytest.mark.parametrize("how", ("now", "open"))
@on_a_loop
async def test_opened_after_its_process_ended_it_is_begun_anew(tmp_path, how):
    """A click, or the key."""
    rig, was = await about_to(tmp_path)
    assert (await rig.table.call("select", {"session": was.key, how: True}, PAGE_CALLER))["ok"]
    await quiet(rig)
    stands_anew(rig, was)


@on_a_loop
async def test_passing_over_it_begins_nothing(tmp_path):
    """An arrow."""
    rig, was = await about_to(tmp_path)
    lines = len(rig.two.lines)
    await rig.table.call("select", {"session": was.key}, PAGE_CALLER)
    await quiet(rig)
    assert [row.key for row in rig.drawn()] == [was.key] and len(rig.two.lines) == lines and rig.alive() == 0


@pytest.mark.parametrize("lives", (True, False))
@on_a_loop
async def test_a_restart_begins_it_anew(tmp_path, lives):
    """Alive or not: its CLI's own restart would bring it up empty."""
    rig, was = await about_to(tmp_path)
    if lives:
        rig.two.rows = tuple(replace(row, pid=77, status="idle") for row in rig.two.rows)
        await rig.read()
    answer = await rig.until(asyncio.ensure_future(rig.table.call("restart", {"session": was.key}, PAGE_CALLER)))
    await quiet(rig)
    assert answer["ok"] and answer["result"]["key"] == rig.drawn()[0].key
    stands_anew(rig, was)


@on_a_loop
async def test_after_the_computer_was_off(tmp_path):
    """No list has it any more, and the app is new: the record says what it came with, and a click wakes it so."""
    rig, was = await about_to(tmp_path / "1")
    rig.two.rows = ()
    again = await Unsent(tmp_path / "2", rig).begin()
    again.join()
    await quiet(again)
    [row] = again.drawn()
    assert row.recorded and row.key == was.key
    assert (await again.table.call("select", {"session": row.key, "now": True}, PAGE_CALLER))["ok"]
    again.panes, again.origin = 0, rig.origin
    await quiet(again)
    stands_anew(again, was)


@on_a_loop
async def test_from_the_history(tmp_path):
    """Hidden, then restored."""
    rig, was = await about_to(tmp_path)
    assert (await rig.table.call("hide", {"session": was.key}, PAGE_CALLER))["ok"]
    assert rig.drawn() == []
    await rig.sessions.record_of(was.key).pin(own_row(was).session_id, True)
    assert (await rig.table.call("restore", {"session_id": conversation_of(was)}, PAGE_CALLER))["ok"]
    await quiet(rig)
    [row] = rig.drawn()
    assert row.key != was.key and row.pid is not None and rig.two.lines[-1].argv[2] == "/one/first.jsonl"


@on_a_loop
async def test_once_a_prompt_was_sent_it_is_as_any_other(tmp_path):
    """Its CLI has a file of its own of it: opened by its own line."""
    rig, was = await about_to(tmp_path)
    rig.two.files[own_row(was).session_id] = "/two/its-own.jsonl"
    lines = len(rig.two.lines)
    assert (await rig.table.call("select", {"session": was.key, "now": True}, PAGE_CALLER))["ok"]
    await quiet(rig)
    assert len(rig.two.lines) == lines and was.id in rig.ptys[-1].opened.argv and rig.drawn()[0].key == was.key
    assert rig.sessions.record_of(was.key).entry(own_row(was).session_id).origin is None


@on_a_loop
async def test_one_that_cannot_be_begun_says_why_and_a_click_tries_again(tmp_path):
    """The row stays, asleep."""
    rig, was = await about_to(tmp_path)
    rig.two.outcomes["run"] = (1, "", "no room")
    await rig.table.call("select", {"session": was.key, "now": True}, PAGE_CALLER)
    await quiet(rig)
    card = rig.hub.state()["terminal"]["card"]
    assert "no room" in " ".join(card["lines"]) and [row.key for row in rig.drawn()] == [was.key] and rig.alive() == 0
    rig.two.outcomes = {}
    await rig.table.call("select", {"session": was.key, "now": True}, PAGE_CALLER)
    await quiet(rig)
    stands_anew(rig, was)


@on_a_loop
async def test_a_move_on_that_is_taken_back_begins_it_anew(tmp_path):
    """It lived, and was stopped for the move: its CLI's restart would bring it up empty."""
    rig = await moved(tmp_path)
    was = rig.drawn()[0]
    rig.panes, rig.origin = len(rig.ptys), full_key(HOME_ONE, rig.one.rows[0].session_id)
    rig.one.outcomes["run"] = (1, "", "no")
    with pytest.raises(NotMoved):
        await rig.carry(to=HOME_ONE)
    await quiet(rig)
    stands_anew(rig, was)


@on_a_loop
async def test_what_it_came_with_is_kept_until_its_first_prompt(tmp_path):
    """Neither forgotten nor cleared away, in words that name the other; then as any other."""
    rig = await moved(tmp_path)
    first = full_key(HOME_ONE, rig.one.rows[0].session_id)

    async def written(session_id):
        """Whether the other account's CLI has a file of it."""
        return session_id in rig.two.files
    rig.sessions.record_of(full_key(WORK, "")).written = written
    refused = (await rig.table.call("forget", {"session_id": first}, PAGE_CALLER))["error"]
    assert "the bill goes on with this conversation" in refused
    left = (await rig.table.call("forget-all", {}, PAGE_CALLER))["result"]
    assert left["forgotten"] == [] and [one["session_id"] for one in left["failed"]] == [first]
    assert not any(verb == "delete" for verb, _ in rig.one.acts) and rig.one.rows
    rig.two.files[rig.two.rows[-1].session_id] = "/two/its-own.jsonl"
    assert (await rig.table.call("forget", {"session_id": first}, PAGE_CALLER))["ok"] and rig.one.rows == ()


@on_a_loop
async def test_it_says_nothing_until_the_next_prompt(tmp_path):
    """Its CLI says that it waits for its first: it is at rest, as any."""
    rig = await moved(tmp_path)
    rig.two.rows = tuple(replace(row, state="blocked", waiting_for=None) for row in rig.two.rows)

    async def none(row):
        """No prompt in it."""
        return False
    rig.transcripts.has_prompt = none
    await rig.read()
    [row] = rig.drawn()
    assert (row.has_prompt, drawn_words(row), tone_of(row)) == (False, "", "dim")


@on_a_loop
async def test_what_a_program_calls_a_session_is_in_no_file(tmp_path):
    """Its own words for it go through no file of the app's, nor through the line; the name comes from its CLI again."""
    rig, secret, written = Two(tmp_path), "what the bill is about", []
    rig.one.rows = tuple(replace(row, name=secret, said_name=True) for row in rig.one.rows)
    keep = rig.adapters.carry.write

    async def write(kept):
        """Every version of the journal."""
        written.append(repr(kept))
        await keep(kept)
    rig.adapters.carry.write = write
    await rig.begin()
    new = await rig.carry()
    entry = rig.sessions.record_of(new.key).entry(own_row(new).session_id)
    assert len(written) > 2 and secret not in "".join(written) and secret not in repr(entry)
    assert secret not in " ".join(rig.two.lines[-1].argv) and entry.label is None
    rig.two.rows = tuple(replace(row, name=secret, said_name=True) for row in rig.two.rows)
    await rig.read()
    assert [row.name for row in rig.drawn()] == [secret]                     # as its CLI says it there
