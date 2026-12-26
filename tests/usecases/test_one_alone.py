"""Claude Code on Windows lets one terminal alone show a session, the one that came last. HAIDES types an order or an
answer in one of its own, the text and then its Enter, while the pane may show that session, open it or wake it: at
whatever instant a person presses its row, the line is sent, once, and the pane has the session afterwards. The pane,
the rule that types and its terminal are the real ones; the CLI is made up."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from ade.adapters.host import WINDOWS
from ade.model.claude.input_line import unsent
from ade.usecases.commands.table import PAGE_CALLER
from ade.usecases.typing_rule import Done
from tests.fakes.pty_bridge import FakePty
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.lead_rig import answered
from tests.usecases.rig import Rig, entry

A, B = "0000000a", "0000000b"                                                # the one that is typed into, another
SAID = "HAIDES: order 1 ended"
STEP = 0.05                                                                  # seconds: a coarser clock hides the race
PANE_S, OWN_S, DRAWS_S = 0.4, 0.5, 0.3                                       # until each terminal is there, and drawn
READS_S = 0.3                                                                # a read of the list: all about as seen there
SCREEN = "\x1b[?2004hscreen\r\n❯\u00a0{line}\r\n\x1b[38;5;244m────────\x1b[0m"  # with its input line
BEFORE = ("it runs, and is shown", "a press woke it", "it sleeps, and is selected", "another is shown")


class Shows(FakePty):
    """A terminal on a session of `cli`, there `after` seconds from its start."""

    def __init__(self, cli: Cli, after: float):
        super().__init__()
        self.cli, self.after, self.program = cli, after, self.takes

    async def open(self, argv, cwd, env, cols, rows) -> None:
        await super().open(argv, cwd, env, cols, rows)
        self.cli.clock.call_later(self.after, lambda: self.cli.shown_by(self, argv[2]))

    def takes(self, data: bytes) -> None:
        """Keys: a text stands in the session's own line until an Enter, whoever typed them."""
        text, enter, _ = data.decode().replace("\x1b[200~", "").replace("\x1b[201~", "").partition("\r")
        if self.cli.last.get(A) is self:
            self.cli.line += text
            if enter:
                self.cli.sent.append(self.cli.line.strip())
                self.cli.line = ""


class Cli:
    """The CLI's own server: which terminal shows a session, what stands in the line of A, what was sent there."""

    def __init__(self, tmp_path, runs: bool):
        self.last, self.line, self.sent, self.begun = {}, "", [], []
        self.rig = rig = Rig(tmp_path, [entry(A, pid=4242 if runs else None), entry(B)], host=WINDOWS)
        self.clock, self.typist = rig.clock, rig.backend.lead._parts.typist
        rig.terminal._new_pty, self.typist._unseen._new_pty = lambda: Shows(self, PANE_S), lambda: Shows(self, OWN_S)
        self.listed, rig.cli.list_raw = rig.cli.list_raw, self.lists
        rig.backend.sources.of(A).turns = SimpleNamespace(read=self.read, untold=self.no, unsent=unsent)

    async def lists(self, cwd: str) -> list:
        """Its sessions, as they are when the read ends."""
        passed = asyncio.Event()
        self.clock.call_later(READS_S, passed.set)
        await passed.wait()
        return await self.listed(cwd)

    async def read(self, _row, _mark=None):
        """Its record: the last turn is over."""
        return answered("before")

    async def no(self, _row) -> bool:
        """Nothing is untold."""
        return False

    def shown_by(self, pty: Shows, key: str) -> None:
        """The terminal is there, if it still runs: it alone shows the session from now on, which that wakes."""
        if pty.closed or pty._ended:
            return
        before, self.last[key] = self.last.get(key), pty
        if before is not None and not before.closed:
            before.emit(b"opened in another window")
            before.end(0)
        if key == A:
            self.rig.cli.entries = [entry(A), entry(B)]
        drawn = SCREEN.format(line=self.line if key == A else "").encode()
        self.clock.call_later(DRAWS_S, lambda: pty.emit(drawn))

    async def goes(self, seconds: float) -> None:
        """Time passes, the list is read each two seconds, and what that started runs."""
        for _ in range(round(seconds / STEP)):
            await self.clock.advance(STEP, concurrent=True)
            await self.rig.settle()
            if round(self.clock.monotonic() / STEP) % round(2.0 / STEP) == 0:
                await self.begins(self.rig.sessions.poll_once())

    async def begins(self, work) -> asyncio.Task:
        """It goes on by itself."""
        self.begun.append(asyncio.ensure_future(work))
        await self.rig.settle()
        return self.begun[-1]

    async def press(self, key: str, open: bool = True) -> None:
        """On its row."""
        await self.begins(self.rig.table.call("select", {"session": key, "open": open}, PAGE_CALLER))


async def tried(tmp_path, before: str, instant: "float | None") -> tuple:
    """A line for A, with a press on its row `instant` seconds after HAIDES began (None: with none): how that ended,
    what was sent, what stands there unsent, and what the pane shows at the end."""
    cli = Cli(tmp_path, runs=before in ("it runs, and is shown", "another is shown"))
    await cli.begins(cli.rig.sessions.poll_once())
    await cli.goes(1.0)
    cli.rig.join()
    await cli.press(B if before == "another is shown" else A, open=before != "it sleeps, and is selected")
    await cli.goes(3.0)
    if instant is not None and instant < 0:
        await cli.press(A)
        await cli.goes(-instant)
    typed = await cli.begins(cli.typist.type(A, SAID, lambda _record: None))
    if instant is not None and instant >= 0:
        await cli.goes(instant)
        await cli.press(A)
    await cli.goes(6.0)
    pane = cli.rig.hub.state()["terminal"]
    shows = pane["session"] if pane["alive"] and pane["card"] is None else pane["card"]
    return typed.done() and typed.result().done, cli.sent, cli.line, shows


@pytest.mark.parametrize("before", BEFORE)
@on_a_loop
async def test_the_line_is_sent_at_whatever_instant_its_row_is_pressed(tmp_path, before):
    """Seen on Windows on 26 December, twice in eleven answers: the text stood in the leader's line, unsent, and the
    leader heard nothing. Once a press on its row did it, once nobody had pressed anything."""
    wrong = {}
    for n, instant in enumerate((None, *(round(at * STEP, 2) for at in range(-8, 50, 2)))):
        got = await tried(tmp_path / str(n), before, instant)
        if got != (Done.TYPED, [SAID], "", B if instant is None and before == "another is shown" else A):
            wrong[instant] = got
    assert wrong == {}
