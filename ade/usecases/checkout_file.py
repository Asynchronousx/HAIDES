"""One file of a session's checkout, from the path a page names to what is on disk: confined, bounded, a problem said in
the app's words. The one way a file reaches the file pane: its text (`usecases.tree`), its text formatted
(`usecases.formatted`).
"""
from __future__ import annotations

import posixpath                                                             # paths inside the checkout
from dataclasses import dataclass                                            # what was read

from ade.adapters.fs_reader import BinaryFile, FsReader                      # the disk; a file not text
from ade.model.session import Row                                            # a session
from ade.model.settings import FILE_MAX_BYTES                                # the read's bound
from ade.usecases.changes import Changes                                     # the root, confinement


@dataclass(frozen=True)
class FileRead:
    """One text file read: `relative`, its path in the checkout with every link followed; its text up to the bound,
    `cut` when more was there; or `note`, why there is no text."""
    relative: str
    text: str = ""
    cut: bool = False
    note: str | None = None


async def place(changes: Changes, row: Row, path: str) -> tuple[str, str]:
    """Where the file the page names stands: its path in the row's checkout, every link followed, and on disk. A path
    that leaves the checkout is refused (`OutsideRoot`), and so is the checkout itself (`IsADirectoryError`)."""
    relative = await changes.confine(row, path)                              # inside the checkout, links followed
    if not relative:                                                         # the checkout itself
        raise IsADirectoryError(f"{path!r} names the checkout itself, not a file")  # refused
    return relative, posixpath.join(await changes.root(row), relative)       # the file on disk


async def read_file(fs: FsReader, changes: Changes, row: Row, path: str, most: int = FILE_MAX_BYTES) -> FileRead:
    """The file's text up to `most` bytes. A file that is not text, and a folder, are named in `note`, as they were
    asked for. A file that is not there, or cannot be read, raises `OSError`: the caller says it
    (`model.paths.unreadable`)."""
    relative, full = await place(changes, row, path)                         # inside the checkout
    try:
        text, cut = await fs.read_text(full, most)                           # bounded by the cap
    except BinaryFile as error:                                              # not text
        return FileRead(relative, note=_not_text(str(error), path))          # named as asked
    except IsADirectoryError:                                                # a folder clicked as a file
        return FileRead(relative, note=f"{relative}: a folder, not a file")  # said
    return FileRead(relative, text, cut)                                     # cut: more was there


def _not_text(said: str, path: str) -> str:
    """The reader's «not text» note (`<the absolute path it read>: <why>`) naming the file as it was asked. The
    adapter's words are pinned by its contract tests, so the why is taken after its last `: ` (no why holds one)."""
    return f"{path}: {said.rpartition(': ')[2]}"                             # `img.bin: not text`
