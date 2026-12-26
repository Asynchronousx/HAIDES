"""The rig of the Diff tab's use-case tests: `usecases.changes.Changes` over the fakes, a checkout in
memory whose git answers are scripted record by record, and transcripts in memory whose edit lines keep the recorded
shape of `tests/fixtures/transcript-tools.json` (Claude Code 2.1.322). Every git line the use case runs is written
out here, so that a test fails when the use case runs another one.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the fixtures

from ade.adapters.git_reader import GitResult                                # an answer of project-2
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.model.session import Row                                            # a session
from ade.model.view import select                                            # the selection
from ade.usecases.changes import Changes                                     # under test
from ade.usecases.transcripts import Transcripts                             # the touched paths
from ade.usecases.view import ViewHub                                        # where the panel goes
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.fs_reader import FakeFsReader                               # a checkout in memory
from tests.fakes.fs_watch import FakeFsWatch                                 # a watcher the test drives
from tests.fakes.git_reader import FakeGitReader                             # git from a table
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # made-up entries

ROOT = "/home/user/project-1"                                                # the made-up checkout (rig.entry's folder)
OTHER = "/home/user/project-2"                                               # another session's checkout
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"                  # recorded, not produced by the code
TOOLS = [d["line"] for d in json.loads((FIXTURES / "transcript-tools.json").read_text(encoding="utf-8"))["data"]]
WRITE = next(line for line in TOOLS if line["type"] == "assistant")          # a recorded Write call
REV_PARSE = ("rev-parse", "--show-toplevel", "--absolute-git-dir", "--show-prefix")  # where the checkout is
STATUS = ("status", "--porcelain=v2", "--branch", "-z", "--untracked-files=all", "--no-renames")  # the status call
NUMSTAT = ("diff", "--numstat", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", "HEAD", "--")  # the counts
DIFF = ("diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "HEAD", "--")  # a file's diff
HASH = b"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"                           # a made-up object name


def located(root: str, prefix: str = "") -> bytes:
    """What `git rev-parse --show-toplevel --absolute-git-dir --show-prefix` prints in a folder at `prefix` under
    `root`: three lines, the last empty at the root itself."""
    return f"{root}\n{root}/.git\n{prefix}\n".encode()                   # as git prints it


def edit(path: str, cwd: str = ROOT) -> dict:
    """A copy of the recorded Write line that names `path` and ran in `cwd`: a call of its own."""
    line = json.loads(json.dumps(WRITE))                                     # a deep copy
    call = next(b for b in line["message"]["content"] if b.get("type") == "tool_use")  # what it calls
    call["id"], call["input"]["file_path"] = f"toolu_{path}", path           # another call, another file
    line["cwd"] = cwd                                                        # where the call ran
    return line                                                              # the same shape


def answered(line: dict) -> "list[dict]":
    """A line as it is; behind one that calls a file tool that writes, the answer Claude Code adds once the file is written."""
    said = (line.get("message") or {}).get("content") if line.get("type") == "assistant" else None  # what the model did
    done = [{"type": "tool_result", "tool_use_id": b["id"], "content": "made-up: written"} for b in said or ()
            if isinstance(b, dict) and b.get("name") in ("Write", "Edit", "NotebookEdit")]  # one for each call
    return [line, {"type": "user", "message": {"role": "user", "content": done}}] if done else [line]  # both, or it alone


def jsonl(*lines) -> bytes:
    """Lines as a transcript holds them, one JSON object per line, each ended; a call that writes has its answer behind it."""
    return b"".join(json.dumps(one).encode() + b"\n" for line in lines for one in answered(line))  # append-only JSON lines


def ordinary(path: bytes, xy: bytes = b".M", sub: bytes = b"N...") -> bytes:
    """One `1` record of `git status --porcelain=v2`: a tracked file changed (`.M`), deleted (`.D`), added (`A.`)."""
    return b"1 " + xy + b" " + sub + b" 100644 100644 100644 " + HASH + b" " + HASH + b" " + path


def untracked(path: bytes) -> bytes:
    """One `?` record: a file git does not track."""
    return b"? " + path                                                      # every line added


def status(*records: bytes, branch: bytes = b"main", oid: bytes = HASH) -> bytes:
    """`git status --porcelain=v2 --branch -z` output: the two branch headers, then the records, each NUL-ended."""
    head = b"# branch.oid " + oid + b"\0# branch.head " + branch + b"\0"     # the commit and the branch
    return head + b"".join(record + b"\0" for record in records)             # NUL-separated


class DiffRig:
    """The use case over the fakes. `pushed` holds every tree the hub pushed to one page."""

    def __init__(self, root: str = ROOT):
        """An empty checkout at `root`; git says «not a git repository» until `repository` scripts it."""
        self.git, self.fs, self.watch = FakeGitReader(), FakeFsReader(root), FakeFsWatch()  # the outside world
        self.clock, self.log, self.reader = FakeClock(), FakeLog(), FakeTranscriptReader()  # time, events, transcripts
        self.hub = ViewHub(self.clock, FakeSettingsStore(), self.log)         # the one view state
        self.pushed: list = []                                               # what a page received
        self.hub.subscribe(self.pushed.append)                               # one page
        self.transcripts = Transcripts(over(self.reader), self.hub, self.log)  # the touched paths
        self.changes = Changes(self.git, self.fs, self.watch, self.transcripts, self.clock, self.hub, self.log)

    def repository(self, *records: bytes, numstat: bytes = b"", root: str = ROOT, branch: bytes = b"main",
                   oid: bytes = HASH, prefix: str = "") -> None:
        """Script git: `root` is a checkout whose status holds `records` and whose numstat is `numstat`; the
        session's folder lies at `prefix` under it."""
        self.git.answer(*REV_PARSE, stdout=located(root, prefix))           # the root, its git directory, the prefix
        self.git.answer(*STATUS, stdout=status(*records, branch=branch, oid=oid))  # every change
        self.git.answer(*NUMSTAT, stdout=numstat)                            # the tracked changes' numbers

    @staticmethod
    def session(id: str = "0000000a", cwd: str = ROOT, **fields) -> Row:
        """A background row in the recorded shape (its `sessionId` from `rig.entry`)."""
        return row_from_entry(entry(id, cwd=cwd, **fields))                  # as a poll builds it

    def wrote(self, row: Row, *paths: str, cwd: str = ROOT) -> Path:
        """The row's transcript: one recorded Write call per path, run in `cwd`. Its made-up path."""
        return self.reader.write(row.session_id, jsonl(*(edit(p, cwd) for p in paths)))  # in the made-up config

    def names_no_file(self) -> None:
        """As with a CLI that does not say which files it touches."""
        self.transcripts.tells_files = lambda row: False                     # `Capabilities.touched` of its source

    def select(self, row: Row | None) -> None:
        """The person selects `row` (or nothing)."""
        self.hub.apply(lambda view: select(view, None if row is None else row.key))  # the shared view

    def diff_panel(self):
        """The Diff tab as last pushed."""
        return self.hub.state()["panels"]["diff"]                            # None when nothing is selected


