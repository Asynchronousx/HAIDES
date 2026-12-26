"""`lines.json` in memory: what is written is what the next read returns; nothing is touched on disk."""
from __future__ import annotations

import asyncio
from typing import Mapping

from ade.adapters.lines_file import LinesFile                                # the adapter it stands for


class FakeLinesFile:
    """`lines` is the file's content; `unwritable`: the disk refuses."""
    ADAPTER = LinesFile                                                      # checked against it

    def __init__(self, lines: "Mapping[str, str] | None" = None):
        """A first start, or what a last run left."""
        self.lines = dict(lines or {})
        self.unwritable: str | None = None

    async def read(self) -> dict[str, str]:
        """As kept."""
        return dict(self.lines)

    async def write(self, lines: Mapping[str, str]) -> None:
        """Keep them, or `OSError` when the test made the disk refuse."""
        if self.unwritable is not None:
            raise OSError(28, self.unwritable)
        await asyncio.sleep(0)                                               # a disk takes a moment
        self.lines = dict(lines)
