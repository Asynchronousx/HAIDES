"""The scene `bring` (`--scene bring`): sessions of another terminal brought here, made up. Every row is
in `FOLDER`, in the recorded shapes (an interactive entry lists `cwd`, `kind`, `name`, `pid`, `sessionId`,
`startedAt`, `status`: Claude Code 2.1.331).

- `HERE`: an interactive row with a `sessionId`: its card carries the control; a bring ends it there (its pid leaves
  the list) and continues it here as the background row `HERE_BG`, the same `sessionId`.
- `PID_ONLY`: an interactive row with no `sessionId` (keyed `pid:`): its card has no control.
- `STAYS`: its hang-up leaves it listed: «It did not end there.» after the bound.
- `REFUSES`: its hang-up is refused by the system: «It did not end there. Operation not permitted Nothing was changed.»
- `NO_RESUME`: it ends there; its first resume fails with words, the next one works (↵ or a click tries again).
- `COPIES`: it ends there; its resume lists a background row with another `sessionId`, `COPY`: «a copy».
- `MOVES`: a `restart` of `SLASH_BG` lists it as the background row `MOVES_BG`, the same `sessionId`: what `/bg` typed in
  the other terminal gives.
- `BUSY`: a background row that works (a pending `restart` is armed on it).
- `GO`: the trigger that lets a held step go: every hang-up and every resume waits until a `restart` of `GO` frees one
  (the fakes end and resume at once otherwise, and «Bringing it here…» would last a few milliseconds).
- `SLASH_BG`: the trigger of `MOVES`' `/bg`.

The file `notes.txt` is in the folder. The list is read every second. Every name, path and id is made up.
"""
from __future__ import annotations

import asyncio                                                               # a held step waits
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult, CommandLine                    # a resume's line, its answer
from ade.usecases import wake                                                # its bound, shortened for `STAYS`
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list
from tests.fakes.process_end import FakeProcessEnd                           # signals nothing

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/bring"                                                     # every row's folder
T = 1794960000000                                                            # a made-up start, milliseconds


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


HERE_SID, STAYS_SID, REFUSES_SID, NO_RESUME_SID, COPIES_SID, MOVES_SID = (sid(n) for n in (0xE1, 0xE3, 0xE4, 0xE5,
                                                                                            0xE6, 0xE7))
HERE, STAYS, REFUSES, NO_RESUME, COPIES, MOVES = (f"sid:{s}" for s in (HERE_SID, STAYS_SID, REFUSES_SID, NO_RESUME_SID,
                                                                         COPIES_SID, MOVES_SID))  # their keys
PID_ONLY = "pid:7202"                                                        # the row with no sessionId
BUSY, GO, SLASH_BG = "000000e8", "000000e9", "000000ea"                      # the background rows
HERE_BG, NO_RESUME_BG, COPY, MOVES_BG = "000000f1", "000000f5", "000000f6", "000000f7"  # what a resume or `/bg` lists
COPY_SID = sid(0xF6)                                                         # the copy's own conversation
PIDS = {HERE: 7201, PID_ONLY: 7202, STAYS: 7203, REFUSES: 7204, NO_RESUME: 7205, COPIES: 7206, MOVES: 7207}
INTERACTIVE = {HERE: (HERE_SID, 700), PID_ONLY: (None, 600), STAYS: (STAYS_SID, 500), REFUSES: (REFUSES_SID, 400),
               NO_RESUME: (NO_RESUME_SID, 300), COPIES: (COPIES_SID, 200), MOVES: (MOVES_SID, 650)}  # sid, start
NAMES = {HERE: "brought here", PID_ONLY: "no session id", STAYS: "does not end", REFUSES: "refused by the system",
         NO_RESUME: "resumed the second time", COPIES: "resumed as a copy", MOVES: "moved by /bg"}
NOT_CONTINUED = "made-up: the conversation could not be continued\n"         # Claude Code's words, made up


def interactive(key: str) -> dict:
    """An interactive entry in the recorded shape; a row with no sessionId leaves the field out."""
    session, start = INTERACTIVE[key]                                        # its conversation and start
    entry = {"cwd": FOLDER, "kind": "interactive", "name": f"made-up {NAMES[key]}", "pid": PIDS[key],
             "sessionId": session, "startedAt": T + 1000 * start, "status": "idle"}  # as listed
    return {k: v for k, v in entry.items() if v is not None}                 # the left-out field absent


def background(key: str, session: str, start: int, pid: int, state: str = "done", status: str = "idle") -> dict:
    """A background entry in the recorded shape."""
    return {"pid": pid, "id": key, "cwd": FOLDER, "kind": "background", "startedAt": T + 1000 * start,
            "sessionId": session, "name": f"made-up {key}", "status": status, "state": state}


