"""One conversation is alive once (`usecases/carry_back`): what a move does when the other account's list cannot be read,
when the session it began is listed late or in another spelling of its folder, and when something of the app's own is
waking the first one as it is moved.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from ade.model.carry import Kept, Under
from ade.model.command_line import CliError, CliResult, CommandLine
from ade.model.source import conversation_of, full_key, own_row
from ade.model.view import select
from ade.usecases.carry import AtWork, NotMoved
from ade.usecases.commands.table import PAGE_CALLER
from tests.fakes.source import UNTRUSTED
from tests.usecases.carry_rig import FIRST, FOLDER, HOME_ONE, WORK, Two, on_a_loop

OLD = full_key(HOME_ONE, FIRST)
NO_LIST = CliError("no list", CliResult(CommandLine(("made-up",), "/"), None, "", "no list"))
ASLEEP = "Not moved: the other account does not answer. It sleeps here: a click wakes it, and then you can try again."


async def quiet(rig: Two, seconds: int = 30) -> None:
    """Everything that waits on the clock goes on for so long; both lists are read as the app reads them."""
    for second in range(seconds):
        for _ in range(20):
            await asyncio.sleep(0)
        await rig.clock.advance(1.0)
        if second % 5 == 0:
            await rig.read()


def silent_after(rig: Two) -> None:
    """The other account's CLI begins the session, and its list cannot be read from then on."""
    run = rig.two.run

    async def then_no_list(line):
        """As it does, and no list."""
        ran = await run(line)
        rig.two.error = NO_LIST
        return ran
    rig.two.run = then_no_list


async def asleep(tmp_path) -> Two:
    """A move whose outcome nobody knows: it was begun there, and that account's list is silent."""
    rig = await Two(tmp_path).begin()
    silent_after(rig)
    with pytest.raises(NotMoved) as words:
        await rig.carry()
    assert str(words.value) == ASLEEP
    return rig


@on_a_loop
async def test_a_list_that_cannot_be_read_never_starts_the_first_again(tmp_path):
    """Under way for two minutes, then asleep here; the one that came takes the place once it is seen."""
    rig = await Two(tmp_path).begin()
    silent_after(rig)
    task = asyncio.ensure_future(rig.carrying.carry(rig.drawn()[0], full_key(WORK, ""), False))
    await quiet(rig, 100)
    assert not task.done() and rig.drawn()[0].moving                         # nobody knows yet
    with pytest.raises(NotMoved, match="It sleeps here"):
        await rig.until(task)
    assert [(row.key, row.moving, row.pid) for row in rig.drawn()] == [(OLD, False, None)]
    assert rig.one.acts == [("stop", FIRST)] and not rig.carrying.uses(WORK)
    assert [late.to for late in rig.adapters.carry.kept.late] == [WORK]      # still looked for
    rig.two.error = None
    await quiet(rig)
    assert [row.key for row in rig.drawn()] == [full_key(WORK, rig.two.rows[0].key)] and rig.alive() == 1
    assert rig.adapters.carry.kept == Kept() and ("restart", FIRST) not in rig.one.acts


@on_a_loop
async def test_the_next_start_looks_on(tmp_path):
    """The app ends meanwhile: the next one finds it."""
    rig = await asleep(tmp_path / "1")
    left = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    for task in left:
        task.cancel()
    await asyncio.gather(*left, return_exceptions=True)
    again = await Two(tmp_path / "2", rig).begin()
    await quiet(again)
    assert again.adapters.carry.kept.late and again.drawn()[0].key == OLD    # it cannot be read yet
    again.two.error = None
    await quiet(again)
    assert again.drawn()[0].key.startswith(WORK) and again.alive() == 1 and not again.adapters.carry.kept.late


@on_a_loop
async def test_woken_by_its_person_meanwhile_both_stay_and_it_is_said(tmp_path):
    """Two rows then, each its own."""
    rig = await asleep(tmp_path)
    await rig.lifecycle.restart(rig.drawn()[0])                              # a person's own act
    rig.two.error = None
    await quiet(rig)
    assert {row.key.split("/")[0] for row in rig.drawn()} == {HOME_ONE, WORK} and rig.alive() == 2
    assert "also came to" in rig.hub.state()["terminal"]["note"]
    assert not rig.adapters.carry.kept.late


@on_a_loop
async def test_put_away_meanwhile_the_late_one_ends(tmp_path):
    """Its person hid it: nothing of it goes on anywhere."""
    rig = await asleep(tmp_path)
    assert (await rig.table.call("hide", {"session": OLD}, PAGE_CALLER))["ok"]
    rig.two.error = None
    await quiet(rig)
    assert rig.drawn() == [] and rig.alive() == 0