def file_state(path: str, status: str, added: int | None = None, removed: int = 0, drawable: bool = True) -> dict:
    """One `FileState` as the page receives it, written out; its icon's kind from a table of the endings the tests
    use: `.py` code; `.md`, `.txt` text; `.png` image; `.bin` binary; anything else, a folder included, other. A `.md`
    has two views."""
    counts = None if added is None else {"added": added, "removed": removed}  # None: no numbers
    kind = next((k for end, k in ((".py", "code"), (".md", "text"), (".txt", "text"), (".png", "image"),
                                  (".bin", "binary")) if path.endswith(end)), "other")  # written out, not the rule
    made = {"path": path, "status": status, "counts": counts, "old_path": None, "drawable": drawable, "file_kind": kind}
    return {**made, "two_views": "markdown"} if path.endswith(".md") else made  # for the menu of its head


def other_checkout(rig: DiffRig) -> None:
    """Project-2 on the fake disk, and git answering its own root there; every other answer from the rig's table."""
    rig.fs.add_dir(OTHER)                                                    # it exists
    scripted = rig.git.run                                                   # the table of answers

    async def run(cwd, subcommand, *args):
        """Project-2's root for a read there; the table otherwise."""
        if cwd == OTHER and subcommand == "rev-parse":                       # where project-2 is
            return GitResult(0, located(OTHER), "", False)                   # its root and git directory
        return await scripted(cwd, subcommand, *args)                        # as scripted
    rig.git.run = run                                                        # in place
