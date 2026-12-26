"""The scene `unnamed` (`--scene unnamed`): sessions that nobody has named yet, three of them in one folder. Every id,
name and folder is made up.

- `CALM` finished its turn and has a name: the checks attach it first.
- `ASKS`, `ENDS`, `RESTS` have none, all three in `SHOP`. Each `restart` moves one on: `ASKS` works → needs approval,
  `ENDS` works → your turn; `RESTS` gets its CLI's name (`TITLE`), as at a first prompt.
- `LETTER` has a name, in another folder.
- `OUT` has none and runs in a plain terminal outside the app.
- `GONE` had none when the person hid it, two hours ago.

The list is read every second, visible or hidden.
"""
from __future__ import annotations

import time                                                                  # the record's instant
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from ade.model.record import HIDDEN, Entry, Record                           # what the last run wrote
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list
from tests.fakes.own import all_but                                          # the fakes' claim policy

SHOP, LETTERS = "/home/user/shop", "/home/user/letters"                      # the two folders
CALM, ASKS, ENDS, RESTS, LETTER, GONE = (                                    # each one's short id
    "b1946ac9", "3cc41e53", "9f2b7a10", "07d1c2aa", "5be0c7d2", "c04e77f1")
TITLE = "count the parcels"                                                  # what `RESTS` is called once it is
WORKS = {"state": "working", "status": "busy"}                               # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
ROWS = {CALM: (SHOP, "tidy the price list", (YOUR_TURN,)), ASKS: (SHOP, None, (WORKS, APPROVAL)),  # each one's folder,
        ENDS: (SHOP, None, (WORKS, YOUR_TURN)), RESTS: (SHOP, None, (YOUR_TURN, {**YOUR_TURN, "name": TITLE})),
        LETTER: (LETTERS, "answer the supplier", (YOUR_TURN,))}              # its name if any, its states in turn


def sid(short: str) -> str:
    """The conversation's id: it begins with the short one."""
    return f"{short}-7b1d-4c02-9a6e-0f2d51c8e744"


OUT = f"sid:{sid('6fd0a1b4')}"                                               # its row's key: it has no short id
STRANGER = {"cwd": LETTERS, "kind": "interactive", "pid": 7301, "startedAt": 1794508600000, "sessionId": sid("6fd0a1b4")}


class UnnamedCli(FakeClaudeCli):
    """The scene's `claude`: the rows as they stand; a `respawn` moves one to its next state."""

    def __init__(self):
        """Every row in its first state."""
        self.phase = dict.fromkeys(ROWS, 0)
        super().__init__(entries=self.listing())

    def listing(self) -> list[dict]:
        """The sessions as `claude agents --json --all` lists them now."""
        rows = [STRANGER]
        for n, (key, (folder, name, states)) in enumerate(ROWS.items()):     # the first one on top
            rows.append({"pid": 7100 + n, "id": key, "cwd": folder, "kind": "background", "sessionId": sid(key),
                         "startedAt": 1794508900000 - 1000 * n, **({"name": name} if name else {}),
                         **states[self.phase[key]]})
        return rows

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The row in its next state; recorded with its line."""
        if session in ROWS:
            self.phase[session] = (self.phase[session] + 1) % len(ROWS[session][2])
            self.entries = self.listing()                                    # every read from now on
        return await super().respawn(session, cwd)


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folders, the session outside, the hidden one."""
    now = time.time()                                                        # the app's clock: the real one
    adapters.cli, adapters.claim = UnnamedCli(), all_but([OUT])              # all the app's own but one
    for folder in (SHOP, LETTERS):
        adapters.fs.add_dir(folder)
    gone = Entry(session_id=sid(GONE), id=GONE, pid=None, kind="background", name=None, label=None, cwd=SHOP,
                 first_started_at=1794508000000, last_listed=now - 7300, state=HIDDEN, hidden_at=now - 7200)
    adapters.record.record = Record(None, {gone.session_id: gone})           # as the last run wrote it
    adapters.store.settings = {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # a hidden page hears it quickly
