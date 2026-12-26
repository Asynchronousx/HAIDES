"""A held source over the made-up CLI (`tests/programs/made_up_cli.py`), once for each way a CLI tells its session's id,
with its real terminals, server, list and file. `App` is one run of the app: a second one finds what the first one left.
"""
from __future__ import annotations

import asyncio                                                               # the terminals are read through the loop

from ade.adapters.cli_lines import CliLines                                  # the real ones, all of them
from ade.adapters.clock import Clock
from ade.adapters.held_store import HeldStore
from ade.adapters.outlive import Outlive
from ade.adapters.pty_bridge import Pty
from ade.model.cli_description import Description, parse                     # what the file says
from ade.model.palette import BUILTIN, from_file                             # the colours it is answered with
from ade.model.row import Row                                                # a session
from ade.model.source import Resume, Start                                   # what is asked for
from ade.usecases.held_source import HeldSource, Parts                       # under test
from ade.usecases.held_view import HeldView                                  # a session's terminal
from ade.usecases.held_views import HeldViews                                # all of them
from tests.fakes.env import FakeEnv                                          # folders of the test's own
from tests.fakes.log import FakeLog                                          # what the app says of it
from tests.usecases.held_rig import SOON_S, MadeUp                           # the program; a generous bound

SERVER = """
[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"
"""
KEYS = 'interrupt = ["\\u001b"]\n'                                           # Escape ends its turn, as of the real ones
LINES = {                                                                    # by where an id comes from
    "ours": """start = ["--names", "--session", "{id}"]
prompt = ["--names", "--session", "{id}", "--prompt={prompt}"]
resume = ["--names", "--session", "{id}"]
overview = ["overview", "--names"]
[id]
from = "ours"
shape = "{hex:8}"
told = "{hex:8}"
""", "report": """start = ["--tells"]
prompt = ["--tells", "--prompt={prompt}"]
resume = ["--tells", "--session", "{id}"]
overview = ["overview", "--tells"]
[id]
from = "report"
shape = "{hex:8}"
""", "list": """start = []
prompt = ["--prompt={prompt}"]
resume = ["--session", "{id}"]
overview = ["overview"]
[id]
from = "list"
shape = "{hex:8}"
list = ["list"]
""", "file": """start = ["--window"]
prompt = ["--window", "--prompt={prompt}"]
resume = ["--window", "--session", "{id}"]
overview = ["overview", "--window"]
[id]
from = "report"
shape = "{hex:8}"
[id.file]
path = "sessions.jsonl"
id = "id"
name = "called"
"""}                                                                         # it could tell it, and does not here
WAYS = tuple(LINES)                                                          # each test of a session runs them all


async def until_true(found, bound_s: float = SOON_S) -> None:
    """Let the loop run until `found()`, a coroutine, is true."""
    end = asyncio.get_running_loop().time() + bound_s
    while not await found():
        assert asyncio.get_running_loop().time() < end, "it did not happen within the bound"
        await asyncio.sleep(0.01)                                            # the terminals get their turn


def described(way: str, server: str = SERVER, keys: str = KEYS) -> Description:
    """The made-up CLI as a file would describe it."""
    head = 'name = "madeup"\nlabel = "Made up"\nprogram = "madeup"\nversions = []\nmarks = ["MADEUP_SESSION"]\n'
    head += 'title = "{name} | {folder}"\n' if way == "file" else ""         # where it finds the name of the file
    account = '[account]\nvariable = "MADEUP_HOME"\nfolder = ".madeup"\n'
    return parse(f"{head}{server}{account}[lines]\n{keys}{LINES[way]}", "madeup")


def each_way(test) -> None:
    """Run `test(made, way)`, a coroutine, for each way in which a CLI tells its session's id: side by side, since most
    of the time each waits for a program. What fails is named by its way."""
    async def one(way: str) -> None:
        """With a CLI of its own."""
        made = MadeUp()
        try:
            await test(made, way)
        finally:                                                             # what it started ends whatever happens
            await made.end()

    async def every() -> None:
        """All of them, to the end of each."""
        for way, failed in zip(WAYS, await asyncio.gather(*map(one, WAYS), return_exceptions=True)):
            if failed is not None:
                raise AssertionError(f"with an id from {way!r}") from failed
    asyncio.run(every())


class MadeEnv(FakeEnv):
    """The app's folders in the test's own, and the environment the program is found in."""

    def __init__(self, made: MadeUp, **more: str):
        """`more`: what this app was started with beside it."""
        super().__init__(made.folder / "app", home=made.folder)
        self._made, self._more = made, more

    def pty_environment(self) -> "dict[str, str]":
        """As the program needs it."""
        return self._made.variables(**self._more)


class App:
    """One run of the app, over the same folders as the one before."""

    def __init__(self, made: MadeUp, way: str = "ours", server: str = SERVER, keys: str = KEYS, **more: str):
        """Nothing runs. `more`: variables of its own."""
        self.made, self.changes, self.log = made, 0, FakeLog()
        self.views = HeldViews(Pty, Clock(), self.log, lambda: from_file(BUILTIN["haides"]), lambda: (100, 30))
        env = MadeEnv(made, **more)
        own = described(way, server, keys)
        self.parts = Parts(env, Clock(), self.log, HeldStore(env), CliLines(), Outlive(CliLines()), self.views,
                           (own.marks,))
        self.source = HeldSource(own, self.parts)
        self.source.on_change = self.changed

    def changed(self) -> None:
        """The rows are to be read again."""
        self.changes += 1

    def starts(self, *prompts: "str | None") -> "list[Start]":
        """What a start in the work folder asks for, one for each prompt."""
        return [Start(str(self.made.work), "dark", prompt) for prompt in prompts]

    async def start(self, prompt: "str | None" = None) -> Row:
        """A new session, as a caller or a person starts one: its row."""
        known = {row.key for row in await self.rows()}
        ran = await self.source.run(self.source.start_line(*self.starts(prompt)))
        assert ran.code == 0, ran.stderr
        return next(row for row in await self.rows() if row.key not in known)

    async def resume(self, conversation: str) -> None:
        """One taken up again, by the id of its row."""
        line = self.source.resume_line(Resume(conversation, str(self.made.work), "dark"))
        assert (await self.source.run(line)).code == 0

    async def rows(self) -> "tuple[Row, ...]":
        """The list now."""
        return (await self.source.read_rows()).rows

    async def row(self, key: str) -> Row:
        """One of them."""
        return next(row for row in await self.rows() if row.key == key)

    def view(self, key: str) -> "HeldView | None":
        """Its terminal, when one is open."""
        return self.views.get(f"madeup/{key}")

    async def when(self, key: str, holds) -> Row:
        """A row once `holds(row)`; a test that waits for ever fails here."""
        async def found() -> bool:
            """Read again."""
            return holds(await self.row(key))
        await until_true(found)
        return await self.row(key)

    async def known(self, key: str) -> str:
        """The id its CLI has for a session, once the app knows it."""
        return (await self.when(key, lambda row: row.raw["id"])).raw["id"]

    async def looked(self) -> None:
        """The CLI's list was asked as often as it takes, for every title that a terminal has told until now."""
        async def over() -> bool:
            """Nothing is looked for any more; nothing ever is where the id is told."""
            finder = self.source._ids._finder
            return finder is None or all(one.search is None or one.search.done() for one in finder._shown.values())
        await until_true(over)

    async def quit(self) -> None:
        """The app ends in order."""
        await self.source.close()
        await self.views.end_all()
