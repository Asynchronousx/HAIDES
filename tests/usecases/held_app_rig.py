"""The whole backend of the app with a described CLI joined to it as the launcher joins one, over terminals without a
program: what a page is told, what is written, what a person's commands do. `HeldApp(…, before)` is the next start of
the app: it finds what the one before it has left on the disk.
"""
from __future__ import annotations

import asyncio                                                               # a start waits for a word
import base64                                                                # how a program writes a word
import hashlib                                                               # how it signs one
from pathlib import Path                                                     # the test's folder

from ade.adapters.descriptions import Descriptions                           # the files, really read
from ade.model.acted import Started                                          # how a start ended
from ade.model.path_form import LINUX                                        # the system a test runs on
from ade.model.session import Row                                            # a session
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from ade.usecases.held_build import HeldAdapters, ask_before_closing, held_over  # what the launcher calls
from ade.usecases.held_source import HeldSource                              # the one there is
from ade.usecases.start_held import start_held                               # a person's start
from tests.fakes.cli_lines import FakeCliLines                               # its short lines
from tests.fakes.held_store import FakeHeldStore                             # what it keeps
from tests.fakes.outlive import FakeOutlive                                  # its server's start
from tests.fakes.parent_link import FakeParentLink                           # the window's process, a list
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program
from tests.usecases.held_usual import join_usual                             # how it joins the app
from tests.usecases.rig import Rig, Sink                                     # the real wiring over the fakes

FOLDER = "/home/user/project-1"                                              # a folder the fake disk has
SCREEN = b"\x1b[1;1Hmend the bill\x1b[3;1H> \x1b[5;1Hmade up"                # a first screen with its input: no loader
                                                                             # is over it from here on
TEXT = '''name = "madeup"
label = "Made up"
program = "madeup"
versions = []
history = true
[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"
[lines]
start = ["--session", "{id}"]
prompt = ["--session", "{id}", "--prompt={prompt}"]
resume = ["--session", "{id}"]
interrupt = ["\\u001b"]
[id]
from = "ours"
shape = "{hex:8}"
'''


