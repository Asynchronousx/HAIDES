"""Repositories made up on the disk with the real git, for the tests of what the app lets git do.

Some name a program of their own, as a folder nobody vouched for may. That program is a `Trap`: it writes one word in a
file of the test's own folder and nothing else, so that a test sees whether it was started. `alone` keeps the person's
own git settings out: they are neither read nor needed, and what is in them never decides a test.

It holds on every host: a path in a text git reads is written with `/`, a line ends in one character.
"""
import os                                                                    # a file's time, git's environment
import re                                                                    # the version git prints
import subprocess                                                            # the tests' own git
from pathlib import Path                                                     # the made-up folders

from ade.adapters import hosted                                              # this host's name
from ade.model.path_form import inner                                        # a path in the app's form

ELSEWHERE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CEILING_DIRECTORIES")  # they point
NAMES = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")       # who commits here
         for what, value in (("NAME", "made-up"), ("EMAIL", "made-up@example.org"))}
STILL = ("-c", "maintenance.auto=false", "-c", "gc.auto=0")                  # what a commit starts beside itself
FIRST = "one\ntwo\n"                                                         # what `a.txt` says in the one commit


def version() -> "tuple[int, int]":
    """The version of the git on the PATH: (2, 45)."""
    said = subprocess.run(["git", "--version"], capture_output=True, text=True, check=True).stdout  # `git version 2.45.1`
    return tuple(int(n) for n in re.search(r"(\d+)\.(\d+)", said).groups())  # its first two numbers


def form(path: Path | str) -> str:
    """A path of a test as the app writes it."""
    return inner(str(path), hosted.name())                                   # with `/`, on every host


def put(path: Path, text: str) -> None:
    """The file `path` made with `text`, letter for letter."""
    path.unlink(missing_ok=True)                                             # the third host writes over no hidden one, as
    path.write_bytes(text.encode("utf-8"))                                   # git leaves a `.git`; no line end turned


def link(there: Path | str, path: Path) -> None:
    """`path` made a link to `there`."""
    os.symlink(there, path, target_is_directory=os.path.isdir(there))        # the third host asks which kind


def dropped(path: Path) -> None:
    """A file of git's removed; it makes some read-only, which the third host keeps."""
    path.chmod(0o644), path.unlink()                                         # gone


def alone(monkeypatch, folder: Path) -> None:
    """Git, the tests' and the app's, reads two empty files for the person's settings and the system's, and finds nothing
    more of the person's: their home is a folder of the test, which is not there."""
    empty = folder / "empty.conf"                                            # one file for both
    put(empty, "")                                                           # no setting at all
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))                      # not the person's
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(empty))                      # not the system's
    monkeypatch.setenv("HOME", str(folder / "person")), monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)  # no home
    for name in ELSEWHERE:                                                   # what would lead git to another folder
        monkeypatch.delenv(name, raising=False)                              # not given


def git(at: Path, *words: str, given: str = "") -> str:
    """One git command that makes a folder, with `given` on its stdin; what it printed. Its failure ends the test. No
    housekeeping goes on after it, which would change the folder while the test looks."""
    ran = tried(at, *words, given=given)                                     # run
    assert ran.returncode == 0, f"git {' '.join(words)}: {ran.stderr}"       # with git's words
    return ran.stdout.strip()                                                # an object's name, mostly


def tried(at: Path, *words: str, given: str = "") -> subprocess.CompletedProcess:
    """`git`, whatever comes of it."""
    return subprocess.run(["git", *STILL, *words], cwd=at, input=given, capture_output=True, encoding="utf-8",
                          env={**os.environ, **NAMES})                       # its paths in one encoding


class Trap:
    """A program named in a repository's settings: it says that it was started, and passes its input on."""

    def __init__(self, folder: Path, name: str = "ran"):
        """Not started yet; `folder` is the test's own."""
        self.mark = folder / f"{name}.txt"                                   # one word per start
        self.word = f"echo ran >> '{self.mark.as_posix()}'"                  # all it does
        self.line = f"{self.word}; cat"                                      # as a filter

    def sprung(self) -> bool:
        """Whether it was started since the last time this was asked."""
        there = self.mark.exists()                                           # one word, or more
        self.mark.unlink(missing_ok=True)                                    # set again
        return there                                                         # seen once

    def script(self, path: Path) -> None:
        """The program as a file of its own, where git looks for one."""
        path.parent.mkdir(parents=True, exist_ok=True)                       # its folder
        put(path, f"#!/bin/sh\n{self.word}\n")                               # the same word
        path.chmod(0o755)                                                    # it may be started


def plain(folder: Path) -> Path:
    """An ordinary repository in `folder`: one commit with `a.txt` and `c.txt`, then `a.txt` changed, `b.txt` new, and
    `c.txt` the same with another time than git noted, as after a copy."""
    folder.mkdir(parents=True, exist_ok=True)                                # the checkout
    git(folder, "init", "-q", "-b", "main")                                  # its own `.git`
    put(folder / "a.txt", FIRST), put(folder / "c.txt", "same\n")            # two files
    git(folder, "add", "-A"), git(folder, "commit", "-q", "-m", "made-up")   # tracked
    put(folder / "a.txt", "one\nTWO\n"), put(folder / "b.txt", "new\n")     # changed since; not tracked
    os.utime(folder / "c.txt", (1, 1))                                       # git reads it again, and finds it alike
    return folder                                                            # as a session finds it


