"""The described CLI of `tests/fakes/layer_held` with another program behind it, one that is busy and paints its ground
once (`tests/programs/paints_ground.py`), for the browser's checks that a page over it is never left with pieces of a
screen: `python -m tests.fakes.app --layer tests.fakes.layer_ground --scene tests.fakes.layer_ground.scene`.
"""
from __future__ import annotations

import sys                                                                   # the interpreter of the program
from pathlib import Path                                                     # where it is

from ade.adapters.pty_bridge import Pty                                      # real terminals
from tests.fakes import layer_held                                           # how the CLI joins

PROGRAM = Path(__file__).parents[2] / "programs" / "paints_ground.py"
STEP_S = "0.4"                                                               # it hears nothing for so long
LINE = (sys.executable, "-I", str(PROGRAM))


class GroundPty(Pty):
    """A terminal of the CLI: the program, whatever line its description gives."""

    def __init__(self, root: Path):
        """Nothing runs."""
        super().__init__()
        self._root = root                                                    # the app's folder

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The program, in the app's folder."""
        await super().open(LINE, str(self._root), {**env, "GROUND_STEP_S": STEP_S}, cols, rows)


def install(backend) -> None:
    """Join the CLI, with its one session."""
    layer_held.install(backend, GroundPty)
