"""The open views together (`usecases/held_views`), over ptys that run nothing: one for a session, how many, which go,
how they are opened again. What the rule closes is in `tests/unit/model/test_held_rule.py`.
"""
import asyncio                                                               # the calls that wait

import pytest                                                                # the refusals

from ade.model.command_line import CommandLine                               # what is run
from ade.model.held.rule import MOST, REST_S                                 # how many, after how long
from ade.model.palette import BUILTIN, from_file                             # the colours of now
from ade.usecases.held_views import (APART_S, FIRST_WORD_S, LAST_END_S, LOOK_S, HeldViews,  # under test
                                     StillRuns)
from tests.fakes.clock import FakeClock                                      # a clock that waits
from tests.fakes.log import FakeLog                                          # what is said
from tests.fakes.pty_bridge import FakePty                                   # a pty that runs nothing

IDLE, WORKING = b"\x1b]7501;state=idle\x07", b"\x1b]7501;state=working\x07"  # what a program says


async def turns() -> None:
    """Let the loop do all it can without any time passing."""
    for _ in range(20):                                                      # more than a chain of these calls needs
        await asyncio.sleep(0)


def line(n: int, folder: "str | None" = None, program: str = "madeup") -> CommandLine:
    """A line for the session `n`, in a folder of its own unless one is given."""
    return CommandLine((f"/made/bin/{program}", "--session", str(n)), folder or f"/made/w{n}")


class World:
    """The views, their ptys in the order they were made, and what their source heard."""

    def __init__(self, size=(100, 30)):
        """None open. `size` is what the pages have."""
        self.ptys, self.clock, self.log, self.heard, self.size = [], FakeClock(), FakeLog(), [], size
        self.views = HeldViews(self.pty, self.clock, self.log, lambda: from_file(BUILTIN["haides"]), lambda: self.size)

    def pty(self) -> FakePty:
        """One more."""
        self.ptys.append(FakePty())
        return self.ptys[-1]

    async def open(self, n: int, kept: bool = True, *where: str):
        """The view of the session `n`; its source notes what it hears of it. `where`: its folder, and its program."""
        return await self.views.hold(f"x/{n}", line(n, *where), {"N": str(n)}, kept, self.told)

    def told(self, view) -> None:
        """Its source hears."""
        self.heard.append((view.key, view.said and view.said.state, view.alive))


def test_one_view_for_a_session():
    """It runs its own line at the size the pages have, is found by its row's key, and a second one is refused."""
    # Catches: two programs that write in one session; a view opened for the wrong row.
    async def run():
        world = World()
        view = await world.open(1)
        opened = world.ptys[0].opened
        assert (opened.argv, opened.cols, opened.rows, opened.env["N"]) == (line(1).argv, 100, 30, "1")
        assert world.views.get("x/1") is view and world.views.get("x/2") is None and world.views.count == 1
        with pytest.raises(ValueError, match="x/1"):
            await world.open(1)
        assert len(world.ptys) == 1
    asyncio.run(run())


@pytest.mark.parametrize("size", [(0, 0), (120, 0), (5000, 30)])
def test_a_size_no_terminal_has_is_replaced(size):
    """A window that is hidden gives nought: the view starts at the pane's own first size."""
    # Catches: no session at all while the window is minimised.
    async def run():
        world = World(size)
        await world.open(1)
        assert (world.ptys[0].opened.cols, world.ptys[0].opened.rows) == (120, 36)
    asyncio.run(run())


def test_one_that_does_not_start_is_not_there(monkeypatch):
    """The pty's own refusal reaches the source; the session has no view, and may be tried again."""
    # Catches: a row that can never be opened again after its folder was missing once.
    async def run():
        world = World()

        async def refused(*_args):                                           # the folder is gone
            raise FileNotFoundError("/made/w")
        with monkeypatch.context() as broken:
            broken.setattr(FakePty, "open", refused)
            with pytest.raises(FileNotFoundError):
                await world.open(1)
        assert world.views.get("x/1") is None and world.heard == []
        assert await world.open(1) is world.views.get("x/1")                 # the folder is back
    asyncio.run(run())


