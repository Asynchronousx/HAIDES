"""`starts.json` in memory: what is written is what the next read returns; nothing is touched on disk. A test makes the
file unreadable or the disk refuse, and reads every write made and how often the file was read."""
from __future__ import annotations

from ade.adapters.starts_store import STARTS_FILE, StartsRead, StartsStore   # the adapter it stands for
from ade.model.starts import Starts, stored                                  # what is kept; its own rule


class FakeStartsStore:
    """`starts` is the file's content; `writes` every content written, in order."""
    ADAPTER = StartsStore                                                    # checked against it

    def __init__(self):
        """Never written."""
        self.starts = Starts()                                               # nothing kept
        self.writes: list[Starts] = []                                       # every write, in order
        self.reads = 0                                                       # how often it was read
        self.unreadable: str | None = None                                   # a reason: the next read sets it aside
        self.stuck: str | None = None                                        # a reason: it cannot even be set aside
        self.unwritable: Exception | None = None                             # what `write` raises

    async def read(self, stamp: str) -> StartsRead:
        """What is kept; nothing, and why, when the test made the file unreadable: it is gone from then on."""
        self.reads += 1                                                      # counted
        if self.stuck is not None:                                           # damaged, in a folder nobody may write
            raise OSError(13, self.stuck)                                    # as the system raises
        if self.unreadable is not None:                                      # damaged, as the test says
            why, self.unreadable, self.starts = self.unreadable, None, Starts()  # renamed away
            return StartsRead(Starts(), f"{STARTS_FILE}.unreadable-{stamp}: {why}")  # as the real store says it
        return StartsRead(self.starts, None)                                 # as stored

    async def write(self, starts: Starts) -> None:
        """Keep it; `ValueError` for what could not be read again, and what the test says that the disk answers."""
        stored(starts)                                                       # the same rule
        if self.unwritable is not None:                                      # the disk refuses
            raise self.unwritable                                            # as the system raises it
        self.starts = starts                                                 # the file, whole
        self.writes.append(starts)                                           # recorded
