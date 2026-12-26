"""`sources.json` in memory: what is written is what the next read returns; nothing is touched on disk. A test makes the
file unreadable or the disk refuse a write, and reads every write made; it says which folders are there (`folders`),
where a link leads (`links`), which ones the disk cannot make (`absent`), and reads which ones were made (`made`)."""
from __future__ import annotations

from typing import Sequence                                                  # what is written

from ade.adapters.sources_store import SOURCES_FILE, SourcesRead, SourcesStore  # the adapter it stands for
from ade.model.source_list import AddedSource, stored                        # one source; the list's own rule


class FakeSourcesStore:
    """`sources` is the file's content; `writes` every content written, in order."""
    ADAPTER = SourcesStore                                                   # checked against it

    def __init__(self):
        """A first start: no file."""
        self.sources: tuple[AddedSource, ...] = ()                           # none added
        self.first_name = ""                                                 # the default account has no name
        self.writes: list[tuple[AddedSource, ...]] = []                      # every write, in order
        self.unreadable: str | None = None                                   # a reason: the next read sets it aside
        self.unwritable: str | None = None                                   # a reason: `write` raises with it
        self.folders: set[str] = set()                                       # those there are, one of `files` left out
        self.files: set[str] = set()                                         # a file has that name
        self.absent: set[str] = set()                                        # what they would stand in is not there
        self.made: list[str] = []                                            # every folder made, in order
        self.links: dict[str, str] = {}                                      # a folder → where it leads

    async def read(self, stamp: str) -> SourcesRead:
        """The list; none, and why, when the test made the file unreadable: it is gone from then on."""
        if self.unreadable is not None:                                      # damaged, as the test says
            why, self.unreadable, self.sources = self.unreadable, None, ()   # renamed away
            return SourcesRead((), f"{SOURCES_FILE}.unreadable-{stamp}: {why}")  # as the real store says it
        return SourcesRead(self.sources, None, self.first_name)              # as stored

    async def write(self, sources: Sequence[AddedSource], first_name: str = "") -> None:
        """Keep a copy; `ValueError` for a list that could not be read again, `OSError` when the test made the disk
        refuse."""
        stored(sources, first_name)                                          # the same rule
        if self.unwritable is not None:                                      # the disk refuses
            raise OSError(28, self.unwritable)                               # as the system raises
        self.sources, self.first_name = tuple(sources), first_name           # the file, whole
        self.writes.append(self.sources)                                     # recorded

    async def make(self, folder: str) -> bool:
        """Made, unless it is there; `NotADirectoryError` for one of `files`, `FileNotFoundError` for one of
        `absent`."""
        if folder in self.files:                                             # as the test says
            raise NotADirectoryError(20, "a file has that name", folder)     # as the real one
        if folder in self.absent:                                            # no folder to make it in
            raise FileNotFoundError(2, "No such file or directory", folder)  # as the system raises
        if folder in self.folders:                                           # there already
            return False                                                     # as it was
        self.folders.add(folder)                                             # there from now on
        self.made.append(folder)                                             # recorded
        return True                                                          # made here

    async def there(self, path: str) -> bool:
        """One of `folders`, or of `files`."""
        return path in self.folders or path in self.files                    # as the test says

    async def real(self, folders: Sequence[str]) -> tuple[str, ...]:
        """Each where `links` leads it, or as given."""
        return tuple(self.links.get(folder, folder) for folder in folders)   # in order
