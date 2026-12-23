"""The second host's folder dialog: the first host's adapter (one dialog at a time, its bounds, its words) over the
second host's helper, `_folder_dialog_osascript.py`, which asks the system's own «choose folder» of `osascript` with
the first host's helper's protocol. Only the default command line differs."""
from __future__ import annotations

import sys                                                                   # the base interpreter
from pathlib import Path                                                     # the helper's file
from typing import Sequence                                                  # a command line

from ade.adapters.folder_dialog import FolderDialog                          # the first host's adapter
from ade.adapters.log import Log                                             # what failed, once
from ade.model.settings import FOLDER_DIALOG_CHECK_S, FOLDER_DIALOG_MAX_S    # the two bounds

HELPER = Path(__file__).resolve().with_name("_folder_dialog_osascript.py")   # run by its path, as a file


def default_helper() -> tuple[str, ...]:
    """The second host's helper's command line: the base interpreter, isolated, the helper by its path."""
    return (getattr(sys, "_base_executable", sys.executable), "-I", str(HELPER))  # never the app's environment


class MacFolderDialog(FolderDialog):
    """`FolderDialog` whose default helper is the second host's: the same construction and signature."""

    def __init__(self, log: Log, helper: Sequence[str] | None = None, max_s: float = FOLDER_DIALOG_MAX_S,
                 check_s: float = FOLDER_DIALOG_CHECK_S):
        """As the first host's; with `helper` None, the `osascript` helper."""
        super().__init__(log, default_helper() if helper is None else helper, max_s, check_s)  # the rest is its