def test_its_source_hears_what_it_says_and_its_end():
    """Each change, by the view it is of; a program that ends by itself is forgotten before its source is told."""
    # Catches: a row that shows another session's state; the pane given a terminal whose program has ended.
    async def run():
        world = World()
        await world.open(1)
        await world.open(2)
        world.ptys[1].emit(WORKING)
        assert world.heard == [("x/2", "working", True)]
        world.ptys[1].end(0)
        assert world.heard[-1] == ("x/2", None, False) and world.views.get("x/2") is None
        assert world.views.get("x/1") is not None
        await world.open(2)                                                  # and it may be opened again
        assert world.views.count == 2
    asyncio.run(run())


def test_closing_is_a_hang_up_and_is_told_once():
    """No signal; the view is given to nobody from then on, and its source hears it once. One that is not open:
    nothing. A program that takes its time to end is told of as well, once."""
    # Catches: a server ended with the view of its session, a row that says «working» for ever.
    async def run():
        world = World()
        await world.open(1)
        await world.views.close("x/1")
        assert world.ptys[0].hung_up and not world.ptys[0].signalled and world.views.count == 0
        assert world.heard == [("x/1", None, False)]
        await world.views.close("x/1")
        assert len(world.heard) == 1
        await world.open(2)
        world.ptys[1].survives_hangup = True
        await world.views.close("x/2")
        assert world.heard[1:] == [("x/2", None, True)] and world.views.get("x/2") is None
        world.ptys[1].end(0)                                                 # some seconds later
        assert len(world.heard) == 2                                         # it was told
    asyncio.run(run())


def test_too_many_that_have_rested_are_closed():
    """Twelve at rest: after half an hour the four used longest ago go, by the timer alone; one at work, one whose
    session would end with it, one with words not sent and one that a page shows stay, though they are the oldest."""
    # Catches: a limit nobody looks at, memory that grows with every session of the day, an answer thrown away.
    async def run():
        world = World()
        for n in range(MOST + 4):                                            # one a second
            view = await world.open(n, kept=n != 1)
            world.ptys[n].emit(WORKING if n == 0 else IDLE)
            if n == 2:                                                       # a person has begun to write in it
                view.feed_pty(b"half a prompt")
            if n == 3:                                                       # and looks at this one
                view.on_output(lambda data: None)
            await world.clock.advance(1)
        await world.clock.advance(REST_S - 20)
        assert world.views.count == MOST + 4                                 # none has rested for so long
        await world.clock.advance(LOOK_S + 20)
        assert [n for n in range(MOST + 4) if world.views.get(f"x/{n}") is None] == [4, 5, 6, 7]
        assert [kind for kind, _ in world.log.events].count("held.trim") == 4
    asyncio.run(run())


def test_the_rule_looks_again_after_each_one():
    """While one view is closing, which takes its time, the person opens the next that was to go: it stays."""
    # Catches: a list of views to close made once, and carried out on one that has come to the front meanwhile.
    async def run():
        world = World()
        for n in range(MOST + 2):
            await world.open(n)
            world.ptys[n].emit(IDLE)
        first = world.ptys[0].hang_up

        async def slow():                                                    # meanwhile a page shows the next one
            world.views.get("x/1").on_output(lambda data: None)
            return await first()
        world.ptys[0].hang_up = slow
        await world.clock.advance(REST_S + LOOK_S)
        assert world.views.get("x/0") is None and world.views.get("x/1") is not None and world.views.get("x/2") is None
    asyncio.run(run())


def test_two_at_a_time():
    """Five opened again: two start; the next when one of them has said its first word or ended, or after its time; in
    the order given; one that cannot be opened holds nobody up."""
    # Catches: eight programs that start in the same second; a CLI that says nothing, and all that wait behind it.
    async def run():
        world = World()

        async def none():                                                    # its folder is gone: its source said so
            return None
        openings = [lambda n=n: world.open(n) for n in range(4)]
        whole = asyncio.ensure_future(world.views.reopen([openings[0], none, *openings[1:]]))
        await turns()
        assert [pty.opened.argv[-1] for pty in world.ptys] == ["0", "1"]     # two, the first ones
        world.ptys[1].emit(IDLE)                                             # the second speaks
        await turns()
        assert len(world.ptys) == 3
        world.ptys[2].end(1)                                                 # the third ends at once
        await turns()
        assert len(world.ptys) == 4 and not whole.done()
        await world.clock.advance(FIRST_WORD_S)                              # the first and the last say nothing
        await asyncio.wait_for(whole, 1)
        world.ptys[0].emit(IDLE)                                             # it speaks after its time: as ever
        assert world.heard[-1] == ("x/0", "idle", True)
    asyncio.run(run())