def setting(git_dir: Path, text: str, name: str = "config") -> None:
    """`text` after what the git directory's settings say already."""
    with open(git_dir / name, "a", encoding="utf-8", newline="\n") as config:  # as git wrote it
        config.write(text)                                                   # in git's own form


def filtered(git_dir: Path, trap: Trap) -> None:
    """The trap as the filter of every file of that repository."""
    setting(git_dir, f'[filter "x"]\n\tclean = "{trap.line}"\n')             # the program
    (git_dir / "info").mkdir(exist_ok=True)                                  # not every git makes it
    put(git_dir / "info" / "attributes", "* filter=x\n")                     # for every file


def monitored(git_dir: Path, trap: Trap) -> None:
    """The trap as the repository's file monitor."""
    setting(git_dir, f'[core]\n\tfsmonitor = "{trap.line} #"\n')            # what git adds to the line is a comment


def hooked(git_dir: Path, trap: Trap) -> None:
    """The trap as the repository's own hooks: no setting names them, they are files of the git directory."""
    for name in ("post-index-change", "pre-commit", "post-checkout", "reference-transaction"):  # any that reads may meet
        trap.script(git_dir / "hooks" / name)                                # where git looks


def lacking(folder: Path, trap: Trap, lost: str) -> None:
    """The object `lost` taken out of the repository, and the trap named as the program to fetch it with, from a folder
    that is there."""
    promised(folder, lost, folder.parent.as_posix())                         # said to be there
    git(folder, "config", "remote.far.uploadpack", f"{trap.word}; false")    # and asked for so


def promised(folder: Path, lost: str, address: str) -> None:
    """The object `lost` (`HEAD^{tree}`, `HEAD:a.txt`) taken out of the repository, which says that whoever is at
    `address` has it, as a clone of a part does."""
    name = git(folder, "rev-parse", lost)                                    # the object's name
    for key, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "far"),  # some may lack
                       ("remote.far.promisor", "true"), ("remote.far.url", address)):  # and who has them
        git(folder, "config", key, value)                                    # in the repository's own settings
    dropped(folder / ".git" / "objects" / name[:2] / name[2:])               # not there any more


def hidden(outer: Path, trap: Trap, place: str = "assets/x") -> Path:
    """A repository hidden in the ordinary one at `outer`: a folder that holds a git directory's files with no `.git`,
    tracked by the outer one like any other content, with the trap as its filter. The folder."""
    inside = outer / place                                                   # an ordinary folder, by its look
    inside.mkdir(parents=True)                                               # made
    git(inside, "init", "-q", "--bare", "-b", "main", ".")                   # its files stand here, in plain sight
    put(inside / "README.md", "hello\n")                                     # what a session would read
    own = ("--git-dir=.", "--work-tree=.")                                   # the hidden repository
    git(inside, *own, "add", "README.md"), git(inside, *own, "commit", "-q", "-m", "made-up")  # tracks it too
    git(inside, "config", "--file", "config", "core.bare", "false")          # it says that it has files
    git(inside, "config", "--file", "config", "core.worktree", ".")          # these
    filtered(inside, trap)                                                   # and what they pass through
    os.utime(inside / "README.md", (1, 1))                                   # another time than git noted: looked at
    return inside                                                            # nothing marks it in a listing


def half(folder: Path, shut: bool = False) -> None:
    """A `.git` in `folder` that git passes over, to look further: it names a branch, and what should hold the objects is a
    plain file, or a folder that is `shut`."""
    folder.mkdir(exist_ok=True), (folder / ".git" / "refs").mkdir(parents=True)  # what a listing shows of one
    put(folder / ".git" / "HEAD", "ref: refs/heads/main\n")                  # the first thing git looks at
    (folder / ".git" / "objects").mkdir(0o600) if shut else put(folder / ".git" / "objects", "")  # what it cannot enter


def takes(folder: Path) -> bool:
    """Whether this host's git takes the `.git` in `folder` for a repository's: its own word. The third host's asks only
    whether `objects` and `refs` are there, so it takes a `half` one."""
    return tried(folder, "rev-parse", "--absolute-git-dir").stdout.strip() == f"{form(folder)}/.git"  # it starts nothing


def linked(main: Path, folder: Path) -> Path:
    """A worktree of `main`'s repository in `folder`, on a branch of its own."""
    git(main, "worktree", "add", "-q", "-b", folder.name, str(folder))       # as a person adds one
    return folder                                                            # its top


def bare(folder: Path, source: Path) -> Path:
    """`source` cloned without files into `folder`: a repository that others are worktrees of."""
    git(source, "clone", "-q", "--bare", str(source), str(folder))           # its git directory's files stand in it
    return folder                                                            # `core.bare = true`


def held(outer: Path, source: Path, place: str = "libs/one") -> Path:
    """`source` as a submodule of `outer` at `place`: its git directory is in the outer one's, and names it back."""
    git(outer, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(source), place)  # from this disk
    git(outer, "commit", "-q", "-m", "made-up")                              # recorded
    return outer / place                                                     # its top
