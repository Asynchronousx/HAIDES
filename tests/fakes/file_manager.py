"""A file manager that shows nothing: it keeps the paths it was asked to show, and says a path is there only when a
test named it."""
from __future__ import annotations

from pathlib import Path                                                     # what is shown
from typing import Callable                                                  # the optional listener

from ade.adapters.file_manager import FileManager, FileManagerError          # the adapter it stands for; its error


class FakeFileManager:
    """`revealed` holds every absolute path in order; `on_reveal`, when given, is told each one (the fake app prints
    it). `answer` is what `reveal` answers: `"item"`, `"folder"`, or a `FileManagerError` it raises. `there` holds the
    paths `exists` says are there (none by default); `home` is a made-up home folder. `behind`: a desktop whose file
    manager stays behind the app, so that the app's own window shows a path itself."""
    ADAPTER = FileManager                                                    # checked against it

    def __init__(self, on_reveal: Callable[[str], None] | None = None):
        """No folder is ever opened."""
        self.home = "/home/user"                                             # the fixtures' made-up home
        self.there: set[str] = set()                                         # what a test says is on disk
        self.revealed: list[str] = []                                        # what would have been shown
        self.answer: str | FileManagerError = "item"                         # the desktop selected it
        self.behind = False                                                  # it comes forward, whoever asks
        self._on_reveal = on_reveal                                          # told each path

    def reveal(self, path: Path) -> str:
        """Keep the path; show nothing. Raises the error a test set, before keeping anything."""
        if isinstance(self.answer, FileManagerError):                        # nothing could be started
            raise self.answer                                                # as the real one says it
        self.revealed.append(str(path))                                      # kept
        if self._on_reveal is not None:                                      # someone wants to know
            self._on_reveal(str(path))                                       # told
        return self.answer                                                   # `item` or `folder`

    def for_window(self, path: Path) -> str | None:
        """The path itself while `behind`, else None; the error a test set, as `reveal`."""
        if self.behind and isinstance(self.answer, FileManagerError):        # refused before any window
            raise self.answer                                                # as the real one says it
        return str(path) if self.behind else None                            # nothing is kept: nothing is shown

    def exists(self, path: Path) -> bool:
        """True only for a path a test named in `there`."""
        return str(path) in self.there                                       # nothing is looked at
