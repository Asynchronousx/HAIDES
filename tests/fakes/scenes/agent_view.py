"""The scene `agent_view` (`--scene agent_view`): a
subagent's view that needs scrolling, made up.

- `TALKS`, a background row with a process, has two subagents:
  - `LONG`: a prompt, then an answer of `LONG_LINES` lines (taller than any pane), then a last short answer;
  - `GROWS`: a prompt and `GROWS_FIRST` short answers, one more each time the row `NUDGE` is restarted (the scene's
    `respawn` of `NUDGE` appends it), so that a browser check adds an item while the view is open.
- `NUDGE`, a background row with a process: the trigger, nothing else.

The list is read every second. Every name, path and line is made up; the line shapes are those recorded in
`tests/fixtures/transcript-tools.json`.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult                                 # the restart's answer
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list
from tests.usecases.changes_rig import TOOLS, edit                           # recorded line shapes, re-aimed

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/agents"                                                    # both rows' folder
TALKS, NUDGE = "00000051", "00000052"                                        # the rows' keys
LONG, GROWS = "a0000000000000051", "a0000000000000052"                       # the two subagents' ids
LONG_LINES = 120                                                             # the long answer's lines
GROWS_FIRST = 40                                                             # `GROWS`' answers at the start
PROJECT = "-home-user-agents"                                                # the conversations' folder name


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # unique per row


def entries() -> list[dict]:
    """The two rows as `claude agents --json --all` lists them, each with a process, both «your turn»."""
    def row(key: str, name: str) -> dict:                                    # one background entry
        return {"pid": 6000 + int(key, 16), "id": key, "cwd": FOLDER, "kind": "background",
                "startedAt": 1794800000000 + int(key, 16), "sessionId": sid(key), "name": name, "status": "idle",
                "state": "done"}                                             # the fixture's field order
    return [row(TALKS, "made-up talks with subagents"), row(NUDGE, "made-up nudge")]


def line(data: dict) -> bytes:
    """One transcript line, ended."""
    return json.dumps(data).encode() + b"\n"                                 # JSON lines


def prompt(text: str) -> dict:
    """The recorded prompt line, saying `text`, run in the folder."""
    data = json.loads(json.dumps(TOOLS[0]))                                  # a deep copy of the recorded shape
    data["message"]["content"], data["cwd"] = text, FOLDER                   # re-aimed
    return data                                                              # one line


def answer(text: str) -> dict:
    """A recorded assistant line whose content is one text block saying `text`."""
    data = edit(f"{FOLDER}/made_up.py", FOLDER)                              # the recorded assistant shape
    data["message"]["content"] = [{"type": "text", "text": text}]            # words, no tool call
    return data                                                              # one line


def step(n: int) -> bytes:
    """`GROWS`' answer number `n`, one line."""
    return line(answer(f"made-up step {n} of a subtask that grows"))         # a short item


class AgentCli(FakeClaudeCli):
    """The scene's `claude`: the two rows; a `respawn` of `NUDGE` adds one answer to `GROWS`."""

    def __init__(self, reader, grows: Path):
        """`reader` holds the transcripts; `grows` is `GROWS`' file."""
        super().__init__(entries=entries())                                  # the two rows
        self.reader, self.grows, self.steps = reader, grows, GROWS_FIRST     # where the next answer goes

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`NUDGE` restarted: `GROWS` gains its next answer; recorded either way."""
        if session == NUDGE:                                                 # the trigger
            self.reader.append(self.grows, step(self.steps))                 # one more item
            self.steps += 1                                                  # the next one's number
        return await super().respawn(session, cwd)                           # recorded with its line


def _conversations(reader) -> Path:
    """`TALKS`' conversation and its two subagents; `NUDGE`'s conversation. `GROWS`' file, for the appends."""
    talks = reader.write(sid(TALKS), line(prompt("made-up prompt that starts two subagents")), PROJECT)
    long_answer = "\n".join(f"made-up line {n} of a long answer" for n in range(1, LONG_LINES + 1))  # one item
    reader.add_subagent(talks, LONG, line(prompt("made-up long subtask")) + line(answer(long_answer))
                        + line(answer("made-up last words after the long answer")),
                        {"agentType": "Explore", "description": "made-up long answer"})  # written now
    grows = reader.add_subagent(talks, GROWS, line(prompt("made-up subtask that grows"))
                                + b"".join(step(n) for n in range(GROWS_FIRST)),
                                {"agentType": "general-purpose", "description": "made-up grows"})  # written now
    reader.write(sid(NUDGE), line(prompt("made-up prompt of the nudge")), PROJECT)  # a prompt
    return grows                                                             # appended to by a restart of `NUDGE`


def prepare(adapters, root: Path) -> None:
    """The two rows, their folder on the fake disk, their conversations, and a read of the list every second."""
    grows = _conversations(adapters.transcripts)                             # the transcripts
    adapters.cli = AgentCli(adapters.transcripts, grows)                     # the rows and the trigger
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
