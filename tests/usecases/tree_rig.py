"""The rig of the tree's and the links' tests: a `Tree` over an in-memory checkout and the real `Changes`, whose git
answers what `Changes` asks (`rev-parse`, `status`, `--numstat`) from the files a test says changed; a real `ViewHub` that
keeps every push, and rows in the recorded shape. Nothing here runs a process or touches the disk.
"""
from __future__ import annotations

import asyncio                                                               # the use case is async
import errno                                                                 # a read the system refuses

from ade.adapters.git_reader import GitResult, _argv                         # a git answer; the real refusal
from ade.model.changes import FileEntry, Status                              # what a test says has changed
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.model.paths import relative_to_root                                 # a folder's place under its checkout
from ade.model.session import Row                                            # a session
from ade.model.view import select                                            # the shared selection
from ade.usecases.changes import Changes                                     # the real one
from ade.usecases.transcripts import Transcripts                             # the touched paths C's code reads
from ade.usecases.tree import Tree                                           # under test
from ade.usecases.view import ViewHub                                        # where the panel is pushed
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.fs_reader import FakeFsReader                               # a checkout in memory
from tests.fakes.fs_watch import FakeFsWatch                                 # a watcher nobody starts here
from tests.fakes.git_reader import FakeGitReader                             # the git fake this one extends
from tests.fakes.highlighter import FakeHighlighter                          # plain lines
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # no transcript: nothing touched
from tests.usecases.changes_rig import (NUMSTAT, REV_PARSE, STATUS, located, ordinary, status,  # git's lines
                                        untracked)                           # and its records, as C's code reads them
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # made-up entries

ROOT = "/home/user/project-1"                                                # the made-up checkout of the rows
_RECORDS = {Status.MODIFIED: lambda p: ordinary(p), Status.DELETED: lambda p: ordinary(p, b".D"),  # status → record
            Status.ADDED: lambda p: ordinary(p, b"A."), Status.UNTRACKED: untracked}


class CheckoutGit(FakeGitReader):
    """Git as C's `Changes` asks it, answered from what a test sets: `roots` (a folder → the checkout it lies in;
    a folder not listed is the top of a checkout of its own), `entries` (what `git status` reports, as the model's
    records), `ahead` (commits ahead of an upstream; None: no upstream) and `records` (raw records added after them:
    one git never prints makes the status fail). The branch is `main`."""

    def __init__(self):
        """Every folder the top of a clean checkout on `main`."""
        super().__init__()                                                   # the record of calls; the default
        self.roots: dict[str, str] = {}                                      # cwd → its checkout
        self.entries: list[FileEntry] = []                                   # the changed files, in git's order
        self.records: list[bytes] = []                                       # raw records after them
        self.ahead: int | None = None                                        # no upstream
        self.head = b"main"                                                  # the branch, or `(detached)`

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """`rev-parse`, `status` and `--numstat` as C's code runs them; anything else as the fake answers it."""
        _argv(subcommand, args)                                              # refused as the real one refuses
        self.calls.append((cwd, subcommand, tuple(args)))                    # recorded with its folder
        line, root = (subcommand, *args), self.roots.get(cwd, cwd)           # what was asked; where the checkout is
        if line == REV_PARSE:                                                # the top, the git dir, the folder's place
            place = relative_to_root(root, cwd)                              # "" at the top
            return GitResult(0, located(root, f"{place}/" if place else ""), "", False)
        if line == STATUS:                                                   # every change, then the raw records
            changed = [_RECORDS[e.status](e.path.encode()) for e in self.entries]  # porcelain v2
            upstream = [] if self.ahead is None else [b"# branch.upstream origin/main", f"# branch.ab +{self.ahead} -0".encode()]
            return GitResult(0, status(*upstream, *changed, *self.records, branch=self.head), "", False)
        if line == NUMSTAT:                                                  # the tracked files' numbers
            return GitResult(0, b"".join(f"{e.counts.added}\t{e.counts.removed}\t{e.path}\0".encode()
                                         for e in self.entries if e.counts and e.status is not Status.UNTRACKED), "", False)
        return self.default                                                  # «not a git repository»


