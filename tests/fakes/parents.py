"""Who started a program, made up: no process list is read."""
from __future__ import annotations

from ade.adapters.parents import Parents                                     # the adapter it stands for


class FakeParents:
    """`above[pid]` is the line of processes above it; None: it cannot be read."""
    ADAPTER = Parents                                                        # checked against it

    def __init__(self):
        """Nobody started anything."""
        self.above: dict[int, tuple[int, ...] | None] = {}

    async def of(self, pid: int) -> tuple[int, ...] | None:
        """As scripted; nobody for any other."""
        return self.above.get(pid, ())
