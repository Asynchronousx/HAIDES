"""The scene `head_need` (`--scene head_need`): a list where twelve sessions need you, made up, for the room of the
Sessions head (its words, its controls, «n need you» at every width of the bar).

- Fourteen background rows in one made-up folder: twelve need approval (a permission prompt), two finished their turn.
- The twelve waits are seeded in the fake seen store from twelve minutes and five seconds back, a minute apart, so
  that the head's oldest wait reads `12m` for the first minute of the app; no conversation is written, so the turns
  are never known and the seeded waits are kept.
- A `stop` of any row lists it stopped, with no process: calm. A test brings «12 need you» down to 2, then to none.

The list is read every second. Every name and path is made up; the entries are in the recorded shape.
"""
from __future__ import annotations

import time                                                                  # the seeded waits' instants
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/room"                                                      # every row's folder
WAITING = tuple(f"000000{n:02x}" for n in range(0x51, 0x5d))                 # the twelve rows that need you
CALM = ("0000005d", "0000005e")                                              # the two that finished their turn
T = 1794960000000                                                            # a made-up start, milliseconds
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # needs approval
DONE = {"state": "done", "status": "idle"}                                   # your turn
OLDEST_S = 12 * 60 + 5                                                       # the oldest wait at the start, seconds


def _entry(n: int, key: str, fields: dict, pid: "int | None") -> dict:
    """A background entry in the recorded shape; `pid` None: no process (stopped)."""
    entry = {"pid": pid, "id": key, "cwd": FOLDER, "kind": "background", "startedAt": T + 1000 * n,
             "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}", "name": f"made-up room {n}", **fields}
    return {k: v for k, v in entry.items() if v is not None}                 # a left-out field absent


class RoomCli(FakeClaudeCli):
    """The scene's `claude`: the fourteen rows as they stand; `stop` of any row makes it calm from the next read."""

    def __init__(self):
        """Nothing is stopped."""
        super().__init__(entries=[])                                         # replaced at every read
        self.stopped: set[str] = set()                                       # rows stopped by a `stop`

    def listing(self) -> list[dict]:
        """The rows as `claude agents --json --all` lists them now, the newest first."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(WAITING + CALM, 1):                          # each row
            if key in self.stopped:                                          # stopped: no process, calm
                rows.append(_entry(n, key, {"state": "stopped"}, None))
            else:                                                            # a process, needing you or done
                rows.append(_entry(n, key, APPROVAL if key in WAITING else DONE, 7100 + n))
        return rows[::-1]                                                    # the newest start first

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last stop
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def stop(self, session: str, cwd: str) -> CliResult:
        """Any row stops: listed from now on with no process."""
        self.outcomes["stop"] = (0, "", "")                                  # the answer of a stop
        self.stopped.add(session)                                            # calm from the next read
        return await super().stop(session, cwd)                              # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, the twelve waits seeded, and a read of the list every second."""
    adapters.cli = RoomCli()                                                 # the fourteen rows
    now = time.time()                                                        # the fake app's clock is the real one
    adapters.seen.waits = {key: (now - OLDEST_S + 60 * i, None) for i, key in enumerate(WAITING)}  # turns never known
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
