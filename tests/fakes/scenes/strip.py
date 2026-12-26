"""The scene `strip` (`--scene strip`): rows whose subagents end without the flag and a question the person
has seen, made up.

- Three background rows with a process (so that a selection shows a terminal, not a card: the rows of `crowd` that
  have subagents are interactive), all in one folder:
  - `ONE` has one subagent, its file written now;
  - `MANY` has 207 subagents: three still written (no `finished` flag, their files written now) and 204 with no flag
    whose files were last written hours ago (they ended without the flag: never read «running»);
  - `ASKS` ended its turn with a question: blocked, idle, no `waitingFor`, a prompt and an answer in its conversation.
- The list is read every second.

Every name, path and line is made up; the line shapes are those recorded in `tests/fixtures/transcript-tools.json`.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from tests.usecases.changes_rig import TOOLS, answered, edit                 # recorded line shapes, re-aimed

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/strip"                                                     # the three rows' folder
ONE, MANY, ASKS = "00000021", "00000022", "00000023"                         # the rows' keys
SUBAGENTS = 207                                                              # `MANY`'s, the real list's number
STILL_WRITTEN = (50, 120, 200)                                               # `MANY`'s subagents written now
ENDED_AGO_S = 3 * 3600                                                       # the others: last written three hours ago


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # unique per row


def agent(n: int) -> str:
    """`MANY`'s subagent number `n`, as its file names it."""
    return f"a{n:016x}"                                                      # sorted by number


def entries() -> list[dict]:
    """The three rows as `claude agents --json --all` lists them, each with a process."""
    def row(key: str, name: str, state: str, status: str) -> dict:           # one background entry
        return {"pid": 6000 + int(key, 16), "id": key, "cwd": FOLDER, "kind": "background",
                "startedAt": 1794700000000 + int(key, 16), "sessionId": sid(key), "name": name, "status": status,
                "state": state}                                              # the fixture's field order
    return [row(ONE, "made-up one subagent", "done", "idle"),               # your turn
            row(MANY, "made-up many subagents", "working", "busy"),          # working
            row(ASKS, "made-up asks a question", "blocked", "idle")]         # a question at the end of its turn


def _line(line: dict) -> bytes:
    """One transcript line, ended."""
    return json.dumps(line).encode() + b"\n"                                 # JSON lines


def _prompt(text: str) -> dict:
    """The recorded prompt line, saying `text`, run in the folder."""
    line = json.loads(json.dumps(TOOLS[0]))                                  # a deep copy of the recorded shape
    line["message"]["content"], line["cwd"] = text, FOLDER                   # re-aimed
    return line                                                              # one line


def _answer(text: str) -> dict:
    """A recorded assistant line whose content is one text block saying `text`."""
    line = edit(f"{FOLDER}/made_up.py", FOLDER)                              # the recorded assistant shape
    line["message"]["content"] = [{"type": "text", "text": text}]            # words, no tool call
    return line                                                              # one line


def _talk(n: int) -> bytes:
    """A subagent's transcript: a prompt, an edit in the folder and its answer."""
    lines = _prompt(f"made-up subtask {n}"), *answered(edit(f"{FOLDER}/sub/made_up_{n}.py", FOLDER))  # as written
    return b"".join(map(_line, lines))                                       # three lines


def _conversations(reader, now: float) -> None:
    """Each row's conversation; `ONE`'s subagent and `MANY`'s 207, with their files' times (`now` on the app's clock)."""
    one = reader.write(sid(ONE), _line(_prompt("made-up prompt of one")), "-home-user-strip")  # a prompt
    reader.add_subagent(one, "a0000000000000001", _talk(1),
                        {"agentType": "Explore", "description": "made-up lone subtask"})  # written now
    many = reader.write(sid(MANY), _line(_prompt("made-up prompt of many")), "-home-user-strip")  # a prompt
    for n in range(SUBAGENTS):                                               # in order
        meta = {"agentType": "Explore" if n % 2 else "general-purpose", "description": f"made-up subtask {n}"}
        when = None if n in STILL_WRITTEN else now - ENDED_AGO_S - n         # written now; or hours ago, older by n
        reader.add_subagent(many, agent(n), _talk(n), meta, when)            # no flag on any of them
    reader.write(sid(ASKS), _line(_prompt("made-up prompt that gets a question back"))
                 + _line(_answer("made-up question: which of the two files should I keep?")), "-home-user-strip")


def prepare(adapters, root: Path) -> None:
    """The three rows, their folder on the fake disk, their conversations, and a read of the list every second."""
    adapters.cli.entries = entries()                                         # what every read of the list says
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    _conversations(adapters.transcripts, adapters.clock.now())               # times on the app's own clock
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
