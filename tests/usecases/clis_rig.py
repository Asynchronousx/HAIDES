"""A computer with coding CLIs that a file describes, for the tests of a person who adds them: the rig of
`tests/usecases/rig.py` over it, with terminals that have no program. `one` keeps each account in a folder of its own
and its sessions in a server; `two` has one account and lives in its terminal; the file of `bad` cannot be used."""
from __future__ import annotations

import asyncio                                                               # a start waits for a word
from pathlib import Path                                                     # the test's folder

from ade.adapters.descriptions import Descriptions                           # the files, really read
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from ade.usecases.held_build import HeldAdapters                             # what the launcher is given of them
from tests.fakes.cli_lines import FakeCliLines                               # their short lines
from tests.fakes.held_store import FakeHeldStore                             # what the app keeps of their sessions
from tests.fakes.outlive import FakeOutlive                                  # a server's start
from tests.usecases.accounts_rig import rig_of                               # the app, with a list of accounts
from tests.usecases.rig import FOLDERS, Rig                                  # folders that are there

HERE = FOLDERS[0]                                                            # where a session starts
LINES = """versions = []
[lines]
start = ["--session", "{id}"]
prompt = ["--session", "{id}", "--prompt={prompt}"]
resume = ["--session", "{id}"]
[id]
from = "ours"
shape = "{hex:8}"
"""
ONE = f"""name = "one"
label = "One"
program = "one"
{LINES}[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"
[account]
variable = "ONE_HOME"
login = ["login"]
status = ["login", "status"]
"""
TWO = f'name = "two"\nlabel = "Two"\nprogram = "two-cli"\n{LINES}'           # no word about its account
USUAL = AddedSource("one", "one", "One", None, number=1)                     # `one` as it is, in `sources.json`
WORK = AddedSource("one@work", "one", "work", "/home/user/one-work", number=2)  # and in a folder


class Clis:
    """The files, the programs, and what the app kept: a second app over it is the next start."""

    def __init__(self, root: Path):
        """Both programs are there, the server of `one` runs, somebody is signed in to it."""
        self.root, self.shipped, self.bin = root, root / "shipped", root / "bin"
        for folder in (self.shipped, self.bin):
            folder.mkdir()
        for name, text in (("one", ONE), ("two", TWO), ("bad", 'name = "bad"\n')):
            self.file(name).write_text(text, encoding="utf-8")
        for program in ("one", "two-cli"):
            (self.bin / program).write_text("", encoding="utf-8")
            (self.bin / program).chmod(0o700)
        self.store, self.lines, self.outlive = FakeHeldStore(), FakeCliLines(), FakeOutlive()
        self.lines.prints.update({("server", "status"): (0, "server is running"), ("login", "status"): (0, "")})
        self.variables: dict[str, str] = {}                                  # set where the app was started
        self.reads = 0                                                       # how often the files were read

    def file(self, name: str) -> Path:
        """Where the CLI of this name is described."""
        return self.shipped / f"{name}.toml"

    def __call__(self, adapters) -> HeldAdapters:
        """What the launcher is given (`Rig`'s `held`)."""
        adapters.env.pty_environment = lambda: {"PATH": str(self.bin), **self.variables}
        files, clis = Descriptions(adapters.env, self.shipped), self

        class Counted:
            """The files, each reading of them counted."""
            async def read(self):
                clis.reads += 1
                return await files.read()
        return HeldAdapters(Counted(), self.store, self.lines, self.outlive)


def app_of(clis: Clis, *here: str, **more) -> Rig:
    """An app on that computer, nothing read yet; the rest as `accounts_rig.rig_of` takes it."""
    root = clis.root / f"app-{len(list(clis.root.glob('app-*')))}"           # each start has its own folders
    return rig_of(root, *here, held=clis, **more)


async def until(holds, what: str) -> None:
    """Let the loop run until `holds()`: a file is read, and a program looked for, in a worker thread."""
    for _ in range(1000):
        if holds():
            return
        await asyncio.sleep(0.001)
    raise AssertionError(f"never: {what}")


async def asked(rig: Rig, caller=PAGE_CALLER, word: str = "state=working", **args) -> dict:
    """The answer to a `start` of `caller`, once the program in the terminal that it opens has said `word`; none: it
    says nothing in all the time it has."""
    count = len(rig.ptys)                                                    # those that are open before it
    answer = asyncio.ensure_future(rig.table.call("start", {"folder": HERE, **args}, caller))
    await until(lambda: answer.done() or len(rig.ptys) > count and rig.ptys[-1].opened, "a terminal, or a refusal")
    if not answer.done():                                                    # it is there
        rig.ptys[-1].pid = 7000 + len(rig.ptys)                              # as a real one has
        if word: says(rig.ptys[-1], word)
    while not (word or answer.done()):                                       # a silent one: its start takes as long as
        await rig.clock.advance(1)                                           # it waits for a word, once it is there
        await asyncio.sleep(0.001)
    said = await answer
    await rig.clock.advance(0.1)                                             # the list hears of what it said
    await rig.settle()
    return said


def says(pty, word: str) -> None:
    """The program in this terminal says what it does."""
    pty.emit(f"\x1b]7501;{word}\x07".encode())