@on_a_loop
async def test_nothing_had_come(tmp_path):
    """The list is there again without it: the first sleeps on, and nothing is looked for."""
    rig = await asleep(tmp_path)
    rig.two.rows, rig.two.error = (), None
    await quiet(rig)
    assert [row.key for row in rig.drawn()] == [OLD] and rig.alive() == 0 and rig.adapters.carry.kept == Kept()


@on_a_loop
async def test_after_a_restart_with_a_silent_list(tmp_path):
    """The app ended after the line; the list is silent for three minutes of the next run."""
    rig = await Two(tmp_path / "1").begin()
    row = rig.drawn()[0]
    await rig.clock.advance(60)
    rig.adapters.carry.kept = Kept(Under(OLD, conversation_of(row), WORK, row.cwd, "/one/first.jsonl", True,
                                         int(rig.clock.now() * 1000), "the bill", (), sent=True))
    await rig.clock.advance(5)
    rig.two.begin("the bill")
    await rig.one.act("stop", own_row(row))
    rig.two.error = NO_LIST
    again = await Two(tmp_path / "2", rig).begin()
    await quiet(again, 180)
    assert again.alive() == 1 and again.one.rows[0].pid is None
    again.two.error = None
    await quiet(again)
    assert again.drawn()[0].key.startswith(WORK) and again.alive() == 1 and len(again.drawn()) == 1


@pytest.mark.parametrize("late", range(6))
@on_a_loop
async def test_a_yes_and_then_another_row(tmp_path, late):
    """The pane is left before the line has ended: its CLI had begun the session, listed a few reads later. It moved."""
    rig = await Two(tmp_path).begin()
    rig.hub.apply(lambda view: select(view, OLD))
    rig.join()
    rig.two.outcomes["run"] = (1, "Starting the service\n", UNTRUSTED)       # what a refused line prints names nobody

    async def launch(command, env):
        """The hang-up's code."""
        rig.two.late = late
        rig.two.begin("the bill", command.cwd)
        return 129
    rig.terminal.launch = launch
    new = await rig.carry()
    await quiet(rig)
    assert [row.key for row in rig.drawn()] == [new.key] and rig.alive() == 1 and ("restart", FIRST) not in rig.one.acts


@pytest.mark.parametrize("code, reads", ((None, 15), (1, 2)))
@on_a_loop
async def test_a_line_that_ends_badly_and_began_it_all_the_same(tmp_path, code, reads):
    """No answer in time, or a failure after the session was begun: it is there, a while later."""
    rig = await Two(tmp_path).begin()
    run = rig.two.run

    async def slow(line):
        """It says nothing of its session."""
        rig.two.late = reads
        return replace(await run(line), code=code, stdout="", stderr="it took too long")
    rig.two.run = slow
    new = await rig.carry()
    await quiet(rig)
    assert [row.key for row in rig.drawn()] == [new.key] and rig.alive() == 1


@on_a_loop
async def test_the_id_that_was_printed_counts_wherever_it_is_listed(tmp_path):
    """Its CLI writes the folder with its links followed."""
    rig = await Two(tmp_path).begin()
    begin = rig.two.begin
    rig.two.begin = lambda name, folder=FOLDER, **fields: begin(name, "/another/spelling", **fields)
    new = await rig.carry()
    assert [row.key for row in rig.drawn()] == [new.key] and rig.alive() == 1


@on_a_loop
async def test_a_link_to_the_folder_is_that_folder(tmp_path):
    """And when it printed none, the folder is the same with the link followed."""
    rig = Two(tmp_path)
    rig.one.rows = tuple(replace(row, cwd="/link") for row in rig.one.rows)
    rig.adapters.fs.links["/link"] = FOLDER
    rig.two.silent = True
    begin = rig.two.begin
    rig.two.begin = lambda name, folder=FOLDER, **fields: begin(name, FOLDER, **fields)
    await rig.begin()
    new = await rig.carry()
    assert [row.key for row in rig.drawn()] == [new.key] and rig.alive() == 1


@on_a_loop
async def test_a_folder_that_is_gone_is_refused_first(tmp_path):
    """Before anything is stopped."""
    rig = Two(tmp_path)
    rig.one.rows = tuple(replace(row, cwd="/gone") for row in rig.one.rows)
    await rig.begin()
    with pytest.raises(NotMoved, match="the folder '/gone' cannot be used"):
        await rig.carry()
    assert rig.one.acts == [] and rig.adapters.carry.writes == [] and rig.alive() == 1


