"""A source of a described CLI with everything around it made up: its file, its terminals without a program, its server,
its short lines, what it keeps. The tests of `usecases/held_source` share it.
"""
import asyncio                                                               # openings under way
import base64                                                                # how a program writes a word
import hashlib                                                               # how it signs one
import json                                                                  # a line of the file its CLI keeps

from ade.model.cli_description import parse                                  # a CLI as a file describes it
from ade.model.command_line import CliResult                                 # how an act ended
from ade.model.held.entry import Entry                                       # what is kept
from ade.model.palette import BUILTIN, from_file                             # the colours a terminal answers with
from ade.model.path_form import LINUX, WINDOWS                               # how a system writes a path
from ade.model.source import Start                                           # what is asked
from ade.usecases.held_source import HeldSource, Parts                       # under test
from ade.usecases.held_views import HeldViews                                # its terminals
from tests.fakes.cli_lines import FakeCliLines                               # its short lines
from tests.fakes.clock import FakeClock                                      # time that a test moves
from tests.fakes.env import FakeEnv                                          # the app's folders and variables
from tests.fakes.held_store import FakeHeldStore                             # its file
from tests.fakes.log import FakeLog                                          # what is said of it
from tests.fakes.outlive import FakeOutlive                                  # its server's start
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program

FULL = '''name = "madeup"
label = "Made up"
program = "madeup"
versions = []
marks = ["MADEUP_SESSION"]
[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"
[account]
variable = "MADEUP_HOME"
login = ["login"]
status = ["login", "status"]
[lines]
start = []
prompt = ["--", "{prompt}"]
resume = ["resume", "{id}"]
overview = ["overview"]
interrupt = ["\\u001b"]
[id]
from = "report"
shape = "{hex:8}"
'''
LEAST = '''name = "madeup"
label = "Made up"
program = "madeup"
versions = []
history = true
[lines]
start = []
resume = ["resume", "{id}"]
[id]
from = "report"
shape = "{hex:8}"
'''
LISTED = FULL.replace('"report"', '"list"') + 'list = ["list"]\n'            # its CLI tells an id in its list alone
# Its CLI tells how a session comes back, but not always, and names it in the window and in a file of its own.
FILED = FULL.replace("versions = []", 'versions = []\ntitle = "{name} | {folder}"').replace(
    "[lines]", 'folder = ".madeup"\n[lines]') + '[id.file]\npath = "sessions.jsonl"\nid = "id"\nname = "called"\n'
LOOKED = 20.0                                                                # seconds: every look for an id, and more
KEPT = Entry("0" * 32, "/work", 5, "aaaaaaaa", "kept", "done", at=1.8e9 - 60, begun=True, open=True)  # of the last run


