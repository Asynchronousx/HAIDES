"""The scene `hide_work` (`--scene hide_work`, what a hide says before its second press): seven made-up own rows in
`/home/user/rooms`. Three of them are at work and would be stopped: `KITCHEN` and `CELLAR` work, `ATTIC` waits for an
approval. The others are hidden with no stop at work: `PORCH` and `ROOF` run with their turn ended, `SHED` is not running,
and `DESK` is open in another terminal, busy there. Given after `tests.fakes.clis.five_accounts`, its rows stand with
those of the other CLIs, so that every row has a sign. Every name and path is made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.hide_all import (ATTIC, CELLAR, FOLDER, KITCHEN, PORCH, ROOF, SHED,  # the rooms, as they are
                                         RoomsCli)                           # named there; its `claude`

DESK_SID = "00000000-0000-4000-8000-00000000e0d5"                            # the one of another terminal
WORKS = {"state": "working", "status": "busy"}                               # at work
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # needs approval
AT_WORK = {KITCHEN: WORKS, ATTIC: WAITS, CELLAR: WORKS}                      # those a hide of every session stops at work
ROOMS = (KITCHEN, ATTIC, CELLAR, PORCH, ROOF, SHED)                          # the background ones


class WorkCli(RoomsCli):
    """The rooms with three at work, no refusal, and one session open in another terminal."""

    def __init__(self):
        """No stop is refused here."""
        super().__init__()
        self.refused = True                                                  # that one refusal is `hide_all`'s

    def listing(self) -> list[dict]:
        """The rooms as they stand, then the desk's."""
        rooms = [{**one, **(AT_WORK.get(one["id"], {}) if "pid" in one else {})} for one in super().listing()]
        return [*rooms, {"pid": 7199, "cwd": FOLDER, "kind": "interactive", "startedAt": 1795000009000,
                         "sessionId": DESK_SID, "name": "made-up desk notes", "status": "busy"}]


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, and a read of the list every second."""
    adapters.cli = WorkCli()                                                 # the seven rows
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