class Gate:
    """The steps a check lets go: a `restart` of `GO` frees one; a held step takes one, waiting until there is one."""

    def __init__(self):
        """Nothing freed."""
        self.free = 0                                                        # steps the check let go, not taken yet

    async def wait(self) -> None:
        """Wait until a step is free, and take it."""
        while self.free == 0:                                                # held
            await asyncio.sleep(0.05)                                        # the loop runs on meanwhile
        self.free -= 1                                                       # taken


class BringCli(FakeClaudeCli):
    """The scene's `claude`: the rows above as they stand; `respawn` of `GO` frees a step, of `SLASH_BG` moves
    `MOVES`; a resume, once let go, lists the background row its session gives."""

    def __init__(self, gate: Gate):
        """Every interactive row runs; nothing resumed, nothing moved."""
        super().__init__(entries=[])                                         # replaced at every read
        self.gate, self.ended, self.brought, self.moved = gate, set(), [], False  # the state of the scene
        self.resumes: dict[str, int] = {}                                    # resumes asked, by conversation

    def listing(self) -> list[dict]:
        """The rows as `claude agents --json --all` lists them now."""
        rows = [background(GO, sid(0xE9), 900, 7209), background(SLASH_BG, sid(0xEA), 850, 7210),
                background(BUSY, sid(0xE8), 800, 7208, "working", "busy")]   # the three background rows
        for key in INTERACTIVE:                                              # each interactive row
            if PIDS[key] in self.ended or (key == MOVES and self.moved):     # ended there, or moved by `/bg`
                continue                                                     # no longer listed
            rows.append(interactive(key))                                    # as listed
        if self.moved:                                                       # `/bg` typed in the other terminal
            rows.append(background(MOVES_BG, MOVES_SID, 950, 7307, "blocked"))  # the same conversation, here
        return rows + self.brought                                           # and what the resumes listed

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`GO` frees a held step; `SLASH_BG` moves `MOVES`; recorded either way."""
        if session == GO:                                                    # the check lets a step go
            self.gate.free += 1                                              # one more
        if session == SLASH_BG:                                              # `/bg` typed there
            self.moved = True                                                # listed as a background row from now on
        return await super().respawn(session, cwd)                           # recorded with its line

    async def run_resume(self, line: CommandLine) -> CliResult:
        """Held until let go; then as the row's case says, the entry listed from the next read on."""
        await self.gate.wait()                                               # the check lets it go
        session_id = line.argv[line.argv.index("--resume") + 1]              # the conversation it continues
        n = self.resumes[session_id] = self.resumes.get(session_id, 0) + 1   # the how-manieth
        if session_id == NO_RESUME_SID and n == 1:                           # the first one fails, with words
            self.outcomes["resume"] = (1, "", NOT_CONTINUED)                 # nothing listed
        elif session_id == COPIES_SID:                                       # a copy: another conversation
            self.outcomes["resume"] = (0, f"backgrounded · {COPY} (a copy)\n", "")
            self.brought.append(background(COPY, COPY_SID, 960, 7306, "blocked"))
        else:                                                                # the same conversation, here
            key = {HERE_SID: HERE_BG, NO_RESUME_SID: NO_RESUME_BG}.get(session_id, "000000ff")  # its short id
            self.outcomes["resume"] = (0, f"backgrounded · {key} (idle — send a prompt to start)\n", "")
            self.brought.append(background(key, session_id, 970, 7300 + int(key, 16) % 256, "blocked"))
        return await super().run_resume(line)                                # recorded


class BringEnd(FakeProcessEnd):
    """The scene's hang-up: held until let go; `STAYS` stays listed, `REFUSES` is refused, the others end."""

    def __init__(self, cli: BringCli):
        """The scene's list and its gate."""
        super().__init__(cli)                                                # recorded by the fake
        self.cli = cli                                                       # what a hang-up ends an entry of

    async def hang_up(self, pid: int, key: str) -> bool:
        """Recorded, held, then as the row's case says."""
        self.asked.append((pid, key))                                        # recorded first
        await self.cli.gate.wait()                                           # the check lets it go
        if pid == PIDS[REFUSES]:                                             # another user's process, say
            raise PermissionError(1, "Operation not permitted")              # the system's words
        if pid != PIDS[STAYS]:                                               # it ends
            self.cli.ended.add(pid)                                          # no longer listed
        return True                                                          # sent


def prepare(adapters, root: Path) -> None:
    """The scene's `claude` and hang-up, its folder with one file, and a read of the list every second."""
    cli = BringCli(Gate())                                                   # the rows and the gate
    adapters.cli, adapters.process_end = cli, BringEnd(cli)                  # both fakes share them
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.fs.add_file(f"{FOLDER}/notes.txt", "made-up notes of the brought session\n")  # a file to open
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
    wake.END_WAIT_S = 2.0                                                    # «It did not end there.» after 2 s, not 10