class CountingFs(FakeFsReader):
    """The in-memory checkout, recording every directory listed (no full re-read), every file read and every look
    one folder down (`folders_holding`); a file in `refused` cannot be read."""

    def __init__(self, root: str):
        """An empty checkout at `root`."""
        super().__init__(root)                                               # the fake disk
        self.listed: list[str] = []                                          # `list_dir` paths, in order
        self.read: list[tuple[str, int]] = []                                # `read_text`, `read_bytes` (path, max_bytes)
        self.looked: list[tuple[str, str]] = []                              # `folders_holding` (folder, path)
        self.refused: set[str] = set()                                       # absolute paths the system will not read

    async def list_dir(self, path: str, root: str):
        """Recorded, then listed by the fake."""
        self.listed.append(path)                                             # which directory
        return await super().list_dir(path, root)                            # the fake's answer

    async def folders_holding(self, folder: str, path: str, most: int):
        """Recorded, then looked by the fake."""
        self.looked.append((folder, path))                                   # which folder, which path
        return await super().folders_holding(folder, path, most)             # the fake's answer

    async def read_text(self, path: str, max_bytes: int):
        """Recorded, then read by the fake."""
        self._asked(path, max_bytes)                                         # which file, with which cap
        return await super().read_text(path, max_bytes)                      # the fake's answer

    async def read_bytes(self, path: str, max_bytes: int):
        """Recorded, then read by the fake."""
        self._asked(path, max_bytes)                                         # which file, with which cap
        return await super().read_bytes(path, max_bytes)                     # the fake's answer

    def _asked(self, path: str, max_bytes: int) -> None:
        """One read recorded, or refused as the system refuses it."""
        self.read.append((path, max_bytes))                                  # in order
        if path in self.refused:                                             # not permitted, as the system says it
            raise PermissionError(errno.EACCES, "Permission denied", path)   # its number, words and absolute path

    def remove(self, path: str) -> None:
        """A file or an empty folder gone from disk (relative to the root, or absolute)."""
        full = self._abs(path)                                               # where it was
        self.files.pop(full, None)                                           # a file
        self.dirs.discard(full)                                              # or a folder
        self.links.pop(full, None)                                           # or a link


class Pushes:
    """Every state pushed by the hub, in order."""

    def __init__(self, hub: ViewHub):
        """Subscribed at once (the first push is the current tree)."""
        self.states: list = []                                               # each pushed tree
        hub.subscribe(self.states.append)                                    # like a page

    def files(self):
        """The last pushed `panels.files`."""
        return self.states[-1]["panels"]["files"]                            # as the page would draw it


class TreeRig:
    """`fs`, `git`, `changes`, `hub`, `log`, `highlighter` and `tree` by name; `pushes` keeps what the hub pushed."""

    def __init__(self, root: str = ROOT, highlighter=None):
        """An empty checkout at `root`; nothing listed yet. `highlighter` replaces the fake (plain lines)."""
        self.fs, self.git = CountingFs(root), CheckoutGit()                  # the disk; git
        self.log, self.highlighter = FakeLog(), highlighter or FakeHighlighter()  # in memory; plain lines
        clock = FakeClock()                                                  # stands still
        self.hub = ViewHub(clock, FakeSettingsStore(), self.log)             # the real hub
        self.pushes = Pushes(self.hub)                                       # what a page would get
        transcripts = Transcripts(over(FakeTranscriptReader()), self.hub, self.log)  # no conversation: nothing touched
        self.changes = Changes(self.git, self.fs, FakeFsWatch(), transcripts, clock, self.hub, self.log)  # C's own
        self.tree = Tree(self.fs, self.highlighter, self.changes, self.hub, self.log)  # under test

    def select(self, row: Row) -> None:
        """The person selects `row` (the shared view)."""
        self.hub.apply(lambda view: select(view, row.key))                   # as `select` does


def make_row(id: str = "0000000a", cwd: str = ROOT, **fields) -> Row:
    """A background row in the recorded shape, in `cwd`."""
    return row_from_entry(entry(id, cwd=cwd, **fields))                      # parsed as a poll would


def names(listing) -> list:
    """`[name, kind, mark]` of each node of a listing (a `ListingState`), in order."""
    return [[n["name"], n["kind"], n["mark"]] for n in listing["nodes"]]     # what the page draws


def run(coro):
    """Run one coroutine to its end."""
    return asyncio.run(coro)                                                 # a fresh loop per test
