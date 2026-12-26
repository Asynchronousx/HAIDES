"""The scene `working_only` (`--scene working_only`): one session in each state the list draws, in three folders, for the
filter's «Working» and for the row's colours in every state. Every name, id and path is made up.

- `NEEDS` needs approval and `ASKS` asks a question (orange), `WORKS` works (the accent), `READY` finished while nobody
  looked (its green): the four that are active. `READY` is ready from the start: `ready.json` as the last run left it.
- `TURN` finished its turn, `STOPPED` and `FAILED` are not running, `ELSEWHERE` is open in another terminal: the four
  at rest.
- A `restart` of `WORKS` ends its turn, and the next one makes it work again. A `stop` of any row lists it stopped, so
  that a check can leave no session active.

The list is read every second. The entries are in the recorded shape, as the scene `ready_mark` writes them.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
SHOP, GUIDE, BOOKS = f"{HOME}/shop", f"{HOME}/guide", f"{HOME}/books"        # three, three and two rows
NEEDS, ASKS, WORKS, READY = "000000c1", "000000c2", "000000c3", "000000c4"   # the active rows' keys
TURN, STOPPED, FAILED = "000000c5", "000000c6", "000000c7"                   # the rows at rest
ELSEWHERE_SID = "00000000-0000-4000-8000-0000000000c8"                       # the interactive row's conversation
ELSEWHERE = f"sid:{ELSEWHERE_SID}"                                           # its key
T = 1795200000000                                                            # a made-up start, milliseconds
WORKING, YOUR_TURN = {"state": "working", "status": "busy"}, {"state": "done", "status": "idle"}  # at work; its turn
ROWS = {                                                                     # key → its name, folder, state; newest first
    TURN: ("write the api guide", GUIDE, YOUR_TURN),                         # at rest, on top
    NEEDS: ("tidy the retry test", SHOP, {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}),
    STOPPED: ("round the invoice totals", BOOKS, {"state": "stopped"}),      # not running
    WORKS: ("split the config reader", SHOP, WORKING),                       # the accent
    READY: ("add the missing tests", BOOKS, YOUR_TURN),                      # «ready», by the kept marks
    FAILED: ("update the lint rules", SHOP, {"state": "failed"}),            # not running
    ASKS: ("name the new endpoint", GUIDE, {"state": "blocked", "status": "waiting", "waitingFor": "input needed"}),
}
ACTIVE = [NEEDS, WORKS, READY, ASKS]                                         # what «Working» draws, in the list's order


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # unique per row


class WorkingOnlyCli(FakeClaudeCli):
    """The scene's `claude`: the rows as they stand; a `respawn` of `WORKS` turns it, a `stop` of any row stops it."""

    def __init__(self):
        """Every row as `ROWS` says; nothing stopped."""
        super().__init__(entries=[])                                         # replaced at every read
        self.works, self.stopped = True, set()                               # `WORKS` at work; the rows a `stop` stopped

    def listing(self) -> list[dict]:
        """The rows as `claude agents --json --all` lists them now."""
        rows = [{"pid": 7201, "cwd": GUIDE, "kind": "interactive", "startedAt": T, "sessionId": ELSEWHERE_SID,
                 "name": "check the old links"}]                             # open in another terminal: the oldest
        for n, (key, (name, folder, state)) in enumerate(ROWS.items(), 1):   # each background row
            state = YOUR_TURN if key == WORKS and not self.works else state  # its turn ended
            state = {"state": "stopped"} if key in self.stopped else state   # stopped by a `stop`
            pid = {} if state["state"] in ("stopped", "failed") else {"pid": 7201 + n}  # no process when not running
            rows.append({**pid, "id": key, "cwd": folder, "kind": "background", "startedAt": T + 1000 * (100 - n),
                         "sessionId": sid(key), "name": name, **state})      # the fixture's field order
        return rows                                                          # as written

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`WORKS` ends its turn, or works again; recorded with its line."""
        self.works = self.works != (session == WORKS)                        # turned by its own restart alone
        self.stopped.discard(session)                                        # running again
        return await super().respawn(session, cwd)                           # recorded with its line

    async def stop(self, session: str, cwd: str) -> CliResult:
        """The row is listed from now on with no process."""
        self.outcomes["stop"] = (0, "", "")                                  # the answer of a stop
        self.stopped.add(session)                                            # at rest from the next read
        return await super().stop(session, cwd)                              # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, the mark the last run kept, the folders, and a read of the list every second."""
    adapters.cli = WorkingOnlyCli()                                          # the eight rows
    adapters.ready.ready = [READY]                                           # ready at the last close, not looked at
    for folder in (SHOP, GUIDE, BOOKS):                                      # each folder exists
        adapters.fs.add_dir(folder)                                          # on the fake disk
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
