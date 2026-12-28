"""The made-up coding CLI (`tests/programs/made_up_cli.py`) as a program of its own, for the tests of the sessions the
backend keeps open: it runs in real terminals, with its server, and writes down what happened to it. `Page` stands for a
page of the app: it does with the bytes what a terminal does, as far as these tests ask.
"""
from __future__ import annotations

import asyncio                                                               # the terminals are read through the loop
import json                                                                  # what the program wrote down
import os                                                                    # ending what a test has started
import re                                                                    # a mode, on or off
import shutil                                                                # the folder, at the end
import signal                                                                # for what runs on by itself
import subprocess                                                            # its server's lines
import sys                                                                   # the interpreter it runs with
import tempfile                                                              # a short path: a socket's has a limit
from pathlib import Path                                                     # its folders

from ade.adapters.clock import Clock                                         # the real one
from ade.adapters.pty_bridge import Pty                                      # the real one
from ade.model.command_line import CommandLine                               # what a view runs
from ade.model.palette import BUILTIN, from_file                             # the colours it is answered with
from ade.usecases.held_view import HeldView                                  # under test
from tests.fakes.log import FakeLog                                          # what the app says of it

SOURCE = Path(__file__).parents[1] / "programs" / "made_up_cli.py"           # the program
SOON_S = 30.0                                                                # a generous bound, no measure of speed: a slow
#                                                                              machine took 10 for eight programs in a row


class MadeUp:
    """The program on a PATH of its own, an account's folder, and all that a test starts of it."""

    def __init__(self, home: "Path | None" = None):
        """Nothing runs. `home` is another folder for its account, for the test of one with a long name."""
        self.folder = Path(tempfile.mkdtemp(prefix="mu"))                    # short, for the socket in it
        self.home, self.work = home or self.folder / "home", self.folder / "work"  # an account; a folder to work in
        self.program, self.notes = self.folder / "bin" / "madeup", self.folder / "notes"  # itself; what it writes down
        for folder in (self.home, self.work, self.program.parent):
            folder.mkdir(parents=True)
        self.program.write_text(f"#!{sys.executable} -I\n{SOURCE.read_text(encoding='utf-8')}", encoding="utf-8")
        self.program.chmod(0o755)                                            # found and run as any program
        self.log, self.views = FakeLog(), []                                 # the app's log; the views it opened

    @classmethod
    def at(cls, folder: Path) -> "MadeUp":
        """The one another process has made in this folder: nothing is written."""
        made = cls.__new__(cls)
        made.folder, made.home, made.work = folder, folder / "home", folder / "work"
        made.program, made.notes, made.log, made.views = folder / "bin" / "madeup", folder / "notes", FakeLog(), []
        return made

    def variables(self, **more: str) -> "dict[str, str]":
        """The environment it runs with. It waits five seconds for its answers, not the quarter of a real one: a busy
        PC, or a test that runs one of its lines meanwhile, must not fail it."""
        return {"PATH": f"{self.program.parent}:/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C.UTF-8",
                "HOME": str(self.home), "MADEUP_HOME": str(self.home), "MADEUP_LOG": str(self.notes),
                "MADEUP_WAIT_S": "5", **more}

    def facts(self) -> "list[dict]":
        """All that it wrote down, in order, by whichever of its processes: each with its `pid` and the instant."""
        lines = self.notes.read_text(encoding="utf-8").splitlines() if self.notes.exists() else []
        return [json.loads(line) for line in lines]

    def wrote(self, name: str) -> list:
        """What it wrote down under this name."""
        return [fact[name] for fact in self.facts() if name in fact]

    def server(self, verb: str) -> str:
        """A line about its server: `start`, `status`, `stop`."""
        return subprocess.run([self.program, "server", verb], env=self.variables(), capture_output=True, text=True,
                              timeout=SOON_S, check=False).stdout

    def listed(self) -> "list[list[str]]":
        """What its list prints: each session's id, state and title."""
        printed = subprocess.run([self.program, "list"], env=self.variables(), capture_output=True, text=True,
                                 timeout=SOON_S, check=True).stdout
        return [re.split(r"\s{2,}", line) for line in printed.splitlines()]

    def by_a_script(self) -> None:
        """From now on its program is a small script that starts it, as some are installed."""
        real = self.program.with_name("madeup-itself")
        self.program.rename(real)
        starts = f"import subprocess, sys\nsys.exit(subprocess.run([{str(real)!r}, *sys.argv[1:]]).returncode)\n"
        self.program.write_text(f"#!{sys.executable} -I\n{starts}", encoding="utf-8")
        self.program.chmod(0o755)

    async def view(self, *words: str, size=(120, 40), **more: str) -> HeldView:
        """One of its views in a real terminal, held; it is there once it has said something."""
        view = HeldView(f"{len(self.views):02x}", Pty(), Clock(), self.log, lambda: from_file(BUILTIN["haides"]),
                        lambda: None)
        self.views.append(view)                                              # ended with the test
        await view.start(CommandLine((str(self.program), *words), str(self.work)), self.variables(**more), *size)
        await until(lambda: view.said is not None)                           # it has drawn and spoken
        return view

    async def end(self) -> None:
        """Everything this test has started, and nothing else: the views, the server, what runs on in it."""
        for view in self.views:
            await view.hang_up()
        self.server("stop")
        for pid in self.wrote("background"):                                 # each told by the program itself
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:                                       # it ended before
                pass
        shutil.rmtree(self.folder)                                           # made by this test


class Page:
    """A page on a held view, as the pane is one."""

    def __init__(self, view: HeldView):
        """Nothing shown yet."""
        self.view, self.got, self.code = view, b"", None                     # all it was given since it came

    def come(self, cols: int, rows: int) -> "Page":
        """It shows the view, from an empty screen."""
        self.got = b""                                                       # cleared, as the page clears its widget
        self.view.on_output(self.draw)
        self.view.on_exit(lambda code: setattr(self, "code", code))
        self.view.show(cols, rows)
        return self

    def draw(self, data: bytes) -> None:
        """More to draw."""
        self.got += data

    def on(self, mode: int) -> bool:
        """Whether this terminal has the mode on: a new one has none of those asked for here."""
        told = re.findall(rb"\x1b\[\?%d([hl])" % mode, self.got)             # each switch it was sent
        return bool(told) and told[-1] == b"h"

    def paste(self, text: str) -> None:
        """As a terminal pastes: its line ends are Enter; with the mode on it says where the text begins and ends."""
        data = text.replace("\n", "\r").encode()
        self.view.feed_pty(b"\x1b[200~" + data + b"\x1b[201~" if self.on(2004) else data)


async def until(condition, bound_s: float = SOON_S) -> None:
    """Let the loop run until `condition` holds; a test that waits for ever fails here, by name."""
    end = asyncio.get_running_loop().time() + bound_s
    while not condition():
        assert asyncio.get_running_loop().time() < end, "it did not happen within the bound"
        await asyncio.sleep(0.01)                                            # the terminals get their turn


def held(test, home: "Path | None" = None) -> None:
    """Run `test(made)`, a coroutine, with a made-up CLI of its own, and end what it started whatever happens. `home`:
    another folder for its account."""
    async def run():
        made = MadeUp(home)
        try:
            await test(made)
        finally:
            await made.end()
    asyncio.run(run())
