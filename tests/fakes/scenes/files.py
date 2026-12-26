"""The scene `files` (`--scene files`): what the Files tree, the session's pages, the subagent strip and the
links draw, for the default fixture's three rows (all in `/home/user/project-1`).

- The checkout `/home/user/project-1` in memory: three folders, files, a hidden `.git` and `node_modules`, a link
  that leads out of it. Changed files: two modified and one untracked in `billing/config`, one deleted from disk
  there, two more under `docs` and `tests`.
- Its git answers the lines the real `Changes` runs (`tests/usecases/changes_rig.py` writes them out): `rev-parse`
  with the checkout, `status` with those changes (porcelain v2, NUL-separated) on a branch two commits ahead of its
  upstream, `--numstat` with their counts, and each file's own `status` and `diff`.
- Row `00000002`'s transcript: a prompt, seven published pages, and two subagents: one finished (`✓`), one whose
  meta has no `finished` flag while the row's process lives (`◐`), each with a prompt, text, a tool call and its
  result.
- The real `Changes` reads that git. Every value here is made up.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from ade.adapters.git_reader import GitResult                                # a git answer
from ade.model.changes import Counts, FileEntry, Status                      # the changed files
from tests.fakes.fs_reader import FakeFsReader                               # a checkout in memory
from tests.fakes.git_reader import FakeGitReader                             # a git that answers from a table
from tests.usecases.changes_rig import DIFF, NUMSTAT, REV_PARSE, STATUS, located  # C's lines, as it runs them

CHECKOUT = "/home/user/project-1"                                            # every row of the default fixture
SESSION = "00000000-0000-4000-8000-000000000002"                             # row 00000002's conversation
FILES = ("billing/config/__init__.py", "billing/config/loader.py", "billing/config/parser.py",
         "billing/config/schema.py", "billing/invoices/totals.py", "docs/config.md", "tests/config/test_loader.py",
         "tests/config/test_parser.py", "Makefile", "README.md", "pyproject.toml", ".git/HEAD", "node_modules/x.js")
FIRST = (FileEntry("billing/config/__init__.py", Status.MODIFIED, Counts(1, 1)),  # the changes and their numbers
         FileEntry("billing/config/legacy.py", Status.DELETED, Counts(0, 41)),
         FileEntry("billing/config/loader.py", Status.MODIFIED, Counts(2, 3)),
         FileEntry("billing/config/parser.py", Status.UNTRACKED))
SECOND = (FileEntry("docs/config.md", Status.MODIFIED, Counts(6, 1)),        # (no transcript edits any: one group)
          FileEntry("tests/config/test_parser.py", Status.UNTRACKED))
H = "0" * 40                                                                 # a made-up object name
HEADERS = [f"# branch.oid {H}", "# branch.head refactor/made-up", "# branch.upstream origin/refactor/made-up",
           "# branch.ab +2 -0"]                                              # two commits ahead of its upstream
RECORDS = {"billing/config/__init__.py": f"1 .M N... 100644 100644 100644 {H} {H} billing/config/__init__.py",
           "billing/config/legacy.py": f"1 .D N... 100644 100644 000000 {H} {H} billing/config/legacy.py",
           "billing/config/loader.py": f"1 .M N... 100644 100644 100644 {H} {H} billing/config/loader.py",
           "billing/config/parser.py": "? billing/config/parser.py",
           "docs/config.md": f"1 .M N... 100644 100644 100644 {H} {H} docs/config.md",
           "tests/config/test_parser.py": "? tests/config/test_parser.py"}  # git's records, in its order
STATUS_OUT = "\0".join([*HEADERS, *RECORDS.values()]) + "\0"                # `git status` of the checkout
PAGES = 7                                                                    # published pages


def _hunk(path: str, counts: Counts) -> bytes:
    """`git diff HEAD` of one tracked file: its header and one hunk of made-up lines, as many as its counts."""
    old, new = counts.removed, counts.added                                  # the two sides' lengths
    head = f"diff --git a/{path} b/{path}\n@@ -{1 if old else 0},{old} +{1 if new else 0},{new} @@\n"
    out = [f"-made-up old line {n} of {path}\n" for n in range(1, old + 1)]  # what went
    return (head + "".join(out + [f"+made-up line {n} of {path}\n" for n in range(1, new + 1)])).encode()


def _answers() -> dict[tuple[str, ...], GitResult]:
    """Every line C's `Changes` runs in the checkout, with what git would print."""
    ok = lambda out: GitResult(0, out, "", False)                            # a clean answer
    tracked = [e for e in (*FIRST, *SECOND) if e.counts is not None]         # the files with numbers
    numbers = "".join(f"{e.counts.added}\t{e.counts.removed}\t{e.path}\0" for e in tracked).encode()
    out = {REV_PARSE: ok(located(CHECKOUT)), STATUS: ok(STATUS_OUT.encode()), NUMSTAT: ok(numbers)}
    for path, record in RECORDS.items():                                     # each changed file, by itself
        out[(*STATUS, "--", f":(literal){path}")] = ok(("\0".join([*HEADERS, record]) + "\0").encode())
    for entry in tracked:                                                    # its lines
        out[(*DIFF, f":(literal){entry.path}")] = ok(_hunk(entry.path, entry.counts))
    return out                                                               # the table


