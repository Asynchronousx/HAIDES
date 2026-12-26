"""The scene `ready_mark` (`--scene ready_mark`): a list in which one session ends its turn while the page is up and
another row is in the pane, so that the «ready» mark can be read on the page, made up (modelled on `notice_stack`).

- `NEEDS` needs approval throughout: orange, «1 needs you».
- `HERE` finished its turn before the start (done, idle, a pid): the row the checks select into the pane.
- `WORKS` works throughout (working, busy, a pid).
- `FINISH` works; each `restart` moves it on: working → your turn → working …: its turn ends at the first restart,
  while `HERE` is in the pane, so that it is ready.
- `IDLE` finished its turn before the start: «your turn», grey (no event at the first read: never ready).

The list is read every second, visible or hidden. No made-up name or folder holds «ready», «working» or «turn» (the
filter matches pieces of words, `model.search`). Every name and path is made up; the entries are in the recorded
shape, as the scene `notice_stack` writes them.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
SHOP, GUIDE, BOOKS = f"{HOME}/shop", f"{HOME}/guide", f"{HOME}/books"        # the rows' folders
NEEDS, HERE, WORKS, FINISH, IDLE = "00000081", "00000082", "00000083", "00000084", "00000085"  # the rows' keys
NAMES = {NEEDS: "tidy the retry test", HERE: "write the api guide", WORKS: "round the invoice totals",
         FINISH: "split the config reader", IDLE: "update the lint rules"}   # each row's made-up name
FOLDERS = {NEEDS: SHOP, HERE: GUIDE, WORKS: BOOKS, FINISH: BOOKS, IDLE: BOOKS}  # each row's folder
T = 1795000000000                                                            # a made-up start, milliseconds
STARTED = {NEEDS: 500, HERE: 400, WORKS: 300, FINISH: 200, IDLE: 100}       # seconds after T: NEEDS on top
WORKING = {"state": "working", "status": "busy"}                             # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
PHASES = {NEEDS: (APPROVAL,), HERE: (YOUR_TURN,), WORKS: (WORKING,), FINISH: (WORKING, YOUR_TURN),  # each row's
          IDLE: (YOUR_TURN,)}                                                # states, in turn


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # unique per row


class ReadyMarkCli(FakeClaudeCli):
    """The scene's `claude`: the five rows as they stand; a `respawn` moves a row to its next state."""

    def __init__(self):
        """Every row in its first state."""
        super().__init__(entries=[])                                         # replaced at every read
        self.phase = {key: 0 for key in PHASES}                              # each row's state now

    def listing(self) -> list[dict]:
        """The five rows as `claude agents --json --all` lists them now."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(PHASES, 1):                                  # each row
            state = PHASES[key][self.phase[key]]                             # its state now
            rows.append({"pid": 7080 + n, "id": key, "cwd": FOLDERS[key], "kind": "background",
                         "startedAt": T + 1000 * STARTED[key], "sessionId": sid(key), "name": NAMES[key],
                         **state})                                           # the fixture's field order
        return rows                                                          # as written

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The row moves to its next state; recorded with its line."""
        if session in PHASES:                                                # one of the five
            self.phase[session] = (self.phase[session] + 1) % len(PHASES[session])  # its next state
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folders, and a read of the list every second, visible or hidden."""
    adapters.cli = ReadyMarkCli()                                            # the five rows
    for folder in (SHOP, GUIDE, BOOKS):                                      # each folder exists
        adapters.fs.add_dir(folder)                                          # on the fake disk
    adapters.store.settings = {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # a hidden page hears it quickly
