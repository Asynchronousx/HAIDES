"""The scene `resume` (`--scene resume`): the new-session panel's past conversations. Every name, id, line and folder is
made up. The home `/home/user` is a link to `/var/home/user` on the fake disk, as `/home` is on this machine; the list
writes the resolved spelling.

- `GARDEN` holds two listed rows (`WORKS` running, `DONE` not), so the panel chooses it first; `BOOKS` one (`LEDGER`).
- `GARDEN`'s transcripts, oldest first: `OLD`, `KEPT` (the app hides it: the history holds it), `WORKS`'s own (a row
  holds it: never offered), an old-layout subagent's file, `SHUT` (refused by the system), `TWICE` (in two project
  folders), `LINKED` (started in `/home/user/garden`, the link's spelling), `SILENT` (no prompt), `NEW` (the newest).
  The panel lists `NEW`, `LINKED`, `TWICE`, `KEPT` (`hidden`), `OLD`, and says «1 could not be read».
- `BOOKS` has one past conversation, `PAST`.
- A resume lists the conversation it continues, under a short id of its own, blocked and idle with a process.

The record is what the last run wrote: `KEPT` hidden three hours ago, labelled. The list is read every second.
"""
from __future__ import annotations

import json                                                                  # transcript lines
import time                                                                  # the record's and the files' instants
from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult, CommandLine                    # a resume's line, its answer
from ade.model.record import HIDDEN, Entry, Record                           # what the last run wrote
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME, REAL = "/home/user", "/var/home/user"                                  # the home as given, and resolved
GARDEN, BOOKS = f"{REAL}/garden", f"{REAL}/books"                            # the two folders, as the list writes them
T = 1794990000000                                                            # a made-up start, milliseconds
WORKS, DONE, LEDGER = "0000c0d1", "0000c0d2", "0000c0d3"                     # the listed rows' short ids
OLD, KEPT, SHUT, TWICE, LINKED, SILENT, NEW, PAST = (
    "5e0b7d21-1b6f-4c52-9a0e-5d3f8a1b2c01", "7c1e22a0-1b6f-4c52-9a0e-5d3f8a1b2c02",
    "b81f0c3a-1b6f-4c52-9a0e-5d3f8a1b2c04", "9d4f6a13-1b6f-4c52-9a0e-5d3f8a1b2c05",
    "c2a85e70-1b6f-4c52-9a0e-5d3f8a1b2c06", "e6d1b94c-1b6f-4c52-9a0e-5d3f8a1b2c07",
    "4a90d3e7-0c2b-4f1a-8e6d-2b7c9f0a1d08", "3b7e5f92-1b6f-4c52-9a0e-5d3f8a1b2c09")  # made-up conversations
WORKS_SID = "7c1e22a0-1b6f-4c52-9a0e-5d3f8a1b2c03"                           # the running row's conversation
SUBAGENT = "agent-a7c1e22a01b6f4c52"                                         # an old-layout subagent's file


def background(key: str, session: str, cwd: str, start: int, pid: "int | None", state: str = "done",
               status: str = "idle") -> dict:
    """A background entry in the recorded shape; `pid` None leaves the process out."""
    entry = {"pid": pid, "id": key, "cwd": cwd, "kind": "background", "startedAt": T + 1000 * start,  # as listed
             "sessionId": session, "name": f"made-up {key}", "status": status, "state": state}
    return {k: v for k, v in entry.items() if v is not None}                 # the left-out field absent


class Unreadable:
    """A transcript the system refuses to read: the fake reader's `read_start` raises as `open` would."""

    def __len__(self) -> int:
        """Its size, as `stat` would say."""
        return 1                                                             # never given

    def __getitem__(self, cut: slice) -> bytes:
        """Any read is refused."""
        raise PermissionError(13, "Permission denied")                       # as the real `open` raises it


