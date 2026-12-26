"""The server of a described CLI (`usecases/held_server`), with made-up lines and a clock that stands. Would catch: a
session that ends with the window though the app said nothing, and a server that is started twice or asked for ever.
"""
import asyncio                                                               # two sessions opened at once

import pytest                                                                # a refusal in words

from ade.model.command_line import CliResult, CommandLine                    # a line that ran, how it ended
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems
from ade.usecases.held_parts import CannotOpen                               # no terminal
from ade.usecases.held_server import ASKS, CHECK_S, FRESH_S, GIVE_UP_S, SAID_S, HeldServer  # under test
from tests.fakes.cli_lines import FakeCliLines                               # what each line prints
from tests.fakes.clock import FakeClock                                      # time that a test moves
from tests.fakes.log import FakeLog                                          # what is said of it
from tests.fakes.outlive import FakeOutlive                                  # the start
from tests.usecases.source_rig import SERVER, described                      # a CLI with a server, and one without

PROGRAM, HOME, CHECK, START = "/bin/madeup", "/home/x", ("server", "status"), ("server", "start")
RUNS, NONE = (0, "server is running"), (0, "server is stopped")              # both exit with 0, as the real ones do


class Rig:
    """A server with everything around it made up."""

    def __init__(self, *says, server: "str | None" = None, host: str = LINUX):
        """`says`: what the check line prints, one after the other."""
        self.lines, self.clock, self.log, self.outlive = FakeCliLines(), FakeClock(), FakeLog(), FakeOutlive()
        self.lines.prints[CHECK] = list(says) or NONE
        own = described("ours") if server is None else described("ours", server)
        self.server = HeldServer(own, self.lines, self.outlive, self.clock, self.log, host=host)

    async def up(self) -> str:
        """Asked for once, with the time that passes meanwhile."""
        task = asyncio.ensure_future(self.server.up(PROGRAM, {"A": "1"}, HOME))
        for _ in range(40):                                                  # its waits are short
            await asyncio.sleep(0)
            if task.done():
                break
            await self.clock.advance(0.1)
        return await asyncio.wait_for(task, 1)


def test_one_that_runs_is_left_alone():
    """Started by the person, or by the app before: nothing is started, and the CLI's own line is what says so."""
    # Catches: a second server, or the first one started anew while sessions live in it.
    async def test():
        rig = Rig(RUNS)
        assert await rig.up() == "" and rig.outlive.started == []
        assert rig.lines.ran == [CommandLine((PROGRAM, *CHECK), HOME)] and rig.lines.variables == [{"A": "1"}]
    asyncio.run(test())


def test_one_that_does_not_run_is_started_and_asked_again():
    """Its exit code is no answer: only the word its file names is."""
    # Catches: «it runs» read from a check that exits with 0 to say that it does not.
    async def test():
        rig = Rig(NONE, NONE, RUNS)
        assert await rig.up() == ""
        assert rig.outlive.started == [CommandLine((PROGRAM, *START), HOME)] and rig.outlive.variables == [{"A": "1"}]
        assert len(rig.lines.ran) == 3 and rig.log.events[-1][0] == "held.server"
    asyncio.run(test())


def test_one_that_does_not_start_says_why():
    """In its own words, made safe and in no log line; in the app's where it says nothing."""
    # Catches: a session that ends with the window, and nobody was told; a CLI's words in the log.
    async def test():
        rig = Rig()
        rig.outlive.code, rig.outlive.says = 1, "not signed in;\n run `madeup \x07login`"
        why = await rig.up()
        assert why == "not signed in; run `madeup login`" and "signed" not in repr(rig.log.events)
        assert len(rig.lines.ran) == 1 + ASKS                                # not asked for ever
        rig.outlive.says = ""
        assert await rig.up() == "Made up did not start its server"
    asyncio.run(test())


def test_a_start_that_fails_beside_one_that_runs():
    """The check line has the last word: one that says it is there already runs."""
    # Catches: «ends with the window» of sessions that do not.
    async def test():
        rig = Rig(NONE, RUNS)
        rig.outlive.code, rig.outlive.says = 1, "address in use"
        assert await rig.up() == ""
    asyncio.run(test())


def test_an_answer_stands_for_a_moment():
    """Views opened one after another ask once; later it is asked again, and one that has stopped is started again."""
    # Catches: eight checks at a start of the app; a server that stopped a minute ago, still taken for running.
    async def test():
        rig = Rig(RUNS, NONE, RUNS)
        assert [await rig.up(), await rig.up()] == ["", ""] and len(rig.lines.ran) == 1
        await rig.clock.advance(FRESH_S)
        assert await rig.up() == "" and len(rig.outlive.started) == 1
    asyncio.run(test())


