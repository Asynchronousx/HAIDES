"""The scene `notices` (`--scene notices`): a list that changes while the page is open, so that desktop
notifications have events to show, made up.

- `ASKS` works; each `restart` of it moves it on: working → needs approval → working …: a «needs you» every second
  restart, starting with the first.
- `ENDS` works; each `restart` of it moves it on: working → your turn → working …: a «finished» every second
  restart, starting with the first.
- `CALM` finished its turn; a restart only records it.

A restart reads the list at once (`Lifecycle.restart`); the list is also read every second, visible or hidden, so
that a hidden page still hears it quickly. Every name and path is made up; the entries are in the recorded shape
(Claude Code 2.1.322).
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/notices"                                                   # every row's folder
ASKS, ENDS, CALM = "00000051", "00000052", "00000053"                         # the three rows
NAMES = {ASKS: "made-up asks", ENDS: "made-up ends", CALM: "made-up calm"}  # each row's made-up name
T = 1794960000000                                                            # a made-up start, milliseconds
STARTED = {ASKS: 300, ENDS: 200, CALM: 100}                                  # seconds after T: ASKS on top
WORKS = {"state": "working", "status": "busy"}                               # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
PHASES = {ASKS: (WORKS, APPROVAL), ENDS: (WORKS, YOUR_TURN), CALM: (YOUR_TURN,)}  # each row's states, in turn


class NoticesCli(FakeClaudeCli):
    """The scene's `claude`: the three rows as they stand; a `respawn` moves a row to its next state."""

    def __init__(self):
        """Every row in its first state."""
        super().__init__(entries=[])                                         # replaced at every read
        self.phase = {key: 0 for key in PHASES}                              # each row's state now

    def listing(self) -> list[dict]:
        """The three rows as `claude agents --json --all` lists them now."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(PHASES, 1):                                  # each row
            state = PHASES[key][self.phase[key]]                             # its state now
            rows.append({"pid": 7050 + n, "id": key, "cwd": FOLDER, "kind": "background",
                         "startedAt": T + 1000 * STARTED[key], "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}",
                         "name": NAMES[key], **state})                       # the fixture's field order
        return rows                                                          # as written

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The row moves to its next state; recorded with its line."""
        if session in PHASES:                                                # one of the three
            self.phase[session] = (self.phase[session] + 1) % len(PHASES[session])  # its next state
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, and a read of the list every second, visible or hidden."""
    adapters.cli = NoticesCli()                                              # the three rows
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # a hidden page hears it quickly
