"""`--scene tests.fakes.clis.described`, after the scene that gives Claude Code's rows: a coding CLI that a file
describes, as an account a person added, with its own program (`tests/programs/made_up_cli.py`) in real terminals. No
server keeps its sessions: each lives in its terminal and ends with it, and nothing of it is left when the app ends.

The run before has left one session, `KEY`, whose terminal is not open. What is typed in it says what it does next:
`permission 1` works for a second, then waits for the person. Every other terminal is the one the app had without it.
"""
from __future__ import annotations

import sys                                                                   # the interpreter the program runs with
from pathlib import Path                                                     # the app's folder

from ade.adapters.cli_lines import CliLines                                  # its short lines, run for real
from ade.adapters.descriptions import Descriptions                           # its file
from ade.adapters.pty_bridge import Pty                                      # a real terminal
from ade.model.held.entry import Entry                                       # a session of the run before
from ade.model.source_list import AddedSource                                # an account a person added
from ade.usecases.held_build import HeldAdapters                             # what the launcher is given of it
from tests.fakes.held_store import FakeHeldStore                             # what the app kept of its sessions
from tests.fakes.outlive import FakeOutlive                                  # it has no server to start

NAME, LABEL, OWN = "madeup", "Made up", "0000000a"                           # its id, its name; the session's own key
KEY, CALLED = f"{NAME}/{OWN}", "sort the garden photos"                      # as the app holds it; the person's words
AT = 86400 * 200.5                                                           # noon of 20 July: the same day everywhere
TEXT = f'''name = "{NAME}"
label = "{LABEL}"
program = "madeup"
versions = []
[lines]
start = ["--names", "--session", "{{id}}"]
resume = ["--names", "--session", "{{id}}"]
interrupt = ["\\u001b"]
[id]
from = "ours"
shape = "{{hex:8}}"
told = "{{hex:8}}"
'''
PROGRAM = Path(__file__).parents[2] / "programs" / "made_up_cli.py"          # run by a small script of its name


def prepare(adapters, root: Path) -> None:
    """Its program on the PATH, its file, its account, the session kept, and a real terminal for that program alone."""
    folder = root / "described"                                              # all that is its own
    work, bin_, clis = folder / "photos", folder / "bin", folder / "clis"    # a folder to work in; itself; its file
    for one in (work, bin_, clis):
        one.mkdir(parents=True)
    (clis / f"{NAME}.toml").write_text(TEXT, encoding="utf-8")
    program = bin_ / NAME                                                    # found as any program
    program.write_text(f"#!{sys.executable} -I\n{PROGRAM.read_text(encoding='utf-8')}", encoding="utf-8")
    program.chmod(0o755)
    env, given = adapters.env, adapters.env.pty_environment                  # what every program of the app runs with
    env.pty_environment = lambda: {**given(), "PATH": f"{bin_}:{given()['PATH']}", "MADEUP_HOME": str(folder / "home"),
                                   "MADEUP_LACKS": "server", "MADEUP_WAIT_S": "5"}  # a busy PC answers later
    store = FakeHeldStore()
    store.files[NAME] = (Entry(OWN + "0" * 24, str(work), 1, OWN, CALLED, "done", at=AT, begun=True),)
    adapters.held = HeldAdapters(Descriptions(env, clis), store, CliLines(), FakeOutlive())
    adapters.added.sources = (AddedSource(NAME, NAME, LABEL, None),)         # in the list from the start
    before = adapters.new_pty                                                # Claude Code's, as the app had it

    def new_pty() -> Pty:
        """A terminal as before, but a real one for the program's own lines."""
        pty = before()
        stand_in = pty.open                                                  # what an attach of Claude Code's runs

        async def open_(argv, *rest) -> None:
            """The program itself, or the stand-in."""
            await (Pty.open(pty, argv, *rest) if argv[0] == str(program) else stand_in(argv, *rest))
        pty.open = open_
        return pty
    adapters.new_pty = new_pty
