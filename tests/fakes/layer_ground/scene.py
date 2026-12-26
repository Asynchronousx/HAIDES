"""The scene of `tests/fakes/layer_ground`: a session that is attached by its line runs the same program."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # the app's own stand-ins
from tests.fakes.layer_ground import LINE, STEP_S                            # the program


class LinePty(CatPty):
    """The pane's pty of a session that is attached by its line."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The program, in the app's folder."""
        await super(CatPty, self).open(LINE, str(self._root), {**env, "GROUND_STEP_S": STEP_S}, cols, rows)


def prepare(adapters, root: Path) -> None:
    """The pane's ptys are the scene's."""
    adapters.new_pty = lambda: LinePty(root)
