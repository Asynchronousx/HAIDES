"""The scene `alive` (`--scene alive`): sessions at work beside one that needs the person and one whose turn it is, so
that the working marks, their breath and the accent's places can be read on the page, made up.

- `NEEDS` needs approval (blocked, waiting, a permission prompt): orange, «1 needs you».
- `ONE`, `TWO`, `THREE` work (working, busy, a pid); `ONE` has two subagents still written (running, `◐`) and one
  finished (`✓`), each with a prompt, a text and one tool call. A `restart` of one of the three moves it on: working →
  your turn → working …, so that the checks can have none, or all three, at work.
- `TURN` finished its turn (done, idle, a pid): «your turn», dim; its name is longer than the start card's column.
- The layout kept by the last run selected `TURN`: a start on the start screen (the default) selects nothing and
  offers `TURN` to resume.

The list is read every second. Every name, path and line is made up; the entries are in the recorded shape (Claude
Code 2.1.322).
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/alive"                                                     # every row's folder
PROJECT = "-home-user-alive"                                                 # its transcripts' folder
NEEDS, ONE, TWO, THREE, TURN = "00000071", "00000072", "00000073", "00000074", "00000075"  # the rows' keys
WORKING = (ONE, TWO, THREE)                                                  # the rows a restart moves on
LONG = "made-up your turn, a name that runs on past the column"              # longer than 24 characters
NAMES = {NEEDS: "made-up needs you", ONE: "made-up one at work", TWO: "made-up two at work",
         THREE: "made-up three at work", TURN: LONG}                         # each row's made-up name
T = 1794980000000                                                            # a made-up start, milliseconds
STARTED = {NEEDS: 500, ONE: 400, TWO: 300, THREE: 200, TURN: 100}            # seconds after T: newest first
WORKS = {"state": "working", "status": "busy"}                               # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
RUNNING = ("a0000000000000002", "a0000000000000003")                         # `ONE`'s subagents still written


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # unique per row


class AliveCli(FakeClaudeCli):
    """The scene's `claude`: the five rows as they stand; a `respawn` of a working row moves it on."""

    def __init__(self):
        """Every row in its first state: the three at work."""
        super().__init__(entries=[])                                         # replaced at every read
        self.resting: set[str] = set()                                       # the working rows moved to «your turn»

    def listing(self) -> list[dict]:
        """The five rows as `claude agents --json --all` lists them now."""
        rows = []                                                            # in the list's own order
        for n, key in enumerate(NAMES, 1):                                   # each row
            state = APPROVAL if key == NEEDS else YOUR_TURN if key == TURN or key in self.resting else WORKS
            rows.append({"pid": 7070 + n, "id": key, "cwd": FOLDER, "kind": "background",
                         "startedAt": T + 1000 * STARTED[key], "sessionId": sid(key), "name": NAMES[key],
                         **state})                                           # the fixture's field order
        return rows                                                          # as written

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now."""
        self.entries = self.listing()                                        # every read sees the last change
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """A working row moves to its other state; recorded with its line."""
        if session in WORKING:                                               # one of the three
            self.resting ^= {session}                                        # at work, or its turn
        return await super().respawn(session, cwd)                           # recorded with its line


def _line(kind: str, **fields) -> bytes:
    """One transcript line, as Claude Code writes it: JSON, ended."""
    return json.dumps({"type": kind, "cwd": FOLDER, **fields}).encode() + b"\n"


def _talk(n: int) -> bytes:
    """A subagent's transcript: its prompt, its text and one tool call, the call's result."""
    return b"".join([
        _line("user", message={"role": "user", "content": f"made-up question {n}"}),
        _line("assistant", message={"role": "assistant", "content": [
            {"type": "text", "text": f"made-up answer {n}"},
            {"type": "tool_use", "id": f"t{n}", "name": "Grep", "input": {"pattern": f"made-up-{n}"}}]}),
        _line("user", message={"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": f"t{n}", "content": f"made-up result {n}"}]})])


def _conversations(reader) -> None:
    """Each row's conversation (a prompt); `ONE`'s three subagents, two still written and one finished."""
    for key in NAMES:                                                        # every row
        path = reader.write(sid(key), _line("user", message={"role": "user", "content": f"made-up prompt {key}"}),
                            PROJECT)                                         # a prompt
        if key == ONE:                                                       # the row with subagents
            reader.add_subagent(path, "a0000000000000001", _talk(1),
                                {"agentType": "Explore", "description": "made-up finished", "finished": True})
            for n, agent in enumerate(RUNNING, 2):                           # written now: running
                reader.add_subagent(path, agent, _talk(n),
                                    {"agentType": "general-purpose", "description": f"made-up running {n}"})


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its folder, the conversations, the layout that selected `TURN`, and a read of the list
    every second."""
    adapters.cli = AliveCli()                                                # the five rows
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    _conversations(adapters.transcripts)                                     # the strip's subagents
    adapters.store.layout = {"selected": TURN}                               # what the last run left
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
