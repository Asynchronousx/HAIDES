"""The scene `files_behind` (beside `files`, `files_sub` and `files_menu`): a desktop whose file manager comes forward
only for the program in front, as the third host's. The backend then leaves a path to the app's own window, and shows it
itself for a page in a browser (the fake file manager prints `REVEALED <absolute path>`, `tests/fakes/app.py`).

    .venv/bin/python -m tests.fakes.app --scene files --scene files_sub --scene files_menu --scene files_behind
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """The fake file manager's one word on it."""
    adapters.file_manager.behind = True                                      # it stays behind the app