class HeldApp(Rig):
    """One run of the app, with Claude Code listing nothing and the made-up CLI beside it."""

    def __init__(self, root: Path, before: "HeldApp | None" = None, text: str = TEXT, system: str = LINUX):
        """Built, not started. `text`: its file; `system`: the one the app runs on."""
        self.parent = FakeParentLink()                                       # the window that started the app
        super().__init__(root, [], record=None if before is None else before.adapters.record, parent=self.parent,
                         ready=None if before is None else before.adapters.ready)  # what was «ready», and what worked
        self.hub.use_host(system)                                            # as the launcher tells it, first
        for folder in (root / "shipped", root / "bin"):
            folder.mkdir(exist_ok=True)
        (root / "shipped" / "madeup.toml").write_text(text, encoding="utf-8")
        (root / "bin" / "madeup").write_text("", encoding="utf-8")
        (root / "bin" / "madeup").chmod(0o700)
        self.root, a = root, self.adapters                                   # where its program is
        a.env.pty_environment = lambda: {"PATH": str(root / "bin")}          # its program is found
        self.held_store = FakeHeldStore() if before is None else before.held_store
        self.lines, self.outlive, self.terminals = FakeCliLines(), FakeOutlive(), []  # every one of its terminals
        self.lines.prints[("server", "status")] = (0, "server is running")
        given = HeldAdapters(Descriptions(a.env, root / "shipped"), self.held_store, self.lines, self.outlive)
        self.held = held_over(given, a.env, a.clock, a.log, self.new_terminal, self.hub, self.settings,
                              self.backend.sources)
        ask_before_closing(self.held, self.sessions, self.hub, self.parent)  # it asks before it ends their work

    def new_terminal(self) -> FakePty:
        """One more, with a process, whose program ends its turn at Escape."""
        self.terminals.append(one := FakePty())
        one.pid = 7000 + len(self.terminals)                                 # as a real one has
        one.program = lambda data: self.says("state=idle", one) if data == b"\x1b" else None
        return one

    @property
    def source(self) -> HeldSource:
        """The made-up CLI."""
        return self.backend.sources.of("madeup/")

    async def begin(self) -> "HeldApp":
        """The app starts, in the launcher's order."""
        await join_usual(self.held, self.backend.sources, "madeup")
        await self.sessions.load_record()
        await self.sessions.poll_once()
        self.sessions.start()
        self.held.reopen(self.hub.view.selected)
        await self.passes(0)
        return self

    async def end(self) -> None:
        """The app ends, in the launcher's order."""
        self.sessions.stop()
        await self.terminal.detach()
        await self.held.end()
        await self.backend.ready.flush()                                     # the marks, written last

    async def passes(self, seconds: float) -> None:
        """So much time, and what is due in it begun, as the real clock does: nothing waits for its end. A worker thread
        may have been at work."""
        for _ in range(3):                                                   # one thing leads to the next
            await self.clock.advance(seconds / 3, concurrent=True)
            await asyncio.sleep(0.003)

    async def until(self, holds, step: float = 0.0) -> None:
        """Let the loop run until `holds()`."""
        for _ in range(400):
            if holds():
                return
            await asyncio.sleep(0.001)
            if step:
                await self.clock.advance(step, concurrent=True)
        raise AssertionError("it did not happen")

    def says(self, word: str, terminal: "FakePty | None" = None) -> None:
        """A terminal's program says what it does: the last one's, or that one's."""
        (terminal or self.terminals[-1]).emit(f"\x1b]7501;{word}\x07".encode())

    def tells(self, *argv: str, cwd: str) -> None:
        """The last terminal's program says how it is brought back, signed as it must be."""
        one = self.terminals[-1]
        words = ",".join(base64.b64encode(word.encode()).decode() for word in argv)
        body = f"pid={one.pid}:time={int(self.clock.now())}:argv={words}:cwd={base64.b64encode(cwd.encode()).decode()}"
        mac = hashlib.sha256(f"{body}:{one.opened.env['OSC7577_TOKEN']}".encode()).hexdigest()
        one.emit(f"\x1b]7577;{body}:mac={mac}\x07".encode())

    def starts(self, prompt: "str | None" = "mend the bill", folder: str = FOLDER,
               source: str = "madeup") -> "asyncio.Task[Started]":
        """A person starts a session of it, or of another `source`."""
        return asyncio.ensure_future(start_held(source, folder, prompt, sources=self.backend.sources, hub=self.hub,
                                                lifecycle=self.lifecycle, sessions=self.sessions, log=self.log,
                                                settings=self.settings))

    async def started(self, *first: bytes, prompt: "str | None" = "mend the bill", folder: str = FOLDER) -> str:
        """A session that is at work, its key: its program has written `first` before its first word."""
        count, ran = len(self.terminals), self.starts(prompt, folder)
        await self.until(lambda: len(self.terminals) > count and self.terminals[-1].opened)
        for data in first:
            self.terminals[-1].emit(data)
        self.says("state=working")
        done = await ran
        assert done.error is None, done.error
        await self.passes(0.3)                                               # the list hears of it
        return done.row.key

    async def do(self, name: str, **args) -> object:
        """A command of the page, which must work."""
        answer = await self.table.call(name, args, PAGE_CALLER)
        assert answer["ok"] is True, (name, args, answer)
        return answer["result"]

    async def ends(self, name: str, **args) -> object:
        """A command of the page that ends what a session does first, and the time that it takes."""
        doing = asyncio.ensure_future(self.do(name, **args))
        await self.until(doing.done, 0.05)
        return doing.result()

    def rows(self) -> "list[dict]":
        """What the list shows, as pushed."""
        return self.hub.state()["rows"]

    def its(self, key: str) -> Row:
        """A row as the last read gave it."""
        return next(row for row in self.sessions.shown_rows() if row.key == key)

    def pane(self) -> dict:
        """What the pane says, as pushed."""
        return self.hub.state()["terminal"]


def got(sink: Sink) -> bytes:
    """Every byte a page was given."""
    return b"".join(sink.out)
