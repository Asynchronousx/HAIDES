"""A described CLI joined to the fake app, for the browser's checks of a session whose terminal the backend keeps open:
`python -m tests.fakes.app --layer tests.fakes.layer_held --scene tests.fakes.layer_held.scene`.

The seam of an optional layer is used as the way in, since it is called once with the whole backend while the app
starts: `install` joins the CLI as the launcher does, and is no layer itself. The CLI and every attach of the scene run
the same stand-in (`ASKS`): at its start and at every new size it writes more lines than a screen has, from a cleared
screen, and asks its terminal everything the page's widget has an answer to; it records each byte that reaches it, and
each time it has asked. What the backend answers and what the widget answers can then be told apart, session by session.
"""
from __future__ import annotations

import asyncio                                                               # the CLI joins beside the start
import sys                                                                   # the interpreter of the stand-in
from pathlib import Path                                                     # the app's folder

from ade.adapters.descriptions import Descriptions                           # the CLI's file
from ade.adapters.pty_bridge import Pty                                      # real terminals
from ade.model.held.entry import Entry                                       # a session of the last run
from ade.usecases.held_build import HeldAdapters, held_over                  # as the launcher joins one
from tests.fakes.cli_lines import FakeCliLines                               # no short line is run
from tests.fakes.env import FakeEnv                                          # folders of its own
from tests.fakes.held_store import FakeHeldStore                             # what it kept
from tests.fakes.outlive import FakeOutlive                                  # it has no server
from tests.usecases.held_usual import join_usual                             # how it joins the app

KEY = "madeup/0000000a"                                                      # its one session, as the app holds it
DRAWN = 200                                                                  # lines written at the start
TEXT = '''name = "madeup"
label = "Made up"
program = "madeup"
versions = []
history = true
[lines]
start = ["--session", "{id}"]
resume = ["--session", "{id}"]
[id]
from = "ours"
shape = "{hex:8}"
'''
ASKS = r"""
import os, signal, sys, tty
tty.setraw(0)
QUESTIONS = ("\x1b[c\x1b[>c\x1b[5n\x1b[6n\x1b[?6n\x1b[4$p\x1b[?7$p\x1bP$qm\x1b\\"
             "\x1b]4;1;?\x07\x1b]10;?\x07\x1b]11;?\x07\x1b]12;?\x07")
LINES = "".join(f"made-up line {n}\r\n" for n in range(1, int(sys.argv[2]) + 1))
def draw(*_):
    size = os.get_terminal_size(0)
    with open(sys.argv[1] + ".asked", "a") as told:
        told.write(f"{size.columns} {size.lines}\n")
    os.write(1, ("\x1b[2J\x1b[3J\x1b[H" + LINES + QUESTIONS).encode())
signal.signal(signal.SIGWINCH, draw)
with open(sys.argv[1], "ab", 0) as got:
    os.write(1, b"\x1b]7501;state=idle\x07")
    draw()
    while data := os.read(0, 65536):
        got.write(data)
"""


def stand_in(recording: Path) -> "tuple[str, ...]":
    """The line of the stand-in that records in this file."""
    return (sys.executable, "-I", "-c", ASKS, str(recording), str(DRAWN))


class HeldPty(Pty):
    """A terminal of the CLI: the stand-in, whatever line its description gives."""

    def __init__(self, root: Path):
        """Nothing runs."""
        super().__init__()
        self._root = root                                                    # the app's folder

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The stand-in, in the app's folder."""
        await super().open(stand_in(self._root / "held.bin"), str(self._root), env, cols, rows)


def install(backend, terminal=HeldPty) -> None:
    """Join the CLI, with one session that a run before this one has left. `terminal`: what its lines run in."""
    a, store = backend.adapters, FakeHeldStore()
    root = a.env.app_dirs().config.parents[1]                                # the fake app's folder
    folder = root / "held"
    (folder / "clis").mkdir(parents=True)
    (folder / "clis" / "madeup.toml").write_text(TEXT, encoding="utf-8")
    (folder / "madeup").write_text("", encoding="utf-8")                     # what is looked for on its PATH
    (folder / "madeup").chmod(0o700)
    env = FakeEnv(folder)
    env.pty_environment = lambda: {"PATH": str(folder), "TERM": "xterm-256color"}
    store.files["madeup"] = (Entry("0000000a" + "0" * 24, "/home/user", 1, "0000000a", "a made-up held session", "done",
                                   begun=True),)
    held = held_over(HeldAdapters(Descriptions(env, folder / "clis"), store, FakeCliLines(), FakeOutlive()), env,
                     a.clock, a.log, lambda: terminal(root), backend.hub, backend.settings, backend.sources)
    joining = join_usual(held, backend.sources, "madeup")                    # its file is read, off the loop
    backend.held_for_the_test = asyncio.get_running_loop().create_task(joining)  # kept until it has joined
