"""The sessions the app has started, in memory: what is written is what the next read returns. A test makes a file
unreadable or the disk refuse, and reads every write made."""
from __future__ import annotations

from typing import Iterable                                                  # what is written

from ade.adapters.held_store import HeldRead, HeldStore                      # what is faked
from ade.model.held.entry import Entry                                       # one session


class FakeHeldStore:
    """`files` maps a source's id to its sessions; `writes` holds every write, in order."""
    ADAPTER = HeldStore                                                      # checked against it

    def __init__(self):
        """No file yet."""
        self.files: dict[str, tuple[Entry, ...]] = {}                        # as they are on the disk
        self.writes: list[tuple[str, tuple[Entry, ...]]] = []                # every one
        self.set_aside: str | None = None                                    # a reason: the file could not be used
        self.unmovable: str | None = None                                    # a reason: nor moved: `read` raises
        self.unwritable: str | None = None                                   # a reason: `write` raises

    async def read(self, source: str) -> HeldRead:
        """The sessions of a source, or as the test said."""
        if self.unmovable is not None:                                       # it stays where it is
            raise OSError(13, self.unmovable)
        if self.set_aside is not None:                                       # nothing is left of it here
            return HeldRead((), self.set_aside)
        return HeldRead(self.files.get(source, ()))

    async def write(self, source: str, entries: Iterable[Entry]) -> None:
        """Kept, or refused as the test said."""
        if self.unwritable is not None:                                      # the disk is full
            raise OSError(28, self.unwritable)
        self.files[source] = tuple(entries)
        self.writes.append((source, self.files[source]))
