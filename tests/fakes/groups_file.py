"""`groups.json` in memory: what is written is what the next read returns; nothing is touched on disk. A test (or a
scene) sets the groups a last run wrote, makes the file unreadable or the disk refuse a write, and reads every write."""
from __future__ import annotations

from typing import Sequence                                                  # what is written

from ade.adapters.groups_file import GroupsFile, GroupsRead                  # the adapter it stands for
from ade.model.groups import Group                                           # what is kept


class FakeGroupsFile:
    """`groups` is the file's content; `writes` every content written, in order."""
    ADAPTER = GroupsFile                                                     # checked against it

    def __init__(self, groups: Sequence[Group] = ()):
        """A first start: no file; or the file a last run left."""
        self.groups: tuple[Group, ...] = tuple(groups)                       # the file's content
        self.writes: list[tuple[Group, ...]] = []                            # every write, in order
        self.damaged: str | None = None                                      # a reason: set aside at the next read
        self.lost = 0                                                        # groups of it that do not read: the same
        self.unwritable: str | None = None                                   # a reason: `write` raises with it

    async def read(self, stamp: str) -> GroupsRead:
        """The groups; none, and why, when the test damaged the file."""
        if self.damaged is not None:                                         # as the test says
            why, self.damaged, self.groups = self.damaged, None, ()          # set aside once
            return GroupsRead((), f"groups.json.unreadable-{stamp}: {why}")  # as the real one says it
        if self.lost:                                                        # one of several: the others are kept
            lost, self.lost = self.lost, 0                                   # set aside once
            return GroupsRead(self.groups, f"groups.json.unreadable-{stamp}: made-up damage", lost)
        return GroupsRead(self.groups, None)                                 # as kept

    async def write(self, groups: Sequence[Group]) -> None:
        """Keep a copy, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.groups = tuple(groups)                                          # the file, whole
        self.writes.append(self.groups)                                      # recorded
