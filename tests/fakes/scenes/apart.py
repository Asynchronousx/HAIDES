"""The scene `apart` (`--scene apart`): a parent that opens no window but writes down what it was asked, so that a
browser's test stands for it: a session's own window is a second page at the address with `?apart=<id>`. What the
backend says (`ParentLink`'s `APART` and `RAISE`) is kept in `windows.json` of the app's own folder, whole at each word.
"""
from __future__ import annotations

import json                                                                  # what the test reads
from pathlib import Path                                                     # the app's folder

from tests.fakes.parent_link import FakeParentLink                           # a parent that is a list


class WrittenParent(FakeParentLink):
    """`FakeParentLink` whose windows and raises are also in a file."""

    def __init__(self, path: Path):
        """`path`: the file."""
        super().__init__()                                                   # the lists
        self._path = path                                                    # written at each word

    def say_apart(self, out: list[dict[str, str | int]]) -> None:
        """The last list, written."""
        super().say_apart(out)                                               # kept
        self._write()

    def say_raise(self, id: str) -> None:
        """One more raised, written."""
        super().say_raise(id)                                                # kept
        self._write()

    def _write(self) -> None:
        """Both lists, in one file, never seen half written."""
        fresh = self._path.with_suffix(".new")                               # beside it
        fresh.write_text(json.dumps({"apart": self.apart, "raised": self.raised}))  # whole
        fresh.replace(self._path)                                            # in one step


def prepare(adapters, root: Path) -> None:
    """`adapters.parent` set: a session can have a window of its own."""
    adapters.parent = WrittenParent(root / "windows.json")                   # in place of none