def test_one_that_speaks_at_once_is_not_waited_for(monkeypatch):
    """It has said its first word before anyone waits for it: the next one starts without a wait."""
    # Catches: five seconds lost for each session at every start.
    async def run():
        world = World()
        usual = FakePty.open

        async def speaks(pty, *args):                                        # as soon as it runs
            await usual(pty, *args)
            pty.emit(IDLE)
        monkeypatch.setattr(FakePty, "open", speaks)
        await asyncio.wait_for(world.views.reopen([lambda n=n: world.open(n) for n in range(6)]), 1)
        assert world.views.count == 6 and world.clock.monotonic() == World().clock.monotonic()  # no time has passed
    asyncio.run(run())


def test_the_end_of_the_app():
    """Every view hung up, none signalled, no source told, nothing looked at any more."""
    # Catches: a program left on its own, or every session written down as «ended» because the app did.
    async def run():
        world, looks = World(), []
        every = world.clock.every                                            # the clock's own
        world.clock.every = lambda *what: looks.append(every(*what)) or looks[-1]  # each look at what has rested
        for n in range(3):
            await world.open(n)
        await world.views.end_all()
        assert all(pty.hung_up and not pty.signalled for pty in world.ptys) and world.views.count == 0
        assert world.heard == [] and [look.cancelled for look in looks] == [True]  # one for all, and it is over
        await world.views.end_all()                                          # a second end finds nothing
    asyncio.run(run())


def test_two_may_wait_for_one_first_word():
    """A start and the end of a pause wait for the same view: its first word ends both waits."""
    # Catches: a start of the app that waits five seconds for a view that has long spoken.
    async def run():
        world = World()
        view = await world.open(1)
        waits = [asyncio.ensure_future(world.views.first_word(view)) for _ in range(2)]
        await turns()
        assert not any(wait.done() for wait in waits)
        world.ptys[0].emit(b"\x1b]7501;state=idle\x07")
        await turns()
        assert all(wait.done() for wait in waits)
    asyncio.run(run())


def test_two_programs_never_work_on_one_session():
    """The program lives on after its terminal was closed: the next one starts once it has ended, and no sooner. After
    ten seconds the wait is over, with a reason, and a later click opens it all the same. Another session waits for
    nothing."""
    # Catches: two programs that write one conversation; a click that is never answered.
    async def run():
        world = World()
        await world.open(1)
        world.ptys[0].survives_hangup, world.ptys[0].pid = True, 70
        await world.views.close("x/1")
        soon = asyncio.ensure_future(world.open(1))
        await world.open(2)                                                  # it has nothing to do with this
        await world.clock.advance(LAST_END_S - 1)
        await turns()
        assert not soon.done() and len(world.ptys) == 2
        await world.clock.advance(1)
        with pytest.raises(StillRuns, match="has not ended yet .process 70.: try again"):
            await soon
        assert world.views.get("x/1") is None and len(world.ptys) == 2
        later = asyncio.ensure_future(world.open(1))
        await turns()
        world.ptys[0].end(0)
        assert (await asyncio.wait_for(later, 1)).alive and len(world.ptys) == 3
        await world.views.close("x/1")
        await asyncio.wait_for(world.open(1), 1)                             # that one ended with its terminal
    asyncio.run(run())


