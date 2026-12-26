"""The second host's folder dialog: the first host's adapter (one dialog at a time, its bound, its words) over a helper of
its own, `_folder_dialog_osascript`, which has `osascript` open the system's own panel, with the first host's helper's
protocol. It is started as the app's other helpers are (`self_exec`), so the packaged app has the dialog too."""
from __future__ import annotations

import os                                                                    # whether osascript can be run
from typing import Sequence                                                  # a command line

from ade.adapters.folder_dialog import FolderDialog                          # the first host's adapter
from ade.adapters.log import Log                                             # what failed, once
from ade.adapters.macos._folder_dialog_osascript import OSASCRIPT            # what the helper runs
from ade.adapters.self_exec import helper_argv                               # the helper's line, from source or packaged
from ade.model.settings import FOLDER_DIALOG_CHECK_S, FOLDER_DIALOG_MAX_S    # the two bounds


class MacFolderDialog(FolderDialog):
    """`FolderDialog` whose default helper is the second host's: the same construction and signature."""

    def __init__(self, log: Log, helper: Sequence[str] | None = None, max_s: float = FOLDER_DIALOG_MAX_S,
                 check_s: float = FOLDER_DIALOG_CHECK_S):
        """As the first host's; with `helper` None, the `osascript` helper."""
        super().__init__(log, helper_argv("folder-dialog") if helper is None else helper, max_s, check_s)  # the rest is its

    async def available(self) -> bool:
        """Whether the system's `osascript` can be run. Every start of the app waits for this answer, so nothing is
        started for it: that system has the program and its dialog, and a missing one is «none», logged once."""
        return os.access(OSASCRIPT, os.X_OK) or self._none(f"{OSASCRIPT} cannot be run")  # asked of the disk
