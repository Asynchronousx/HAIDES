"""The scene `switcher` (`--scene switcher`): the rows of `alive` (one that needs you, three at work, one whose turn
it is with a long name; the last run selected that one), a start on «the session alone» (nothing selected, the list
not drawn), and a list that changes while a check watches it. Every name and id is made up.

- `delete` of a row takes it out of the list, as Claude Code's `rm` does: the next read does not list it.
- A `restart` of `TURN` lists one more session (`ARRIVED`, then the next ids), as one started elsewhere would be: its
  turn, a process, the same folder. A restart of a working row moves it on, as in `alive`.

The list is read every second.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.scenes import alive, start_alone                            # the rows; the start
from tests.fakes.scenes.alive import FOLDER, T, TURN, YOUR_TURN, sid         # their folder, start, the device's row

ARRIVED = "00000081"                                                         # the first session a restart lists


def arrival(n: int) -> dict:
    """The n-th session a restart of `TURN` lists (1, 2, …), in the recorded shape: its turn, a process."""
    key = f"{0x80 + n:08x}"                                                  # `00000081`, `00000082`, …
    return {"pid": 7180 + n, "id": key, "cwd": FOLDER, "kind": "background", "startedAt": T + 1000 * (600 + n),
            "sessionId": sid(key), "name": f"made-up arrival {n}", **YOUR_TURN}  # the newest first


class SwitcherCli(alive.AliveCli):
    """`alive`'s `claude`, whose list loses a deleted row and gains one at each restart of `TURN`."""

    def __init__(self):
        """Every row of `alive`, none deleted, none arrived."""
        super().__init__()                                                   # the five rows
        self.gone: set[str] = set()                                          # deleted rows' ids
        self.arrived = 0                                                     # sessions listed by a restart

    def listing(self) -> list[dict]:
        """The rows as listed now: `alive`'s and the arrivals, the deleted ones left out."""
        rows = [*super().listing(), *(arrival(n) for n in range(1, self.arrived + 1))]  # all, in the list's order
        return [row for row in rows if row["id"] not in self.gone]           # but the deleted

    async def remove(self, session: str, cwd: str) -> CliResult:
        """`claude rm <id>`: the row is not listed from the next read on."""
        self.gone.add(session)                                               # gone
        return await super().remove(session, cwd)                            # recorded, a plain success

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """A restart of `TURN` lists one more session; any other as `alive` does."""
        if session == TURN:                                                  # the device's row
            self.arrived += 1                                                # listed from the next read
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """`alive`'s scene with this `claude`, and «Open on» the session alone."""
    alive.prepare(adapters, root)                                            # the folder, the conversations, the layout
    adapters.cli = SwitcherCli()                                             # the list that changes
    start_alone.prepare(adapters, root)                                      # nothing selected, no wing
