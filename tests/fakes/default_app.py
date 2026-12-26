"""A default program that opens nothing: it keeps the paths it was asked to open, and refuses as the real one does
for a kind a test names."""
from __future__ import annotations

from pathlib import Path                                                     # what is opened
from typing import Callable                                                  # the optional listener

from ade.adapters.default_app import FOLDER, PROGRAM, SPECIAL, DefaultApp, DefaultAppError  # the adapter, its words


class FakeDefaultApp:
    """`opened` holds every absolute path in order; `on_open`, when given, is told each one (the fake app prints it).
    `kinds` maps a path to `folder`, `special` or `program`: the real adapter's refusal words, decided from the kind a
    test set, since nothing is looked at here (no execute bit, no first bytes). `error`, when set, is raised for
    every path (no opener, or an opener that answered a failure: `unopened`)."""
    ADAPTER = DefaultApp                                                     # checked against it
    REASONS = {"folder": FOLDER, "special": SPECIAL, "program": PROGRAM}     # a kind → the real words

    def __init__(self, on_open: Callable[[str], None] | None = None):
        """Nothing is ever opened."""
        self.opened: list[str] = []                                          # what would have been opened
        self.kinds: dict[str, str] = {}                                      # path → a refused kind
        self.error: DefaultAppError | None = None                            # no opener, when a test says so
        self.front = False                                                   # the third host's way, when a test says so
        self._on_open = on_open                                              # told each path

    def open(self, path: Path) -> None:
        """Keep the path; open nothing. Raises the error a test set, or the refusal of the kind it named."""
        self._look(path)                                                     # as the real one looks
        self.opened.append(str(path))                                        # kept
        if self._on_open is not None:                                        # someone wants to know
            self._on_open(str(path))                                         # told

    def for_window(self, path: Path) -> str | None:
        """The path, when `front` says that only the app's window can open it; refused as `open` refuses."""
        if not self.front:                                                   # as on the first host
            return None                                                      # `open` does it
        self._look(path)                                                     # nothing is handed on before this
        return str(path)                                                     # for the window

    def _look(self, path: Path) -> None:
        """Raise the error a test set, or the refusal of the kind it named."""
        if self.error is not None:                                           # no opener could be started
            raise self.error                                                 # as the real one says it
        kind = self.kinds.get(str(path))                                     # a refused kind, or none
        if kind is not None:                                                 # not a plain file
            raise DefaultAppError(self.REASONS[kind])                        # the real words
