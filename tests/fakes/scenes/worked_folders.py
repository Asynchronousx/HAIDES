"""The scene `worked_folders` (`--scene worked_folders`): the default fixture's three rows in `/home/user/project-1`,
which is no repository, and row `00000002`'s conversation working in other folders and publishing pages.

- On the disk in memory: `project-1` (`notes.md`, and a clone nested in it, `vendor/lib-1`), the checkouts
  `/home/user/clone-1` (`README.md`, `src/app.py` modified, on `main`), `/home/user/secret-1` and
  `/home/user/built-1`, each with its repository on that disk. Git answers per folder
  (`tests/fakes/worktree_git.py`): each checkout's top, its status and its one worktree; `project-1` itself is no
  repository. `vendor/lib-1` names a program in its own settings, so git is not run there.
- Row `00000002`'s transcript, each call with its result: a Read in `project-1`, a Write in the scratch folder under
  `/tmp`, a Read in `clone-1/src`, a Read in `vendor/lib-1`, a Write in `/home/user/gone-1` (not on the disk), a
  refused Write in `secret-1`, a Bash line that clones `built-1` and builds it there; then a `frame-link` page, the
  recorded connector publish (`tests/fixtures/transcript-connector.json`) and a connector read of another page.
Every name, path, line and value is made up.
"""
from __future__ import annotations

import json                                                                  # transcript lines; the fixture
from pathlib import Path                                                     # the app's folder; the fixture's place

from tests.fakes.fs_reader import FakeFsReader                               # the disk in memory
from tests.fakes.worktree_git import LIST, WorktreeGit, porcelain            # git per folder
from tests.usecases.changes_rig import DIFF, NUMSTAT, REV_PARSE, STATUS, located, ordinary, status  # the lines run

HOME = "/home/user"                                                          # the fake app's home
CHECKOUT = f"{HOME}/project-1"                                               # every row's folder: no repository
CLONE = f"{HOME}/clone-1"                                                    # a checkout beside it, worked in
LIB = f"{CHECKOUT}/vendor/lib-1"                                             # a clone nested in the start folder
SECRET = f"{HOME}/secret-1"                                                  # a checkout only refused a write
BUILT = f"{HOME}/built-1"                                                    # a checkout only cloned and built by Bash
GONE = f"{HOME}/gone-1"                                                      # a folder written to, not on the disk
SESSION = "00000000-0000-4000-8000-000000000002"                             # row 00000002's conversation
SCRATCH = f"/tmp/claude-1000/-home-user-project-1/{SESSION}/scratchpad/plan.md"  # the scratch folder's file
FRAME = "https://claude.ai/made-up-frame-page"                               # the `frame-link` page
PUBLISHED = "https://claude.ai/artifact/MadeUpSlug0000000000"                # the recorded publish's page
READ_PAGE = "https://claude.ai/artifact/MadeUpReadSlug00000000"              # a page only read: never listed
FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "transcript-connector.json"  # the recorded pair
CHECKOUTS = {CLONE: ("README.md", "src/app.py"), LIB: ("a.py",), SECRET: ("x.txt",), BUILT: ("Makefile",)}  # files
CHANGED = "src/app.py"                                                       # the clone's one change
NAMES_ONE = '[filter "made-up"]\n\tclean = made-up-program\n'                # the nested clone's settings


