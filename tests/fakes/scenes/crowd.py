"""The scene `crowd` (`--scene crowd`): the list at the scale of a person's real use, which the other
scenes do not reach.

- Eleven rows: five interactive (started in a terminal: never attached here) and six background, of which one has a
  process. One background row is rooted on the fake home, one on a folder of 5,000 directories.
- The interactive row `atlas` holds a conversation of 64 MiB (a block of recorded line shapes repeated, never held
  whole: `FakeTranscriptReader.write_repeated`) beside 207 subagents; the row `ledger` 31 subagents. Its folder has
  a file of about 1 MB, which the real highlighter colours.
- The watcher takes 1.5 s to start, 3 s for the home, and refuses the home as over the bound of folders (the real
  helper counts its folders and refuses it); the slow poll then takes over.

Every name, path and line is made up; the line shapes are those recorded in `tests/fixtures/transcript-tools.json`.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from ade.adapters.highlighter import Highlighter                             # the real colours: their cost is the point
from tests.usecases.changes_rig import TOOLS, answered, edit                 # recorded line shapes, re-aimed

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
ATLAS, LEDGER, MANY = f"{HOME}/atlas", f"{HOME}/ledger", f"{HOME}/many"      # the large rows' folders
BIG_FILE = f"{ATLAS}/generated_tables.py"                                    # about 1 MB of Python, to colour
CONVERSATION_BYTES = 64 * 1024 * 1024                                        # the large conversation's size
MANY_DIRS, ATLAS_SUBAGENTS, LEDGER_SUBAGENTS = 5000, 207, 31                 # the real list's orders of size
START_S, HOME_START_S = 1.5, 3.0                                             # the watcher's start, and the home's


def _sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{0xc0000 + n:012x}"                     # unique per row


ATLAS_SID, LEDGER_SID = _sid(1), _sid(2)                                     # the two rows with subagents
INTERACTIVE = ((ATLAS, 1), (LEDGER, 2), (f"{HOME}/notes", 3), (f"{HOME}/kiln", 4), (f"{HOME}/orbit", 5))
BACKGROUND = ((f"{HOME}/relay", 6, True), (HOME, 7, False), (MANY, 8, False), (f"{HOME}/quill", 9, False),
              (f"{HOME}/sprout", 10, False), (f"{HOME}/tundra", 11, False))  # (folder, n, has a process)


def _entries() -> list[dict]:
    """The eleven rows as `claude agents --json --all` lists them: interactive ones with no `id` or `state`,
    background ones with both, a process (`pid`, `status`) for one of them."""
    out = [{"pid": 5100 + n, "cwd": cwd, "kind": "interactive", "startedAt": 1794600000000 + n, "sessionId": _sid(n),
            "status": "idle"} for cwd, n in INTERACTIVE]                     # in their terminals
    for cwd, n, running in BACKGROUND:                                       # in the background
        started = 1794600000000 + (12 if running else n)                     # the running one newest: the
        entry = {"id": f"{0xc0 + n:08x}", "cwd": cwd, "kind": "background", "startedAt": started,  # group order, by start
                 "sessionId": _sid(n), "name": f"made-up crowd task {n}", "state": "working" if running else "done"}
        out.append({"pid": 5200 + n, **entry, "status": "busy"} if running else entry)  # one with a process
    return out                                                               # eleven


def _line(line: dict) -> bytes:
    """One transcript line, ended."""
    return json.dumps(line).encode() + b"\n"                                 # JSON lines


def _result(cwd: str, size: int, call: dict) -> dict:
    """The recorded tool-result line as the answer to `call`, `size` characters of made-up output, run in `cwd`."""
    line = json.loads(json.dumps(TOOLS[2]))                                  # a deep copy of the recorded shape
    body = "".join(f"made-up output line {n}\n" for n in range(size // 24 + 1))[:size]  # long, as real results are
    line["message"]["content"][0]["content"], line["cwd"] = body, cwd        # re-aimed
    line["message"]["content"][0]["tool_use_id"] = call["message"]["content"][0]["id"]  # what it answers
    return line                                                              # one line


def _block(cwd: str) -> bytes:
    """A prompt, an edit of a file of `cwd`, a long tool result: the block the large conversation repeats."""
    prompt = {**json.loads(json.dumps(TOOLS[0])), "cwd": cwd}                # a prompt a person typed
    call = edit(f"{cwd}/src/made_up.py", cwd)                                # the same file each time
    return _line(prompt) + _line(call) + _line(_result(cwd, 4000, call))     # three lines


def _talk(cwd: str, n: int) -> bytes:
    """A subagent's transcript: a prompt, an edit, its result."""
    lines = {**json.loads(json.dumps(TOOLS[0])), "cwd": cwd}, *answered(edit(f"{cwd}/sub/made_up_{n}.py", cwd))
    return b"".join(map(_line, lines))                                       # three lines


