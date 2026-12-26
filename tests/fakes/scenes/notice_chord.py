"""The scene `notice_chord` (`--scene notice_chord`): a list in which one restart moves several rows in the same read,
so that one push draws several lines of the notice at once, made up.

- `CALM` finished its turn; a restart only records it. The checks attach it in the pane first: it never raises an
  event.
- `A`, `B`, `C` and `E` work; each move takes one of them working → your turn → working …: a «finished» every second
  move, starting with the first.
- `D` works; each move takes it working → needs approval → working …: a «needs you» every second move.
- A `restart` of `A` moves `A`, `B` and `C` together; of `D`, `D`, `A` and `B` together; of any other row, that row
  alone.

A restart reads the list at once (`Lifecycle.restart`); the list is also read every second, visible or hidden. Every
name and path is made up; the entries are in the recorded shape, as the scene `notice_stack` writes them.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/notice-chord"                                              # every row's folder
CALM, A, B, C, D, E = ("00000071", "00000072", "00000073", "00000074", "00000075", "00000076")  # the six rows
NAMES = {CALM: "made-up calm", A: "made-up a", B: "made-up b", C: "made-up c", D: "made-up d",  # each row's
         E: "made-up e"}                                                     # made-up name
T = 1794960000000                                                            # a made-up start, milliseconds
STARTED = {CALM: 600, A: 500, B: 400, C: 300, D: 200, E: 100}                # seconds after T: CALM on top
WORKS = {"state": "working", "status": "busy"}                               # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
TURNS, ASKING = (WORKS, YOUR_TURN), (WORKS, APPROVAL)                        # the two ways a row moves
PHASES = {CALM: (YOUR_TURN,), A: TURNS, B: TURNS, C: TURNS, D: ASKING, E: TURNS}  # each row's states, in turn
MOVES = {A: (A, B, C), D: (D, A, B)}                                         # a restart that moves several rows


class NoticeChordCli(FakeClaudeCli):
    """The scene's `claude`: the six rows as they stand; a `respawn` moves its rows to their next state."""

    def __init__(self):
        """Every row in its first state."""
        super().__init__(entries=[])                                         # replaced at every read
        self.phase = {key: 0 for key in PHASES}                              # each row's state now

    def listing(self) -> list[dict]:
        """The six rows as `claude agents --json --all` lists them now."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(PHASES, 1):                                  # each row
            state = PHASES[key][self.phase[key]]                             # its state now
            rows.append({"pid": 7160 + n, "id": key, "cwd": FOLDER, "kind": "background",
                         "startedAt": T + 1000 * STARTED[key], "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}",
                         "name": NAMES[key], **state})                       # the fixture's field order
        return rows                                                          # as written

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The rows the restart moves go to their next state, before the next read; recorded with its line."""
        for key in MOVES.get(session, (session,) if session in PHASES else ()):  # its rows, or none
            self.phase[key] = (self.phase[key] + 1) % len(PHASES[key])       # each one's next state
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, and a read of the list every second, visible or hidden."""
    adapters.cli = NoticeChordCli()                                          # the six rows
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # a hidden page hears it quickly