class ResumeCli(FakeClaudeCli):
    """The scene's `claude`: the listed rows; a resume lists the conversation it continues."""

    def __init__(self):
        """Three rows; nothing resumed."""
        super().__init__(entries=[background(WORKS, WORKS_SID, GARDEN, 900, 7401, "working", "busy"),
                                  background(DONE, "7c1e22a0-1b6f-4c52-9a0e-5d3f8a1b2c0a", GARDEN, 800, None),
                                  background(LEDGER, "7c1e22a0-1b6f-4c52-9a0e-5d3f8a1b2c0b", BOOKS, 700, 7403)])
        self.count = 0                                                       # resumes so far

    async def run_resume(self, line: CommandLine) -> CliResult:
        """Recorded as the fake records it; the conversation listed from the next read on, in the line's folder."""
        session_id, cwd = line.argv[line.argv.index("--resume") + 1], line.cwd  # which one, and where
        self.count += 1                                                      # one more
        key = f"0000e0{self.count:02x}"                                      # its own short id
        self.outcomes["resume"] = (0, f"backgrounded · {key}\n", "",         # its words
                                   background(key, session_id, cwd, 950 + self.count, 7500 + self.count, "blocked"))
        return await super().run_resume(line)                                # recorded


def line(cwd: str, text: "str | None") -> bytes:
    """One transcript line: a person's prompt run in `cwd`, or (None) an assistant line with no text."""
    data = ({"type": "user", "cwd": cwd, "message": {"role": "user", "content": text}} if text is not None else
            {"type": "assistant", "cwd": cwd, "message": {"role": "assistant", "content": []}})
    return json.dumps(data).encode() + b"\n"                                 # ended


TRANSCRIPTS = [                                                              # (conversation, cwd, prompt, project), oldest first
    (OLD, GARDEN, "made-up question about the watering schedule of the beds", "-var-home-user-garden"),
    (KEPT, GARDEN, "made-up question about the compost, hidden later", "-var-home-user-garden"),
    (WORKS_SID, GARDEN, "made-up question the running row is answering", "-var-home-user-garden"),
    (SUBAGENT, GARDEN, "made-up subagent task", "-var-home-user-garden"),
    (SHUT, GARDEN, "never read", "-var-home-user-garden"),
    (TWICE, GARDEN, "made-up question about the greenhouse, moved once", "-var-home-user-garden"),
    (TWICE, GARDEN, "made-up question about the greenhouse, moved once", "-var-home-user-garden-shed"),
    (LINKED, f"{HOME}/garden", "made-up question asked through the home's link", "-home-user-garden"),
    (SILENT, GARDEN, None, "-var-home-user-garden"),
    (NEW, GARDEN, "made-up newest question about pruning the apple trees before the frost", "-var-home-user-garden"),
    (PAST, BOOKS, "made-up question about the ledger's March totals", "-var-home-user-books"),
]


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, the home's link, the folders, the transcripts with their times, the record, a read every
    second."""
    now = time.time()                                                        # the fake app runs on the real clock
    adapters.cli = ResumeCli()                                               # the rows; a resume lists its conversation
    adapters.fs.add_link("/home", "/var/home")                               # `/home` is a link, as on this machine
    for folder in (GARDEN, BOOKS):                                           # both exist, resolved
        adapters.fs.add_dir(folder)
    reader = adapters.transcripts                                            # the fake transcripts
    for n, (session, cwd, text, project) in enumerate(TRANSCRIPTS):          # oldest first
        path = reader.write(session, line(cwd, text), project=project)       # written in this order
        reader.written_at[path] = now - 3600 * (len(TRANSCRIPTS) - n)        # an hour apart, the newest an hour ago
    shut = next(p for p in reader.files if p.name == f"{SHUT}.jsonl")        # the refused one
    reader.files[shut] = Unreadable()                                        # its read fails
    kept = Entry(session_id=KEPT, id="0000c0d9", pid=None, kind="background", name="made-up compost",
                 label="made-up compost notes", cwd=GARDEN, first_started_at=T, last_listed=now - 10800,
                 state=HIDDEN, hidden_at=now - 10800)                        # hidden three hours ago
    adapters.record.record = Record(None, {KEPT: kept})                      # as the last run wrote it
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