def _checkout(git: WorktreeGit, fs: FakeFsReader, folder: str) -> None:
    """One checkout on `main`: its files on the disk, its top, its status, its numbers, its one worktree; the clone
    also with its one modified file's lines, as `scenes/worktrees.py` scripts a worktree."""
    fs.add_checkout(folder, NAMES_ONE if folder == LIB else "")              # its repository
    for name in CHECKOUTS[folder]:                                           # each with a line
        fs.add_file(f"{folder}/{name}", f"made-up content of {name}\n")
    records = (ordinary(CHANGED.encode()),) if folder == CLONE else ()       # the clone's change, or none
    git.answer_in(folder, *REV_PARSE, stdout=located(folder))                # its own top
    git.answer_in(folder, *STATUS, stdout=status(*records))                  # on `main`
    git.answer_in(folder, *NUMSTAT, stdout=f"2\t1\t{CHANGED}\0".encode() if records else b"")  # its numbers
    git.answer_in(folder, *LIST, stdout=porcelain((folder, "HEAD " + "4" * 40, "branch refs/heads/main")))
    if records:                                                              # the clone: its file's own lines
        git.answer_in(folder, *STATUS, "--", f":(literal){CHANGED}", stdout=status(*records))
        git.answer_in(folder, *DIFF, f":(literal){CHANGED}", stdout=(
            f"diff --git a/{CHANGED} b/{CHANGED}\n@@ -1,1 +1,2 @@\n-made-up old line\n+made-up new line\n"
            "+made-up line two\n").encode())                                 # its lines


def _line(kind: str, **fields) -> bytes:
    """One transcript line, as Claude Code writes it: JSON, ended."""
    return json.dumps({"type": kind, "cwd": CHECKOUT, **fields}).encode() + b"\n"


def _pair(call_id: str, name: str, tool_input: dict, result: object, error: bool = False) -> bytes:
    """A tool call and its result, two lines; a refusal carries `is_error`."""
    block = {"type": "tool_result", "tool_use_id": call_id, "content": result}  # the API's shape
    return _line("assistant", message={"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}) + _line(
        "user", message={"role": "user", "content": [{**block, "is_error": True} if error else block]})


def _recorded() -> bytes:
    """The recorded connector publish, its call and its result, as two lines."""
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))["data"]           # `{kind, line}` each
    return b"".join(json.dumps(item["line"]).encode() + b"\n" for item in data)  # in order


def _transcript() -> bytes:
    """Row 00000002's conversation: the prompt, the work, the pages."""
    read_text = json.dumps({"slug": "00000000-0000-4000-8000-000000000001", "title": "made-up read page",
                            "url": READ_PAGE})                               # what a read answers
    return b"".join([
        _line("user", message={"role": "user", "content": "made-up prompt"}),
        _pair("toolu_made_up_r1", "Read", {"file_path": f"{CHECKOUT}/notes.md"}, "made-up notes"),
        _pair("toolu_made_up_w1", "Write", {"file_path": SCRATCH, "content": "made-up plan"}, "made-up written"),
        _pair("toolu_made_up_r2", "Read", {"file_path": f"{CLONE}/src/app.py"}, "made-up source"),
        _pair("toolu_made_up_r3", "Read", {"file_path": f"{LIB}/a.py"}, "made-up library"),
        _pair("toolu_made_up_w2", "Write", {"file_path": f"{GONE}/x.py", "content": "made-up"}, "made-up written"),
        _pair("toolu_made_up_w3", "Write", {"file_path": f"{SECRET}/key.txt", "content": "made-up"},
              "made-up refusal", error=True),
        _pair("toolu_made_up_b1", "Bash", {"command": f"git clone https://example.invalid/made-up.git {BUILT} && "
                                                      f"cd {BUILT} && make"}, "made-up build output"),
        _line("frame-link", sessionId=SESSION, frameUrl=FRAME, title="made-up frame page", artifactCount=1),
        _recorded(),
        _pair("toolu_made_up_a1", "mcp__claude-artifacts__read_artifact", {"slug": "made-up"},
              [{"type": "text", "text": read_text}]),
    ])


def prepare(adapters, root: Path) -> None:
    """The folders on the disk in memory, their git, and row 00000002's transcript."""
    fs, git = FakeFsReader(CHECKOUT), WorktreeGit()                          # the disk; git per folder
    fs.add_file("notes.md", "made-up notes\n")                               # the start folder's own file
    for folder in CHECKOUTS:                                                 # each checkout
        _checkout(git, fs, folder)                                           # its files and its answers
    adapters.fs, adapters.git = fs, git                                      # replaced
    adapters.transcripts.write(SESSION, _transcript(), project="-home-user-project-1")  # the session's own
