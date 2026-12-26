"""The scene `turn_ends` (`--scene turn_ends`): the list of the scene `ready_mark`, whose row `FINISH` may also fail:
each `restart` moves it on, working → your turn → working → failed → working …

Every name and path is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import ready_mark                                    # its rows and its reads
from tests.fakes.scenes.ready_mark import FINISH, WORKING, YOUR_TURN

STEPS = (WORKING, YOUR_TURN, WORKING, {"state": "failed"})  # the last has no process


class TurnEndsCli(ready_mark.ReadyMarkCli):
    """The scene's `claude`."""

    def __init__(self):
        """At work."""
        super().__init__()
        self.step = 0

    def listing(self) -> list[dict]:
        """The five rows, `FINISH` at its step."""
        rows = super().listing()
        for n, row in enumerate(rows):
            if row["id"] == FINISH:
                bare = {name: value for name, value in row.items() if name not in ("pid", "state", "status")}
                now = STEPS[self.step]
                rows[n] = {**({} if now["state"] == "failed" else {"pid": row["pid"]}), **bare, **now}
        return rows

    async def respawn(self, session: str, cwd: str):
        """Its next step."""
        if session == FINISH:
            self.step = (self.step + 1) % len(STEPS)
        return await super().respawn(session, cwd)


def prepare(adapters, root: Path) -> None:
    """As that scene, with this list."""
    ready_mark.prepare(adapters, root)
    adapters.cli = TurnEndsCli()
