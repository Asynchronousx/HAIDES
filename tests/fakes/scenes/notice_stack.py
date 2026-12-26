"""The scene `notice_stack` (`--scene notice_stack`): a list that changes while the page is open, so that the notice
at the top of the window has events to name, made up.

- `CALM` finished its turn; a restart only records it. The checks attach it in the pane first: it never raises an
  event.
- `FIRST`, `SECOND`, `THIRD`, `FOURTH` work; each `restart` of one moves it on: working → needs approval → working …:
  a «needs you» every second restart, starting with the first. `FOURTH`'s name is sixty characters long, for the
  narrow window.
- `TURN` works; each `restart` moves it on: working → your turn → needs approval → working …: a «finished» at the
  first restart, a «needs you» at the second.

A restart reads the list at once (`Lifecycle.restart`); the list is also read every second, visible or hidden. Every
name and path is made up; the entries are in the recorded shape, as the scene `notices` writes them.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/notice-stack"                                              # every row's folder
CALM, FIRST, SECOND, THIRD, FOURTH, TURN = (                                 # the six rows
    "00000061", "00000062", "00000063", "00000064", "00000065", "00000066")
LONG = "made-up fourth, a name long enough to be cut short in a line"         # sixty characters
NAMES = {CALM: "made-up calm", FIRST: "made-up first", SECOND: "made-up second", THIRD: "made-up third",
         FOURTH: LONG, TURN: "made-up turn"}                                 # each row's made-up name
T = 1794960000000                                                            # a made-up start, milliseconds
STARTED = {CALM: 600, FIRST: 500, SECOND: 400, THIRD: 300, FOURTH: 200, TURN: 100}  # seconds after T: CALM on top
WORKS = {"state": "working", "status": "busy"}                               # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
ASKING = (WORKS, APPROVAL)                                                   # a row that turns «needs approval»
PHASES = {CALM: (YOUR_TURN,), FIRST: ASKING, SECOND: ASKING, THIRD: ASKING, FOURTH: ASKING,  # each row's states,
          TURN: (WORKS, YOUR_TURN, APPROVAL)}                                # in turn


class NoticeStackCli(FakeClaudeCli):
    """The scene's `claude`: the six rows as they stand; a `respawn` moves a row to its next state."""

    def __init__(self):
        """Every row in its first state."""
        super().__init__(entries=[])                                         # replaced at every read
        self.phase = {key: 0 for key in PHASES}                              # each row's state now

    def listing(self) -> list[dict]:
        """The six rows as `claude agents --json --all` lists them now."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(PHASES, 1):                                  # each row
            state = PHASES[key][self.phase[key]]                             # its state now
            rows.append({"pid": 7060 + n, "id": key, "cwd": FOLDER, "kind": "background",
                         "startedAt": T + 1000 * STARTED[key], "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}",
                         "name": NAMES[key], **state})                       # the fixture's field order
        return rows                                                          # as written

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The row moves to its next state; recorded with its line."""
        if session in PHASES:                                                # one of the six
            self.phase[session] = (self.phase[session] + 1) % len(PHASES[session])  # its next state
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, and a read of the list every second, visible or hidden."""
    adapters.cli = NoticeStackCli()                                          # the six rows
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # a hidden page hears it quickly