class Wakes(Two):
    """An app whose `open` line starts a stopped session again, as `claude attach <id>` does; its CLI lists the process
    `slow` reads after the line began. A stop ends that too."""

    def __init__(self, root, slow, **fields):
        """Nothing asked yet."""
        self.slow, self.asked = slow, None
        super().__init__(root, **fields)
        self.one.watch = self.look
        act = self.one.act

        async def stops(verb, row):
            """Whatever was starting ends as well."""
            if verb == "stop":
                self.asked = None
            return await act(verb, row)
        self.one.act = stops

    def look(self) -> None:
        """A read of the first account's list."""
        if self.asked is not None:
            self.asked -= 1
            if self.asked < 0:
                self.asked = None
                self.one.rows = tuple(replace(row, pid=9100, status="idle") for row in self.one.rows)
        self.count()

    def _new_pty(self):
        """Told what is opened."""
        one = super()._new_pty()
        real = one.open

        async def opens(argv, *rest):
            """The CLI starts it."""
            await real(argv, *rest)
            if "open" in argv and FIRST in argv and self.one.rows[0].pid is None:
                self.asked = self.slow
        one.open = opens
        return one


@pytest.mark.parametrize("slow", range(5))
@on_a_loop
async def test_one_at_rest_clicked_and_moved_at_once(tmp_path, slow):
    """No process in the last read is not nothing to stop: the click is starting one."""
    rig = await Wakes(tmp_path, slow, pid=None, status=None).begin()
    rig.join()
    assert (await rig.table.call("select", {"session": OLD, "open": True}, PAGE_CALLER))["ok"]
    for _ in range(5):
        await asyncio.sleep(0)
    new = await rig.carry()
    await quiet(rig)
    assert ("stop", FIRST) in rig.one.acts and rig.alive() == 1 and [row.key for row in rig.drawn()] == [new.key]


@on_a_loop
async def test_a_turn_that_began_since_the_first_look_asks_again(tmp_path):
    """By itself, between the look and the stop: nobody has said that it may be cut short."""
    rig = await Two(tmp_path).begin()
    write = rig.adapters.carry.write

    async def and_begins(kept):
        """The move is written down, and the turn begins."""
        if kept.under is not None:
            rig.one.rows = tuple(replace(row, state="working", status="busy") for row in rig.one.rows)
        await write(kept)
    rig.adapters.carry.write = and_begins
    with pytest.raises(AtWork, match="is at work"):
        await rig.carry()
    assert rig.one.acts == [] and rig.alive() == 1 and not rig.drawn()[0].moving
    new = await rig.carry(stop=True)                                         # said now
    assert rig.drawn()[0].key == new.key


@on_a_loop
async def test_one_that_shows_its_process_a_read_later_is_not_taken_for_ended(tmp_path):
    """The first read after the stop has no process, the next has one that was starting: it is waited for to end."""
    rig, reads, lived = await Two(tmp_path).begin(), [], []
    act, run = rig.one.act, rig.two.run

    async def stops(verb, row):
        """It ends what is listed; what was starting is listed a read later, for two reads."""
        done = await act(verb, row)
        if verb == "stop":
            reads.extend((None, 7001, 7001, None))
        return done

    def next_read():
        """The list as that read finds it."""
        if reads:
            pid = reads.pop(0)
            rig.one.rows = tuple(replace(row, pid=pid) for row in rig.one.rows)

    async def begins(line):
        """What lives as the other account's line is given."""
        lived.append(rig.one.rows[0].pid)
        return await run(line)
    rig.one.act, rig.one.watch, rig.two.run = stops, next_read, begins
    await rig.carry()
    assert lived == [None] and rig.alive() == 1


@on_a_loop
async def test_nothing_came_is_said_after_two_reads_without_it(tmp_path):
    """The first of them may have begun before the session did."""
    rig, reads = await Two(tmp_path).begin(), []
    rig.two.outcomes["run"] = (1, "", "no")
    run = rig.two.run

    async def refuses(line):
        """Its answer; from then on the reads count."""
        ran = await run(line)
        rig.two.watch = lambda: reads.append("read")
        return ran
    act = rig.one.act

    async def acts(verb, row):
        """How often it was read when the first is started again."""
        reads.append(verb)
        return await act(verb, row)
    rig.two.run, rig.one.act = refuses, acts
    with pytest.raises(NotMoved):
        await rig.carry()
    assert reads[:4] == ["stop", "read", "read", "restart"]