class Rig:
    """A source with everything around it made up."""

    def __init__(self, tmp_path, text: str = FULL, home: "str | None" = None, id: "str | None" = None,
                 host: str = LINUX):
        """Its program is on the PATH; its server runs."""
        (tmp_path / "bin").mkdir(exist_ok=True)
        (tmp_path / "bin" / "madeup").write_text("", encoding="utf-8")
        (tmp_path / "bin" / "madeup").chmod(0o700)
        self.program = str(tmp_path / "bin" / "madeup")
        self.env, self.clock, self.log, self.store = FakeEnv(tmp_path), FakeClock(), FakeLog(), FakeHeldStore()
        self.variables = {"PATH": str(tmp_path / "bin"), "MADEUP_SESSION": "of its parent", "MINE": "1"}
        self.env.pty_environment = lambda: dict(self.variables)
        self.lines, self.outlive, self.ptys, self.changes = FakeCliLines(), FakeOutlive(), [], 0
        self.lines.prints[("server", "status")] = (0, "server is running")
        self.views = HeldViews(self.pty, self.clock, self.log, lambda: from_file(BUILTIN["haides"]), lambda: (100, 30),
                               host == WINDOWS)
        described = parse(text, "madeup")
        self.source = HeldSource(described, Parts(self.env, self.clock, self.log, self.store, self.lines, self.outlive,
                                                  self.views, (("MADEUP_SESSION",),), host), id, home)
        self.source.on_change = self.changed

    def pty(self) -> FakePty:
        """One more terminal, kept. Its program hears what is typed there (`typed`)."""
        self.ptys.append(pty := FakePty())
        pty.program = lambda data: self.typed(pty, data)
        return pty

    def typed(self, pty: FakePty, data: bytes) -> None:
        """What a terminal's program does with a key: Escape ends its turn. A test may put another in its place."""
        if data == b"\x1b":
            self.says("state=idle", pty)

    def changed(self) -> None:
        """The rows are to be read again."""
        self.changes += 1

    async def start(self, step: float = 0.0):
        """A session started, and its program told to say that it works: its row. `step`: the time that passes."""
        ran = asyncio.ensure_future(self.source.run(self.source.start_line(Start("/work", "dark", "mend the bill"))))
        count = len(self.ptys)
        await self.until(lambda: len(self.ptys) > count and self.ptys[-1].opened, step)
        self.says("state=working")
        assert (await ran).code == 0
        return (await self.rows())[-1]

    async def act(self, verb: str, row) -> CliResult:
        """A person's stop or delete, and the time that it takes."""
        acting = asyncio.ensure_future(self.source.act(verb, row))
        await self.until(acting.done, 0.05)
        return acting.result()

    async def until(self, holds, step: float = 0.0) -> None:
        """Let the loop run until `holds()`: a worker thread may be at work. `step`: the time that passes each time."""
        for _ in range(400):
            if holds():
                return
            await asyncio.sleep(0.001)
            if step:
                await self.clock.advance(step)
        raise AssertionError("it did not happen")

    async def rows(self) -> tuple:
        """The list now."""
        return (await self.source.read_rows()).rows

    async def passes(self, seconds: float) -> None:
        """So much time, and what is due in it done."""
        await self.clock.advance(seconds)
        await asyncio.sleep(0.005)                                           # a write is on its way

    def says(self, word: str, pty: "FakePty | None" = None) -> None:
        """A terminal's program says what it does."""
        (pty or self.ptys[-1]).emit(f"\x1b]7501;{word}\x07".encode())

    def tells(self, *argv: str, cwd: str = "/work", pid: int = 7) -> None:
        """The last terminal's program says how it is brought back, signed as it must be; with no words, that it is
        not any more."""
        token = self.ptys[-1].opened.env["OSC7577_TOKEN"]
        words = ",".join(base64.b64encode(one.encode()).decode() for one in argv)
        way = f"argv={words}:cwd={base64.b64encode(cwd.encode()).decode()}" if argv else "clear=1"
        body = f"pid={pid}:time={int(self.clock.now())}:{way}"
        mac = hashlib.sha256(f"{body}:{token}".encode()).hexdigest()
        self.ptys[-1].emit(f"\x1b]7577;{body}:mac={mac}\x07".encode())


class Filed(Rig):
    """Its CLI keeps a file; the test writes it."""

    def __init__(self, tmp_path, home: "str | None" = None, folder: str = ".madeup"):
        """`folder`: where the file is, below the person's home."""
        super().__init__(tmp_path, FILED, home)
        self.file = self.env.app_dirs().home / folder / "sessions.jsonl"
        self.file.parent.mkdir(parents=True, exist_ok=True)

    def writes(self, id: str, name: str) -> None:
        """The CLI gives a session a name."""
        with open(self.file, "a", encoding="utf-8") as file:
            file.write(json.dumps({"id": id, "called": name}) + "\n")

    def titled(self, name: str, sign: str = "", n: int = -1) -> None:
        """A terminal's window, the last one's, is called by the name of its session."""
        self.ptys[n].emit(f"\x1b]2;{sign}{name} | work\x07".encode())

    def leaves(self) -> None:
        """The last terminal's window has the folder alone: another session may be shown from now on."""
        self.ptys[-1].emit(b"\x1b]2;work\x07")

    async def looks(self, seconds: float = LOOKED) -> None:
        """So much time, in steps, each long enough for a file to be read."""
        for _ in range(int(seconds * 2)):
            await self.passes(0.5)

    async def id(self) -> "str | None":
        """The id of the last row."""
        return (await self.rows())[-1].raw["id"]
