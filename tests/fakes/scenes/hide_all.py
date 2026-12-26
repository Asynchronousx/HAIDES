"""The scene `hide_all` (`--scene hide_all`, the edit mode's trash for every row): six made-up own rows in
`/home/user/rooms`, five running in the background and one stopped; the list read every second.

- A `stop` lists the row stopped from the next read (no process), as Claude Code lists a stopped background session;
  the FIRST `stop` of `STUCK` is refused in made-up words (code 1), every later one succeeds: a first `hide-all` says
  that one and leaves it, a second empties the list.
- A `respawn` (the command `restart`) of any row lists one more row, `NEWCOMER`, from that read on: a row arrives while
  the page is open, with no key and no press.

Given after `agents_row` (`--scene agents_row --scene hide_all`), the agent view's stand-in pty stays (its row can be
drawn above these); this scene's `claude` replaces that scene's two rows. Every name and path is made up; the entries
are in the recorded shape (Claude Code 2.1.322).
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

FOLDER = "/home/user/rooms"                                                  # every row's folder
KITCHEN, ATTIC, CELLAR, PORCH, ROOF, SHED = ("0000e006", "0000e005", "0000e004", "0000e003", "0000e002", "0000e001")
NEWCOMER = "0000e007"                                                        # the row that arrives
STUCK, STOPPED = CELLAR, SHED                                                # refuses its first stop; not running
NAMES = {KITCHEN: "kitchen plan", ATTIC: "attic boxes", CELLAR: "cellar shelves", PORCH: "porch paint",
         ROOF: "roof tiles", SHED: "garden shed", NEWCOMER: "newcomer"}      # each row's made-up name
T = 1795000000000                                                            # a made-up start, milliseconds
REFUSAL = "made-up: the cellar session refused to stop"                      # the first stop of `STUCK`
CALM = {"state": "done", "status": "idle"}                                   # its turn ended: your turn


def _entry(key: str, pid: "int | None") -> dict:
    """A background entry in the recorded shape: running with `pid`, stopped with None (no process, no status)."""
    started = T + 1000 * (int(key, 16) - 0xe000)                             # the larger key, the newer
    entry = {"pid": pid, "id": key, "cwd": FOLDER, "kind": "background", "startedAt": started,
             "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}", "name": f"made-up {NAMES[key]}",
             **(CALM if pid is not None else {"state": "stopped"})}          # the fixture's field order
    return {k: v for k, v in entry.items() if v is not None}                 # the left-out fields absent


class RoomsCli(FakeClaudeCli):
    """The scene's `claude`: the rows above as they stand now; `stop` stops (the first of `STUCK` refused); `respawn`
    makes `NEWCOMER` arrive."""

    def __init__(self):
        """Every row but `STOPPED` running; nothing refused yet; no newcomer."""
        super().__init__(entries=[])                                         # replaced at every read
        self.stopped: set[str] = {STOPPED}                                   # rows with no process
        self.refused = False                                                 # `STUCK`'s one refusal spent
        self.arrived = False                                                 # `NEWCOMER` listed

    def listing(self) -> list[dict]:
        """The rows as `claude agents --json --all` lists them now."""
        keys = [*NAMES][:-1] + ([NEWCOMER] if self.arrived else [])          # the six, then the newcomer
        return [_entry(key, None if key in self.stopped else 7100 + n) for n, key in enumerate(keys, 1)]

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def stop(self, session: str, cwd: str) -> CliResult:
        """Stopped from the next read; `STUCK`'s first stop refused in made-up words."""
        if session == STUCK and not self.refused:                            # its first stop
            self.refused = True                                              # the next one succeeds
            self.outcomes["stop"] = (1, "", REFUSAL + "\n")                  # refused, as Claude Code words it
        else:                                                                # any other stop
            self.outcomes["stop"] = (0, "", "")                              # done
            self.stopped.add(session)                                        # no process from now on
        return await super().stop(session, cwd)                              # recorded with its line

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`NEWCOMER` listed from now on; the row itself only recorded."""
        self.arrived = True                                                  # a row arrives
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, and a read of the list every second."""
    adapters.cli = RoomsCli()                                                # the six rows
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
