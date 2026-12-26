"""The scene `waiting` (`--scene waiting`): a session whose turn ends while a program that it started runs on, made up. Its
list says `working` and `busy` before and after (Claude Code 2.1.358); its transcript, a real file, says which it is.

- `NEEDS` needs approval, `WORKS` works, `HERE` finished before the start (the row the checks select), all throughout.
- `BUILD` works; each `restart` moves it on: working → its turn over, a program runs on → your turn → working …
- `CUT` works; its first `restart` ends its turn by its person's hand, a program runs on; the next one ends that.

The list is read every second, visible or hidden. No name or folder holds a word of a state. All is made up.
"""
from __future__ import annotations

import json                                                                  # a transcript's lines
from datetime import datetime, timezone                                      # when each was written
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list
from tests.fakes.scenes.ready_mark import APPROVAL, BOOKS, GUIDE, SHOP, T, WORKING, YOUR_TURN, sid  # as there

NEEDS, WORKS, HERE, BUILD, CUT = "00000091", "00000092", "00000093", "00000094", "00000095"  # the rows' keys
NAMES = {NEEDS: "tidy the retry test", WORKS: "round the invoice totals", HERE: "write the api guide",
         BUILD: "split the config reader", CUT: "update the lint rules"}     # each row's made-up name
FOLDERS = {NEEDS: SHOP, WORKS: BOOKS, HERE: GUIDE, BUILD: BOOKS, CUT: SHOP}  # each row's folder
MOVES = (WORKING, WORKING, YOUR_TURN)                                        # its list says one thing of the first two
PHASES = {NEEDS: (APPROVAL,), WORKS: (WORKING,), HERE: (YOUR_TURN,), BUILD: MOVES, CUT: MOVES}  # in turn


def _line(second: int, **fields) -> dict:
    """A line of a transcript, `second` seconds after the sessions began."""
    at = datetime.fromtimestamp(T / 1000 + 600 + second, timezone.utc).isoformat().replace("+00:00", "Z")
    return {**fields, "timestamp": at}


ASKED = _line(0, type="user", origin={"kind": "human"}, message={"role": "user", "content": "build it"})
SAID = _line(8, type="assistant", message={"role": "assistant", "id": "m1", "stop_reason": "end_turn", "content": [
    {"type": "text", "text": "The build runs. I go on once it is there."}]})
OVER = _line(9, type="system", subtype="turn_duration", durationMs=9000)
STOPPED = _line(5, type="user", message={"role": "user", "content": [
    {"type": "text", "text": "[Request interrupted by user]"}]})
TOLD = {BUILD: ((ASKED,), (ASKED, SAID, OVER), (ASKED, SAID, OVER)),
        CUT: ((ASKED,), (ASKED, STOPPED), (ASKED, STOPPED)), WORKS: ((ASKED,),)}  # each phase's transcript


class WaitingCli(FakeClaudeCli):
    """The scene's `claude`: the rows as they stand; a `respawn` moves a row to its next state."""

    def __init__(self, folder: Path, transcripts):
        """Every row in its first state; `folder` holds the real transcripts, `transcripts` reads the same."""
        super().__init__(entries=[])                                         # replaced at every read
        self.phase, self._folder, self._transcripts = {key: 0 for key in PHASES}, folder, transcripts
        folder.mkdir(parents=True, exist_ok=True)                            # as Claude Code lays them out
        for key in TOLD:
            self._write(key)

    def _write(self, key: str) -> None:
        """The row's transcript as its phase has it."""
        path = self._folder / f"{sid(key)}.jsonl"
        data = b"".join(json.dumps(line).encode() + b"\n" for line in TOLD[key][self.phase[key]])
        path.write_bytes(data)                                               # what its end says
        self._transcripts.files[path] = data                                 # and what the panels read

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = [{"pid": 7090 + n, "id": key, "cwd": FOLDERS[key], "kind": "background", "startedAt": T - 1000 * n,
                         "sessionId": sid(key), "name": NAMES[key], **PHASES[key][self.phase[key]]}
                        for n, key in enumerate(PHASES, 1)]                  # the newest first
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The row moves to its next state; recorded with its line."""
        self.phase[session] = (self.phase[session] + 1) % len(PHASES[session])
        if session in TOLD:
            self._write(session)
        return await super().respawn(session, cwd)                           # recorded with its line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folders, and a read of the list every second, visible or hidden."""
    adapters.cli = WaitingCli(Path(root) / "projects" / "-home-user-books", adapters.transcripts)
    for folder in (SHOP, GUIDE, BOOKS):                                      # each folder exists
        adapters.fs.add_dir(folder)                                          # on the fake disk
    adapters.store.settings = {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # a hidden page hears it quickly
