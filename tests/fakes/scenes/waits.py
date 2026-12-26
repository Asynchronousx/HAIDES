"""The scene `waits` (`--scene waits`, the list part A): who waits, for how long, and a list that changes
while the page is open, made up.

- `NEW` finished its turn and is the newest row: the calm row on top.
- `FLIP` finished its turn; each `restart` of it moves it on (your turn → needs approval → your turn …) and gives it
  a newer `startedAt`, as a restart may: listed under the calm `NEW` whatever the rule, it would jump to the top when
  it turns orange if the list still sorted by group.
- `LONG` needs approval (a permission prompt) and `SHORT` asks a question: the two that wait, their waits seeded in
  the fake seen store twelve minutes and five seconds back and three minutes and five seconds back (on the real
  clock: the fake app's), so that `12m` and `3m` hold for the first minute of the app; no conversation is written,
  so their turns are never known and the seeded waits are kept.
- `BUSY` works, `DONE` finished its turn.
- A `stop` of any row lists it stopped, with no process: so a test can make every orange row calm.

The list is read every second. Every name and path is made up; the entries are in the recorded shape (Claude Code
2.1.322).
"""
from __future__ import annotations

import time                                                                  # the seeded waits' instants
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/waits"                                                     # every row's folder
NEW, FLIP, LONG, SHORT, BUSY, DONE = "00000041", "00000042", "00000043", "00000044", "00000045", "00000046"
T = 1794950000000                                                            # a made-up start, milliseconds
STARTED = {NEW: 600, FLIP: 500, LONG: 400, SHORT: 300, BUSY: 200, DONE: 100}  # seconds after T: NEW the newest
CALM, WORKS = {"state": "done", "status": "idle"}, {"state": "working", "status": "busy"}  # your turn; working
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # needs approval
PHASES = (CALM, APPROVAL)                                                    # FLIP's two states, in turn
RESTART_LATER_MS = 60_000                                                    # how much newer each restart lists it
WAITED_S = {LONG: 12 * 60 + 5, SHORT: 3 * 60 + 5}                            # how long each has waited at the start


def _entry(key: str, started: int, state: str, status: "str | None", pid: "int | None" = None, **fields) -> dict:
    """A background entry in the recorded shape; `status` or `pid` None: the field left out."""
    entry = {"pid": pid, "id": key, "cwd": FOLDER, "kind": "background", "startedAt": started,
             "sessionId": f"00000000-0000-4000-8000-{int(key, 16):012x}", "name": f"made-up {NAMES[key]}",
             "status": status, "state": state, **fields}                     # the fixture's field order
    return {k: v for k, v in entry.items() if v is not None}                 # the left-out fields absent


NAMES = {NEW: "newest finished", FLIP: "flips when restarted", LONG: "waits the longest", SHORT: "asks a question",
         BUSY: "works", DONE: "finished"}                                    # each row's made-up name
FIXED = {NEW: CALM, LONG: APPROVAL, SHORT: {"state": "blocked", "status": "waiting", "waitingFor": "input needed"},
         BUSY: WORKS, DONE: CALM}                                            # the rows that do not flip


class WaitsCli(FakeClaudeCli):
    """The scene's `claude`: the list above as it stands; `respawn` of `FLIP` moves it on, `stop` of any row stops it."""

    def __init__(self):
        """`FLIP` is calm; nothing is stopped."""
        super().__init__(entries=[])                                         # replaced at every read
        self.phase, self.flip_started = 0, T + 1000 * STARTED[FLIP]          # FLIP's state and its listed start
        self.stopped: set[str] = set()                                       # rows stopped by a `stop`

    def listing(self) -> list[dict]:
        """The six rows as `claude agents --json --all` lists them now."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(STARTED, 1):                                 # each row
            started = self.flip_started if key == FLIP else T + 1000 * STARTED[key]  # FLIP's moves with a restart
            if key in self.stopped:                                          # stopped: no process
                rows.append(_entry(key, started, "stopped", None))           # calm, not running
                continue
            fields = PHASES[self.phase] if key == FLIP else FIXED[key]       # its state now
            rows.append(_entry(key, started, pid=7040 + n, **fields))        # a process
        return rows

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def stop(self, session: str, cwd: str) -> CliResult:
        """Any row stops: listed from now on with no process."""
        self.outcomes["stop"] = (0, "", "")                                  # the answer of a stop
        self.stopped.add(session)                                            # calm from the next read
        return await super().stop(session, cwd)                              # recorded with its line

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`FLIP` moves on and is listed newer; any other row is only recorded."""
        if session == FLIP:                                                  # the flipping row
            self.phase = (self.phase + 1) % len(PHASES)                      # its next state
            self.flip_started += RESTART_LATER_MS                            # a restart lists it newer
        self.stopped.discard(session)                                        # running again
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, the two waits seeded, and a read of the list every second."""
    adapters.cli = WaitsCli()                                                # the six rows
    now = time.time()                                                        # the fake app's clock is the real one
    adapters.seen.waits = {key: (now - seconds, None) for key, seconds in WAITED_S.items()}  # turns never known
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
