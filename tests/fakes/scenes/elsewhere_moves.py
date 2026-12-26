"""The scene `elsewhere_moves` (`--scene elsewhere_moves`): the default fixture's three rows are the app's own, and nothing
runs outside it at first. Each `restart` of an own row goes one step on, with no other change: `shop` and `review the
invoices` appear in other terminals; then `nightly numbers` comes before them; then `review the invoices` ends; then all
of them have ended. The list is read every second. Every name, folder and id is made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list
from tests.fakes.own import all_but                                          # the fakes' claim policy
from tests.fakes.scenes.elsewhere import HOME, INVOICES, SHOP, STRANGERS     # the two of the terminals

LATE = "sid:00000000-0000-4000-8000-0000000000e4"                            # the newest: first of them
NEWEST = {"cwd": f"{HOME}/books", "kind": "interactive", "pid": 7304, "startedAt": 1794508700000, "status": "busy",
          "sessionId": LATE[4:], "name": "nightly numbers"}
SHOPS, BILLS = STRANGERS[:2]                                                 # as `elsewhere` lists them
STEPS = ([], [SHOPS, BILLS], [NEWEST, SHOPS, BILLS], [NEWEST, SHOPS], [])    # who is there after each restart


class MovingCli(FakeClaudeCli):
    """The fixture's `claude`, the sessions elsewhere as the step has them."""

    def __init__(self):
        """Nothing elsewhere yet."""
        super().__init__()
        self.own, self.step = list(self.entries), 0                          # the app's rows; how far

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = [*self.own, *STEPS[self.step]]                        # every read sees the last step
        return await super().list_raw(cwd)

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """One step on; the last one stays."""
        self.step = min(self.step + 1, len(STEPS) - 1)
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folders, the strangers named so, and a read of the list every second."""
    adapters.cli = MovingCli()
    for entry in (SHOPS, BILLS, NEWEST):
        adapters.fs.add_dir(entry["cwd"])                                    # on the fake disk
    adapters.claim = all_but([SHOP, INVOICES, LATE])                         # not the app's own
    adapters.store.settings = {"poll_visible_s": 1.0}