def test_who_waited_and_went_leaves_nothing():
    """A wait that is called off, and one that has had what it waited for: no timer and no task stays, and the views
    know the closed one no more."""
    # Catches: a timer, a task and a terminal kept for each click of a day.
    async def run():
        world, bounds = World(), []
        later = world.clock.call_later                                       # the clock's own
        world.clock.call_later = lambda *what: bounds.append(later(*what)) or bounds[-1]
        await world.open(1)
        world.ptys[0].survives_hangup = True
        await world.views.close("x/1")
        first, second = (asyncio.ensure_future(world.open(1)) for _ in range(2))
        await turns()
        first.cancel()                                                       # who clicked has gone
        await turns()
        assert len(asyncio.all_tasks()) == 3                                 # this one, the other and what it waits for
        world.ptys[0].end(0)
        await second
        assert first.cancelled() and [bound.cancelled for bound in bounds] == [True, True]
        await turns()
        assert asyncio.all_tasks() == {asyncio.current_task()} and world.views._ending == {}
    asyncio.run(run())


def test_two_of_one_cli_start_one_after_the_other_in_a_folder():
    """Three windows of one CLI in one folder: each starts once the one before it has said its first word, or has ended,
    or has had a second. Another CLI there, and the same CLI elsewhere, start at once, and so does one more later on."""
    # Catches: windows that end with «database is locked», because all of them opened one file at the same moment.
    async def run():
        world = World()
        names = lambda: [pty.opened.argv[-1] for pty in world.ptys]          # who has started, in order
        opened = [asyncio.ensure_future(world.open(n, True, "/made/w")) for n in range(4)]
        await turns()
        assert names() == ["0"] and opened[0].done()                         # the first one waits for nothing
        await world.open(8, True, "/made/w", "other")
        await world.open(9, True, "/made/elsewhere")
        assert names() == ["0", "8", "9"]
        world.ptys[0].emit(WORKING)                                          # its first word
        await turns()
        assert names()[3:] == ["1"]
        world.ptys[3].end(1)                                                 # that one ends without any
        await turns()
        assert names()[4:] == ["2"]
        await world.clock.advance(APART_S - 0.1)                             # and that one says nothing
        await turns()
        assert names()[5:] == []
        await world.clock.advance(0.1)
        await turns()
        assert names()[5:] == ["3"] and all(one.done() for one in opened)
        await world.clock.advance(APART_S - 0.2)
        late = asyncio.ensure_future(world.open(5, True, "/made/w"))         # its second counts from the start of that
        await turns()
        assert not late.done()
        await world.clock.advance(0.2)
        await turns()
        assert late.done()
        await world.clock.advance(APART_S)
        await asyncio.wait_for(world.open(6, True, "/made/w"), 1)            # nobody is starting any more
    asyncio.run(run())


def test_one_that_did_not_start_is_not_waited_for(monkeypatch):
    """Its program is not there: the next one in the folder starts at once."""
    # Catches: a second lost, or a wait for ever, behind a window that never was.
    async def run():
        world = World()
        gate, usual = asyncio.Event(), FakePty.open

        async def refused(pty, *args):                                       # it takes a moment to fail
            await gate.wait()
            raise FileNotFoundError(2, "No such file or directory")
        monkeypatch.setattr(FakePty, "open", refused)
        first = asyncio.ensure_future(world.open(1, True, "/made/w"))
        await turns()
        monkeypatch.setattr(FakePty, "open", usual)
        second = asyncio.ensure_future(world.open(2, True, "/made/w"))
        await turns()
        assert not second.done()
        gate.set()
        await turns()
        with pytest.raises(FileNotFoundError):
            await first
        assert second.done() and world.views.count == 1
    asyncio.run(run())


def test_one_that_is_closing_is_waited_for():
    """A click on a row whose view was closed a moment ago: the next one opens once that one is gone, and the end of the
    first says nothing of the second."""
    # Catches: two programs on one session; a row that forgets its terminal because the one before it ended.
    async def run():
        world = World()
        first = await world.open(1)
        world.ptys[0].close_gate = asyncio.Event()                           # its program takes its time
        closing = asyncio.ensure_future(world.views.close("x/1"))
        await turns()
        opening = asyncio.ensure_future(world.open(1))
        await turns()
        assert len(world.ptys) == 1 and world.views.get("x/1") is None
        world.ptys[0].close_gate.set()
        await closing
        second = await opening
        assert world.views.get("x/1") is second is not first and len(world.ptys) == 2
        assert world.heard[-1] == ("x/1", None, False)                       # the first one's end, told before
    asyncio.run(run())
