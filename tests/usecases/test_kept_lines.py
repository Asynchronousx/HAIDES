"""The lines beside a terminal that wait for their person (`usecases/kept_lines`): on the disk until they were on the
screen, there again after a new start, and gone with a press."""
from __future__ import annotations

import asyncio

from ade.model.claude.entry import row_from_entry
from ade.model.source import full_key, own_row
from ade.model.view import select
from ade.usecases.kept_lines import MOST, KeptLines
from tests.fakes.lines_file import FakeLinesFile
from tests.fakes.log import FakeLog
from tests.usecases.carry_rig import WORK, on_a_loop
from tests.usecases.rig import entry
from tests.usecases.same_rig import One
from tests.usecases.test_carry_same import HERE, THERE, begun

OTHER = full_key("one", "0000000f")
LINE = "it stands in «accept edits» again"


async def _settled(rig) -> None:
    """The write that nobody waits for."""
    await rig.terminal.kept.flushed()


@on_a_loop
async def test_a_line_that_nobody_saw_is_there_after_a_new_start(tmp_path):
    """Another session is in front; the app ends; then the line is on the screen, and only this run has it."""
    rig = await begun(tmp_path)
    rig.one.rows += (own_row(row_from_entry(entry("0000000f", name="another"))),)
    await rig.read()
    rig.hub.apply(lambda view: select(view, OTHER))
    await rig.terminal.attach(next(row for row in rig.sessions.rows() if row.key == OTHER))
    rig.terminal.keep_note(HERE, LINE)
    await _settled(rig)
    assert rig.adapters.lines.lines == {HERE: LINE}
    again = await One(tmp_path / "again", rig).begin()
    assert again.terminal.kept == {HERE: LINE}
    page, _ = again.join(on_screen=False)
    again.hub.apply(lambda view: select(view, HERE))
    await again.terminal.attach(next(row for row in again.drawn() if row.key == HERE))
    await _settled(again)
    assert LINE in again.hub.state()["terminal"]["note"] and again.adapters.lines.lines == {HERE: LINE}  # no window shows it
    again.terminal.report(page, "on_screen", True)
    await _settled(again)
    assert again.adapters.lines.lines == {} and again.terminal.kept == {HERE: LINE}
    assert again.terminal.retell() and again.terminal.kept == {}             # a press puts it away
    after = await One(tmp_path / "after", again).begin()
    assert after.terminal.kept == {}


@on_a_loop
async def test_one_that_was_put_away_or_is_found_anew_is_not_on_the_disk(tmp_path):
    """Each write is whole; the last word counts, whatever is under way."""
    store = FakeLinesFile({THERE: "an old one"})
    lines = KeptLines(store, FakeLog())
    lines.keep(THERE, "newer")
    await lines.load()
    assert lines == {THERE: "newer"}
    lines.keep(HERE, "both run", lasts=False)
    lines.keep(OTHER, LINE)
    await asyncio.sleep(0)                                                   # it is being written just now
    assert not lines.drop(OTHER, "another line") and lines.drop(OTHER, LINE) and not lines.drop(OTHER)
    await lines.flushed()
    assert store.lines == {THERE: "newer"} and lines == {THERE: "newer", HERE: "both run"}
    for number in range(MOST + 5):
        lines.keep(full_key(WORK, str(number)), LINE)
    await lines.flushed()
    assert len(store.lines) == MOST and THERE not in store.lines and len(lines) == MOST + 7


@on_a_loop
async def test_a_disk_that_refuses_is_said_and_asked_again(tmp_path):
    """This run knows the line all the same."""
    store, log = FakeLinesFile(), FakeLog()
    lines, store.unwritable = KeptLines(store, log), "no space left"
    lines.keep(HERE, LINE)
    await lines.flushed()
    assert lines == {HERE: LINE} and "lines.unwritten" in str(log.events)
    store.unwritable = None
    lines.keep(THERE, LINE)
    await lines.flushed()
    assert store.lines == {HERE: LINE, THERE: LINE}
