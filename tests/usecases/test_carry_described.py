"""A session of a CLI that a file describes goes on with another account of it (`usecases/carry`), with a program that
runs in real terminals and keeps each session in a file of its own (`tests/programs/carries_cli.py`): the whole
conversation is there and goes on, the first file stays as it was, and one program of the two runs.
"""
from __future__ import annotations

import asyncio
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from ade.adapters.cli_lines import CliLines
from ade.adapters.clock import Clock
from ade.adapters.outlive import Outlive
from ade.adapters.pty_bridge import Pty
from ade.model.cli_description import parse
from ade.model.palette import BUILTIN, from_file
from ade.model.source import Start, full_key, own_row
from ade.usecases.carry import AtWork, NotMoved
from ade.usecases.held_source import HeldSource, Parts
from ade.usecases.held_views import HeldViews
from tests.fakes.env import FakeEnv
from tests.fakes.held_store import FakeHeldStore
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.rig import Rig

PROGRAM = Path(__file__).parents[1] / "programs" / "carries_cli.py"
FILE = '''name = "carries"
label = "Carries"
program = "carries"
versions = []
[lines]
start = []
resume = ["--session", "{id}"]
interrupt = ["\\u001b"]
[id]
from = "report"
shape = "{hex:8}"
[account]
variable = "CARRIES_HOME"
folder = ".carries"
login = []
[carry]
file = "sessions/{id}.txt"
line = ["--fork", "{file}"]
'''


class Env(FakeEnv):
    """The environment the program is found in."""

    def __init__(self, folder: Path):
        """A folder of the test's own."""
        super().__init__(folder / "app", home=folder)
        self._folder = folder

    def pty_environment(self) -> "dict[str, str]":
        """Its PATH."""
        return {"PATH": f"{self._folder / 'bin'}:/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C.UTF-8"}


class Real:
    """The app's use cases over their fakes, with two accounts of the program."""

    def __init__(self, folder: Path):
        """The program on a PATH of its own; nothing runs."""
        self.folder, self.work = folder, folder / "work"
        for one in ("bin", "work", "a", "b"):
            (folder / one).mkdir()
        program = folder / "bin" / "carries"
        program.write_text(f"#!{sys.executable} -I\n{PROGRAM.read_text(encoding='utf-8')}", encoding="utf-8")
        program.chmod(0o755)
        self.rig = Rig(folder / "rig", [])
        self.rig.adapters.fs.dirs.update(str(one) for one in (self.work, *self.work.parents))  # looked for before a stop
        env, clock, log, lines = Env(folder), Clock(), self.rig.log, CliLines()
        self.views = HeldViews(Pty, clock, log, lambda: from_file(BUILTIN["haides"]), lambda: (100, 30))
        self.accounts = {}
        for id in ("a", "b"):
            parts = Parts(env, clock, log, FakeHeldStore(), lines, Outlive(lines), self.views)
            source = HeldSource(parse(FILE, "carries"), parts, id, str(folder / id))
            self.accounts[id] = source
            self.rig.backend.sources.add(source)

    async def start(self) -> object:
        """A session on the first account, at rest: its row."""
        source = self.accounts["a"]
        ran = await source.run(source.start_line(Start(str(self.work), "dark", None)))
        assert ran.code == 0, ran.stderr
        await self.known("a", ran.stdout)
        return self.drawn()[0]

    async def known(self, id: str, key: str) -> None:
        """Until its program has said what the session is called there."""
        source = self.accounts[id]
        await self.until(lambda: source._entries[key].id is not None)
        await self.read()

    async def read(self) -> None:
        """One read of each account."""
        for id in self.accounts:
            await self.rig.sessions.poll_once(full_key(id, ""))

    def drawn(self) -> list:
        """The rows of the page."""
        return list(self.rig.sessions.shown_rows())

    async def until(self, holds, bound_s: float = 20.0) -> None:
        """Until it does, both clocks going on."""
        end = asyncio.get_running_loop().time() + bound_s
        while not holds():
            assert asyncio.get_running_loop().time() < end, "it did not happen within the bound"
            await asyncio.sleep(0.01)
            await self.rig.clock.advance(0.05, concurrent=True)

    async def type(self, row, text: str, then: str) -> None:
        """A line typed in its terminal, until its state is `then`."""
        id, _, key = row.key.partition("/")
        await self.until(lambda: self.views.get(row.key).said is not None)   # it reads from then on
        self.views.get(row.key).feed_pty(text.encode() + b"\r")
        await self.until(lambda: self.accounts[id]._entries[key].state == then)
        await self.read()

    async def carry(self, row, to: str, stop: bool = False):
        """The move, to its end."""
        task = asyncio.ensure_future(self.rig.backend.carrying.carry(row, full_key(to, ""), stop))
        await self.until(task.done)
        await self.read()
        return task.result()

    def files(self, id: str) -> "dict[str, str]":
        """What an account keeps."""
        return {one.name: one.read_text() for one in (self.folder / id / "sessions").glob("*")}

    def running(self) -> int:
        """The terminals that are open."""
        return self.views.count


def real(test):
    """`test(app)`, with one app of its own whose programs all end."""
    @on_a_loop
    async def run():
        folder = Path(tempfile.mkdtemp(prefix="cy"))
        app = Real(folder)
        try:
            await test(app)
        finally:
            await app.views.end_all()
            shutil.rmtree(folder)
    run.__name__, run.__doc__ = test.__name__, test.__doc__
    del run.__wrapped__                                                      # it takes nothing from pytest
    return run


@real
async def test_there_and_back_with_all_that_was_said(app):
    """Each account keeps what was said on it and before it; one program runs at any moment."""
    row = await app.start()
    await app.type(row, "mend the bill", "done")
    before = app.files("a")
    there = await app.carry(row, "b")
    assert [one.key for one in app.drawn()] == [there.key] and app.running() == 1
    assert app.files("a") == before and list(app.files("b").values()) == list(before.values())
    await app.type(there, "and the tax", "done")
    back = await app.carry(there, "a")
    assert app.running() == 1 and len(app.drawn()) == 1
    text = "mend the bill\nyou said mend the bill\nand the tax\nyou said and the tax\n"
    assert sorted(app.files("a").values()) == sorted([*before.values(), text])
    record = app.rig.sessions.record_of(back.key)
    assert record.entry(own_row(back).session_id).origin is None             # it has a file of its own


@real
async def test_one_at_work_and_one_that_the_other_account_refuses(app):
    """Stopped only when a person said so; a line that fails brings the first one back, with what was said."""
    row = await app.start()
    await app.type(row, "work", "working")
    row = app.drawn()[0]
    with pytest.raises(AtWork):
        await app.carry(row, "b")
    assert app.running() == 1
    (app.folder / "b" / "refuses").touch()
    with pytest.raises(NotMoved, match="with the code 3"):
        await app.carry(row, "b", stop=True)
    assert [one.key for one in app.drawn()] == [row.key] and not app.drawn()[0].moving
    await app.until(lambda: app.running() == 1)
    assert app.accounts["b"]._entries == {}
    await app.type(app.drawn()[0], "go on", "done")                          # it is alive


@real
async def test_one_that_was_never_written_down_stays(app):
    """No prompt yet, so no file: nothing would come along."""
    row = await app.start()
    with pytest.raises(NotMoved, match="nothing to take along"):
        await app.carry(row, "b")
    assert app.running() == 1
