"""The scene `recorded` (`--scene recorded`): sessions that were open when the app stopped come back in the
list, asleep, at their place, and a click wakes them by their conversation's id. Every row is in `FOLDER`, every
name, id and line made up.

- `WORKS` and `DONE`: listed background rows (the first running, the second not).
- `LOST_BG`: a background session the last run recorded open, no longer listed: drawn asleep under its short id; its
  wake (`claude --resume <id> --bg`) lists it again under the same short id.
- `LOST_I`: a session of a plain terminal the last run recorded open, no longer listed: drawn asleep under
  `sid:<sessionId>`; its wake lists a new background row of its conversation, `WOKEN_I`.
- `GO`: the trigger that lets a held resume go: every resume waits until a `restart` of `GO` frees one (the fakes
  resume at once otherwise, and «Waking it…» would last a few milliseconds).
- The two lost conversations and `DONE`'s have transcripts (a prompt, an answer with a tool call, a thinking block
  and text, a result, a system line): what the cover of a row with no process shows.

The record is what the last run wrote (both lost entries open, under no folder), as `record.json` would hold it. The
list is read every second.
"""
from __future__ import annotations

import asyncio                                                               # a held resume waits
import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult, CommandLine                    # a resume's line, its answer
from ade.model.record import OPEN, Entry, Record                             # what the last run wrote
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/garden"                                                    # every row's folder
T = 1794970000000                                                            # a made-up start, milliseconds
WORKS, DONE, LOST_BG, GO, WOKEN_I = "000000d1", "000000d2", "000000d3", "000000d9", "000000d5"  # short ids


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


LOST_BG_SID, LOST_I_SID = sid(0xD3), sid(0xD4)                               # the two lost conversations
LOST_I = f"sid:{LOST_I_SID}"                                                 # the interactive one's key
STARTS = {WORKS: 900, LOST_BG: 800, LOST_I: 700, DONE: 600, GO: 500}         # their first starts: the list's order


def background(key: str, session: str, start: int, pid: "int | None", state: str = "done",
               status: str = "idle") -> dict:
    """A background entry in the recorded shape; `pid` None leaves the process out."""
    entry = {"pid": pid, "id": key, "cwd": FOLDER, "kind": "background", "startedAt": T + 1000 * start,  # as
             "sessionId": session, "name": f"made-up {key}", "status": status, "state": state}  # listed
    return {k: v for k, v in entry.items() if v is not None}                 # the left-out field absent


def lost(session: str, key: "str | None", kind: str) -> Entry:
    """A lost session as the last run recorded it: open, its last listed values."""
    start = STARTS[key if kind == "background" else f"sid:{session}"]        # its place
    return Entry(session_id=session, id=key, pid=None, kind=kind, name=f"made-up {kind} {session[-2:]}",  # who
                 label=None, cwd=FOLDER, first_started_at=T + 1000 * start, last_listed=1_800_000_000.0,  # where
                 state=OPEN)                                                 # open then


LINES = [                                                                    # a conversation, as a transcript holds it
    {"type": "user", "message": {"role": "user", "content": "made-up question about the parser"}},
    {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "thinking", "thinking": "made-up thinking that is never shown"},
        {"type": "text", "text": "made-up answer, first line\nmade-up answer, second line"},
        {"type": "tool_use", "id": "toolu_made_up", "name": "Read", "input": {"file_path": "/home/user/x"}}]}},
    {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_made_up", "content": "made-up result never shown"}]}},
    {"type": "system", "subtype": "away_summary", "content": "made-up summary never shown"},
    {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "text", "text": "made-up last words of the session"}]}},
]


class Gate:
    """The resumes a check lets go: a `restart` of `GO` frees one; a held resume takes one, waiting until there is one."""

    def __init__(self):
        """Nothing freed."""
        self.free = 0                                                        # resumes let go, not taken yet

    async def wait(self) -> None:
        """Wait until a resume is free, and take it."""
        while self.free == 0:                                                # held
            await asyncio.sleep(0.05)                                        # the loop runs on meanwhile
        self.free -= 1                                                       # taken


class RecordedCli(FakeClaudeCli):
    """The scene's `claude`: the listed rows; a resume, once let go, lists the row its conversation gives."""

    def __init__(self, gate: Gate):
        """Nothing woken."""
        super().__init__(entries=[])                                         # replaced at every read
        self.gate, self.woken = gate, []                                     # the gate; what the resumes listed

    def listing(self) -> list[dict]:
        """The rows as `claude agents --json --all` lists them now."""
        return [background(WORKS, sid(0xD1), STARTS[WORKS], 7401, "working", "busy"),
                background(DONE, sid(0xD2), STARTS[DONE], None),
                background(GO, sid(0xD9), STARTS[GO], 7409)] + self.woken   # and what the resumes listed

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`GO` frees a held resume; recorded either way."""
        if session == GO:                                                    # the check lets one go
            self.gate.free += 1                                              # one more
        return await super().respawn(session, cwd)                           # recorded with its line

    async def run_resume(self, line: CommandLine) -> CliResult:
        """Held until let go; then the conversation listed again: `LOST_BG` under its own short id, `LOST_I` as
        `WOKEN_I`; blocked and idle with a process, as measured."""
        await self.gate.wait()                                               # the check lets it go
        session_id = line.argv[line.argv.index("--resume") + 1]              # the conversation it continues
        key = {LOST_BG_SID: LOST_BG, LOST_I_SID: WOKEN_I}.get(session_id, "000000ff")  # its short id
        self.outcomes["resume"] = (0, f"backgrounded · {key} (idle — send a prompt to start)\n", "")  # its words
        self.woken.append(background(key, session_id, 950, 7500 + int(key, 16) % 256, "blocked", "idle"))
        return await super().run_resume(line)                                # recorded


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, the record the last run wrote, the two conversations, the folder, a read every second."""
    adapters.cli = RecordedCli(Gate())                                       # the rows and the gate
    adapters.record.record = Record(None, {LOST_BG_SID: lost(LOST_BG_SID, LOST_BG, "background"),
                                           LOST_I_SID: lost(LOST_I_SID, None, "interactive")})  # both open then
    text = b"".join(json.dumps(line).encode() + b"\n" for line in LINES)     # the conversation's lines
    for session in (LOST_BG_SID, LOST_I_SID, sid(0xD2)):                     # each lost conversation, and DONE's
        adapters.transcripts.write(session, text, project="-home-user-garden")  # as Claude Code wrote it
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