class SceneGit(FakeGitReader):
    """The scene's git: the table above, by the exact line; anything else is the fake's «not a git repository»."""

    def __init__(self):
        """The fake, with the scene's table."""
        super().__init__()                                                   # the record of calls; the default
        self.answers.update(_answers())                                      # every line C's code runs here


def _line(kind: str, **fields) -> bytes:
    """One transcript line, as Claude Code writes it: JSON, ended."""
    return json.dumps({"type": kind, "cwd": CHECKOUT, **fields}).encode() + b"\n"


def _talk(n: int) -> bytes:
    """A subagent's transcript: its prompt, its text and one tool call, the call's result."""
    return b"".join([
        _line("user", message={"role": "user", "content": f"made-up question {n}"}),
        _line("assistant", message={"role": "assistant", "content": [
            {"type": "text", "text": f"made-up answer {n}"},
            {"type": "tool_use", "id": f"t{n}", "name": "Grep", "input": {"pattern": f"made-up-{n}"}}]}),
        _line("user", message={"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": f"t{n}", "content": f"made-up result {n}"}]})])


def _transcripts(reader) -> None:
    """Row 00000002's transcript, its pages and its two subagents."""
    pages = [_line("frame-link", sessionId=SESSION, frameUrl=f"https://claude.ai/made-up-page-{i}",
                   title=f"made-up page {i}", artifactCount=1) for i in range(1, PAGES + 1)]  # one per page
    path = reader.write(SESSION, _line("user", message={"role": "user", "content": "made-up prompt"}) + b"".join(pages),
                        project="-home-user-project-1")                      # the session's own transcript
    reader.add_subagent(path, "a0000000000000001", _talk(1),
                        {"agentType": "Explore", "description": "made-up task 1", "finished": True})  # ended: ✓
    reader.add_subagent(path, "a0000000000000002", _talk(2),
                        {"agentType": "general-purpose", "description": "made-up task 2"})  # running: ◐


def prepare(adapters, root: Path) -> None:
    """The checkout, its git and the transcripts; C's own `Changes` reads them."""
    fs = FakeFsReader(CHECKOUT)                                              # the checkout in memory
    for path in FILES:                                                       # each with a line
        fs.add_file(path, f"made-up content of {path}\n")
    fs.add_dir("billing/empty")                                              # a folder with nothing in it
    fs.add_file("/home/user/outside.txt", "outside\n")                       # outside the checkout
    fs.add_link("leak", "/home/user/outside.txt")                            # a link inside, leading out
    adapters.fs, adapters.git = fs, SceneGit()                               # replaced
    _transcripts(adapters.transcripts)                                       # the pages and the subagents
