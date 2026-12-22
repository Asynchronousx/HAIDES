"""The scene `worktrees` (`--scene worktrees`, the last push, W: the worktree switch): the default fixture's three rows
in `/home/user/project-1`, a repository of three worktrees as git lists them: its own on `main`, one beside it on
`fix/side` (`/home/user/project-1-side`) and an agent's under `.claude/worktrees/agent-1`, detached. Each worktree
has its own files and one change of its own, so that the tree, the head and the Diff tab's summary differ between
them. Git answers per folder (`tests/fakes/worktree_git.py`); no worktree is ever added on this machine. Every
name, line and value is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.fs_reader import FakeFsReader                               # the disk in memory
from tests.fakes.worktree_git import LIST, WorktreeGit, porcelain            # git per folder
from tests.usecases.changes_rig import DIFF, NUMSTAT, REV_PARSE, STATUS, located, ordinary, status  # C's lines

CHECKOUT = "/home/user/project-1"                                            # every row of the default fixture
SIDE = "/home/user/project-1-side"                                           # beside it
AGENT = "/home/user/project-1/.claude/worktrees/agent-1"                     # an agent's, inside it
WORKTREES = {                                                                # folder → (branch, its files, its change)
    CHECKOUT: (b"main", ("README.md", "src/app.py", "src/util.py"), "src/app.py"),
    SIDE: (b"fix/side", ("README.md", "src/app.py", "side-notes.md"), "side-notes.md"),
    AGENT: (b"(detached)", ("README.md", "agent.py"), "agent.py"),
}
LISTED = porcelain((CHECKOUT, "HEAD " + "1" * 40, "branch refs/heads/main"),  # git's order
                   (SIDE, "HEAD " + "2" * 40, "branch refs/heads/fix/side"),
                   (AGENT, "HEAD " + "3" * 40, "detached"))


def _worktree(git: WorktreeGit, fs: FakeFsReader, folder: str) -> None:
    """One worktree: its files on disk, its top, its status with one modified file, that file's numbers and lines,
    and the list git prints in it."""
    branch, names, changed = WORKTREES[folder]                               # its facts
    for name in names:                                                       # each with a line
        fs.add_file(f"{folder}/{name}", f"made-up content of {name} in {folder.rsplit('/', 1)[1]}\n")
    record = ordinary(changed.encode())                                      # one modified file
    git.answer_in(folder, *REV_PARSE, stdout=located(folder))                # its own top
    git.answer_in(folder, *STATUS, stdout=status(record, branch=branch))     # its branch, its change
    git.answer_in(folder, *NUMSTAT, stdout=f"2\t1\t{changed}\0".encode())    # its numbers
    git.answer_in(folder, *STATUS, "--", f":(literal){changed}", stdout=status(record, branch=branch))
    git.answer_in(folder, *DIFF, f":(literal){changed}", stdout=(
        f"diff --git a/{changed} b/{changed}\n@@ -1,1 +1,2 @@\n-made-up old line\n+made-up new line\n"
        "+made-up line two\n").encode())                                     # its lines
    git.answer_in(folder, *LIST, stdout=LISTED)                              # the same list everywhere


def prepare(adapters, root: Path) -> None:
    """The three worktrees on the disk in memory and their git."""
    fs, git = FakeFsReader(CHECKOUT), WorktreeGit()                          # the disk; git per folder
    for folder in WORKTREES:                                                 # each worktree
        _worktree(git, fs, folder)                                           # its files and its answers
    common = fs.add_checkout(CHECKOUT)                                       # the repository, in its own worktree
    fs.add_worktree(SIDE, common, "project-1-side"), fs.add_worktree(AGENT, common, "agent-1")  # the two others
    adapters.fs, adapters.git = fs, git                                      # replaced