def _subagents(reader, path: Path, cwd: str, count: int) -> None:
    """`count` subagents beside the conversation at `path`: most finished, every tenth with no flag."""
    for n in range(count):                                                   # in order
        meta = {"agentType": "Explore" if n % 2 else "general-purpose", "description": f"made-up subtask {n}"}
        reader.add_subagent(path, f"a{n:016x}", _talk(cwd, n), meta if n % 10 == 0 else {**meta, "finished": True})


def _conversations(reader) -> None:
    """Every row's conversation: the large one repeated to 64 MiB, the others a block each; the subagents."""
    for entry in _entries():                                                 # each row
        cwd, sid = entry["cwd"], entry["sessionId"]                          # its folder, its conversation
        project = cwd.replace("/", "-")                                      # the folder Claude Code would name
        if sid == ATLAS_SID:                                                 # the large one
            path = reader.write_repeated(sid, _block(cwd), CONVERSATION_BYTES, project)  # never held whole
        else:                                                                # a small one
            path = reader.write(sid, _block(cwd), project)                   # one block
        if sid in (ATLAS_SID, LEDGER_SID):                                   # the two with subagents
            _subagents(reader, path, cwd, ATLAS_SUBAGENTS if sid == ATLAS_SID else LEDGER_SUBAGENTS)


def big_file_text() -> str:
    """About 1 MB of made-up Python (under the 1 MiB a shown file may have)."""
    shape = 'def table_{n}(row):\n    """Made-up step {n}."""\n    return {{"id": {n}, "name": "made-up"}}\n\n'
    parts, size, n = [], 0, 0                                                # what is built so far
    while size < 1_000_000:                                                  # about one megabyte
        parts.append(shape.format(n=n))                                      # one function
        size, n = size + len(parts[-1]), n + 1                               # counted
    return "".join(parts)                                                    # whole


def prepare(adapters, root: Path) -> None:
    """The eleven rows, their folders on the fake disk, their conversations, the slow watcher, the real colours."""
    adapters.cli.entries = _entries()                                        # what the next read of the list says
    fs = adapters.fs                                                         # the fake disk
    for cwd, _n in INTERACTIVE:                                              # every row's folder exists
        fs.add_file(f"{cwd}/README.md", "made-up\n")                         # with one file
    for cwd, _n, _running in BACKGROUND:
        fs.add_dir(cwd)                                                      # made
    for n in range(MANY_DIRS):                                               # a folder of 5,000 directories
        fs.add_dir(f"{MANY}/d{n:04d}")
    fs.add_file(BIG_FILE, big_file_text())                                     # the file to colour
    _conversations(adapters.transcripts)                                     # 64 MiB, 207 and 31 subagents
    watch = adapters.watch                                                   # the fake watcher
    watch.start_s, watch.start_s_for, watch.over_bound = START_S, {HOME: HOME_START_S}, {HOME}  # slow; the home refused
    adapters.highlighter = Highlighter()                                     # the real colours
