"""The scene of the described CLI in the fake app (`tests/fakes/layer_held`): every attach of the default fixture's
sessions runs the same stand-in as the CLI's own terminal, and records what reaches it in `line-<n>.bin`."""
from __future__ import annotations

import itertools                                                             # the attaches, numbered
from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # the app's own stand-ins
from tests.fakes.layer_held import stand_in                                  # what asks everything


class LinePty(CatPty):
    """The pane's pty of a session that is attached by its line."""
    opens = itertools.count(1)                                               # every attach of this scene

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The stand-in in the app's folder."""
        line = stand_in(self._root / f"line-{next(self.opens)}.bin")
        await super(CatPty, self).open(line, str(self._root), env, cols, rows)


def prepare(adapters, root: Path) -> None:
    """The pane's ptys are the scene's."""
    adapters.new_pty = lambda: LinePty(root)