def test_two_at_once_start_one():
    """The second waits, and finds it running."""
    # Catches: two servers of one CLI.
    async def test():
        rig = Rig(NONE)
        rig.outlive = rig.server._outlive = FakeOutlive(lambda: rig.lines.prints.update({CHECK: RUNS}))
        assert await asyncio.gather(rig.up(), rig.up()) == ["", ""]
        assert len(rig.outlive.started) == 1
    asyncio.run(test())


@pytest.mark.parametrize("needed", [True, False])
@pytest.mark.parametrize("host", [LINUX, MACOS, WINDOWS])
def test_on_windows_only_a_server_that_its_cli_cannot_do_without_is_started(host, needed):
    """OpenCode and Antigravity open no session without theirs; Codex does, and was tried there without."""
    # Catches: OpenCode and Antigravity that nobody can start on Windows (3 of 3 each, on 26 December), and a Codex
    # there whose sessions run in a server that was never tried.
    async def test():
        rig = Rig(NONE, RUNS, server=SERVER + ("needed = true\n" if needed else ""), host=host)
        said, starts = await rig.up(), needed or host != WINDOWS
        assert rig.outlive.started == ([CommandLine((PROGRAM, *START), HOME)] if starts else [])
        assert said == ("" if starts else "HAIDES does not start Made up's own server on Windows; start it yourself "
                                          f"with `{PROGRAM} server start`")
    asyncio.run(test())


def test_a_cli_without_one_and_a_system_where_it_cannot_be_started():
    """Both are said in words, and nothing is run for the first."""
    # Catches: an answer that is empty, which means «it runs».
    async def test():
        none = Rig(server="")
        assert await none.up() == "Made up keeps a session only while its terminal is open" and none.lines.ran == []
        elsewhere = Rig()
        elsewhere.outlive.error = OSError("not available on this system: a server")
        assert await elsewhere.up() == ("not available on this system: a server; start it yourself with "
                                        f"`{PROGRAM} server start`")
        assert len(elsewhere.lines.ran) == 1                                 # once it is there, it is seen
    asyncio.run(test())


class Hangs(FakeCliLines):
    """Lines that never end: each is given up at its bound."""

    def __init__(self, clock: FakeClock):
        """`clock`: the time that passes meanwhile."""
        super().__init__()
        self._clock = clock

    async def run(self, line, variables, timeout_s, within=(), whole=False):
        """No code, once its time is over."""
        over = asyncio.Event()
        self._clock.call_later(timeout_s, over.set)
        await over.wait()
        self.ran.append(line)
        return CliResult(line, None, "", "")


class HangsToo(FakeOutlive):
    """A start that does not come back either."""

    def __init__(self, clock: FakeClock):
        super().__init__()
        self._clock = clock

    async def start(self, line, variables, timeout_s, what):
        """No code, once its time is over."""
        return await Hangs.run(Hangs(self._clock), line, variables, timeout_s)


def test_one_that_hangs_is_said_after_ten_seconds_and_given_up_after_sixty():
    """What the window says comes and goes with the wait; who asked, and who asked next, is told in words."""
    # Catches: «starting…» for 212 s; a start answered after 246 s, with an empty terminal; the wait begun anew by the
    # next session; a line that stays when nobody waits any more.
    async def test():
        rig, told = Rig(), []
        rig.server = HeldServer(described("ours"), Hangs(rig.clock), HangsToo(rig.clock), rig.clock, rig.log,
                                lambda: told.append((rig.clock.monotonic() - began, rig.server.late)))
        began = rig.clock.monotonic()
        first, second = (asyncio.ensure_future(rig.server.up(PROGRAM, {}, HOME)) for _ in range(2))
        while not first.done():
            await rig.clock.advance(0.5)
            await asyncio.sleep(0)
            assert rig.clock.monotonic() - began <= GIVE_UP_S + 1, "it is waited for longer"
        for one in (first, second):
            with pytest.raises(CannotOpen, match="Made up does not answer: `madeup server status` did not end, and the start "
                                                 "was given up after 60 s. To see what it waits for, run that line in a "
                                                 "terminal."):
                await asyncio.wait_for(one, 1)
        said, gone = told
        assert SAID_S <= said[0] <= SAID_S + 1 and "Made up has not answered for 10 s" in said[1]
        assert gone[1] is None and rig.server.late is None
        assert rig.clock.monotonic() - began <= GIVE_UP_S + 1 and CHECK_S < SAID_S + 1
    asyncio.run(test())
