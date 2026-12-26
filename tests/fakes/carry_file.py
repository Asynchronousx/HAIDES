"""`carry.json` in memory: what is written is what the next read returns; nothing is touched on disk."""
from __future__ import annotations

from ade.adapters.carry_file import CarryFile                                # the adapter it stands for
from ade.model.carry import Kept                                             # what is kept


class FakeCarryFile:
    """`kept` is the file's content; `writes` every content written, in order; `unwritable`: the disk refuses."""
    ADAPTER = CarryFile                                                      # checked against it

    def __init__(self, kept: Kept = Kept()):
        """A first start, or what a last run left."""
        self.kept = kept                                                     # the file's content
        self.writes: list[Kept] = []                                         # every write, in order
        self.unwritable: str | None = None                                   # a reason: `write` raises with it

    async def read(self) -> Kept:
        """As kept."""
        return self.kept

    async def write(self, kept: Kept) -> None:
        """Keep it, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.kept = kept                                                     # the file, whole
        self.writes.append(kept)                                             # recorded
