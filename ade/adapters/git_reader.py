"""The only module that runs `git` (guard): read-only subcommands of one allow-list, raw output, each call
bounded in bytes, time and concurrency. Parsing is `model.changes` and `model.difftext`.

Git obeys the repository it runs in. Whatever the folder, the session's own included, every call takes four things out
of a repository's hands: a file monitor, its hooks, a repository that is an ordinary folder's content (`BASE_OPTIONS`;
git's manual, `safe.bareRepository`), and fetching what it lacks (`ALONE`: these calls read the disk, never the
network). Whether git is asked in a folder at all is `usecases._asked`'s to say.

What the app was started with may point git at one repository whatever the folder, as git itself says it to a hook or an
alias. None of that is handed on (`POINTING`): each folder is answered for by its own repository. Settings given through
the environment are, like those of the person's file: they are the person's, and never say where a repository is. It is
what git does when it goes from one repository into another (`sanitize_repo_env`, `run-command.c` of 2.56.1).

What a person set up for all their repositories stays out of one that somebody else made (`run_apart`): no settings and
no attributes of theirs or of the machine's, none of git's variables. A program of theirs would run on that folder's
files otherwise, for each file that asks for it by name (a filter; Git LFS is one). What goes along says which files
count as changed (`model.git_settings.CARRIED`); it is read by one line of its own, in no repository, and again after a
while. Nothing is written there either: `diff` puts a new index in the place of the old one when only a file's time
changed, whatever is said of optional locks (`refresh_index_quietly`, `builtin/diff.c`).
"""
from __future__ import annotations

import asyncio                                                               # the concurrency bound
from dataclasses import dataclass                                            # a result
from typing import Mapping                                                   # the environment's part

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.env import Env                                             # what every call inherits
from ade.model.git_settings import CARRIED, carried                          # what goes along into any folder

EXECUTABLE = "git"                                                           # found on the PATH
ALLOWED = ("status", "diff", "rev-parse", "merge-base", "worktree list", "show")  # read-only; the guard holds the same list
BASE_OPTIONS = ("--no-optional-locks", "-c", "core.fsmonitor=",              # no optional lock; no monitor: any word here,
                                                                             # `false` too, is a program before git 2.36
                "-c", "core.hooksPath=/dev/null",                            # no hook (git's manual, `core.hooksPath`)
                "-c", "safe.bareRepository=explicit")                        # never a repository with no `.git`
ALONE: Mapping[str, str] = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}  # nothing is fetched; no protocol,
                                                                             # for a git older than the first (2.45)
POINTING = frozenset({                                                       # never inherited: git's own list of what is
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_IMPLICIT_WORK_TREE",  # local to a
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",  # repository
    "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_CONFIG", "GIT_INTERNAL_SUPER_PREFIX",  # (`environment.c`)
    "GIT_REFERENCE_BACKEND"})                                                # and, since 2.54, where its branches are
CEILING = "GIT_CEILING_DIRECTORIES"                                          # where git stops looking upwards
NOWHERE = "/dev/null/none"                                                   # below what is no folder: never there
APART: Mapping[str, str] = {                                                 # nothing that holds for every repository:
    "HOME": NOWHERE, "XDG_CONFIG_HOME": NOWHERE,                             # the person's files, for a git of any age;
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",                    # the machine's;
    "GIT_CONFIG_GLOBAL": NOWHERE, "GIT_CONFIG_SYSTEM": NOWHERE}              # and both by their names since 2.32
UNWRITTEN = ("-c", "diff.autoRefreshIndex=false")                            # and the index is left as it is
THEIRS = ("config", "--null", "--get-regexp", f"^({'|'.join(CARRIED)})$".replace(".", "\\."))  # what a person set
CARRIED_FOR_S = 10.0                                                         # it is read again after this long
MAX_BYTES, TIMEOUT_S, CONCURRENCY = 4 * 1024 * 1024, 10.0, 4                 # per call; calls at once
_WRITING_OPTION = "--output"                                                 # `diff` and `show` write a file with it


class GitRefused(ValueError):
    """A subcommand outside `ALLOWED`: nothing was run."""


@dataclass(frozen=True)
class GitResult:
    """What one call printed."""
    code: int | None                                                         # the exit code; None when it timed out
    stdout: bytes                                                            # raw, up to MAX_BYTES
    stderr: str                                                              # as printed: «not a git repository» is shown as written
    cut: bool                                                                # True when stdout reached MAX_BYTES


def _argv(subcommand: str, args: tuple[str, ...], more: tuple[str, ...] = ()) -> tuple[str, ...]:
    """The whole line, `more` after the options of every line, or `GitRefused` before anything runs: a subcommand
    outside the list, an option that makes a reading subcommand write a file (`--output`), or an argument that is not
    one plain string."""
    if subcommand not in ALLOWED:                                            # e.g. commit, push, worktree add
        raise GitRefused(f"git {subcommand!r} is not one of the read-only subcommands {list(ALLOWED)}")
    for arg in args:                                                         # each argument as given
        if not isinstance(arg, str) or "\0" in arg:                          # not one argument
            raise GitRefused(f"not a git argument: {arg!r}")                 # refused
        if arg == _WRITING_OPTION or arg.startswith(_WRITING_OPTION + "="):  # git would write a file
            raise GitRefused(f"git {subcommand} {arg}: writes a file; this reader never writes")
    return (EXECUTABLE, *BASE_OPTIONS, *more, *subcommand.split(" "), *args)  # `worktree list` is two words


def _inherited() -> dict[str, str]:
    """This process's environment, short of what says where a repository is; `ALONE` on top of it."""
    return {**{name: value for name, value in Env().environment().items() if name not in POINTING}, **ALONE}


def _apart() -> dict[str, str]:
    """The same with none of git's own variables but where its programs are; `APART` and `ALONE` on top of it."""
    kept = {name: value for name, value in Env().environment().items()       # what is not git's
            if not name.startswith("GIT_") or name == "GIT_EXEC_PATH"}       # and the one that git needs to be git
    return {**kept, **APART, **ALONE}                                        # nobody's settings; nothing fetched


class GitReader:
    """Runs git; never writes with it."""

    def __init__(self):
        """No call yet; the bound on calls at once is made on the first one, on the running loop."""
        self._slots: tuple[asyncio.AbstractEventLoop, asyncio.Semaphore] | None = None  # (loop, semaphore)
        self._along: tuple[float, tuple[str, ...]] | None = None             # when it was read, and what goes along

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """`git <BASE_OPTIONS> <subcommand> <args…>` in `cwd`. `subcommand` is one entry of `ALLOWED` (two words for
        `worktree list`); anything else raises `GitRefused`. A non-zero exit is a result, not an error. No `git`
        on the PATH, or no such folder, raises the `OSError` that says so."""
        return await self._ran(cwd, _argv(subcommand, args), _inherited())   # git looks for its repository upwards too

    async def run_at(self, top: str, above: str, subcommand: str, *args: str) -> GitResult:
        """`run` in `top`, for the repository of that very folder: git looks for none in `above`, the folder that holds
        `top`, nor over it, so that what answers is the repository that was looked at, or none."""
        return await self._ran(top, _argv(subcommand, args), {**_inherited(), CEILING: above})  # that one, or none

    async def run_apart(self, top: str, above: str, subcommand: str, *args: str) -> GitResult:
        """`run_at` in a folder that somebody else made: with nothing that the person set up for all their repositories
        but `CARRIED`, so that no program of theirs is started on its files, and nothing written in it."""
        _argv(subcommand, args)                                              # refused before any process
        now = asyncio.get_running_loop().time()                              # never set back
        if self._along is None or now - self._along[0] >= CARRIED_FOR_S:     # not read yet, or a while ago
            self._along = (now, await self._read_along())                    # kept, with its time
        argv = _argv(subcommand, args, (*UNWRITTEN, *self._along[1]))        # with what goes along
        return await self._ran(top, argv, {**_apart(), CEILING: above})      # that repository, or none

    async def _read_along(self) -> tuple[str, ...]:
        """What of the person's settings goes along, as options: as git says it of all their settings outside any
        repository (`GIT_DIR` leads nowhere). Nothing when git does not answer."""
        ran = await self._ran("/", (EXECUTABLE, *THEIRS), {**_inherited(), "GIT_DIR": NOWHERE})  # it reads, no more
        if ran.code not in (0, 1) or ran.cut:                                # 1: none of them is set
            return ()                                                        # never a part of it
        env = Env()                                                          # where the person's files are
        return carried(ran.stdout, env.home().as_posix(), env.environment().get("XDG_CONFIG_HOME"))  # as options

    async def _ran(self, cwd: str, argv: tuple[str, ...], given: Mapping[str, str]) -> GitResult:
        """One bounded call of this line, in this folder, with this environment."""
        async with self._semaphore():                                        # at most CONCURRENCY at once
            ran = await _process.run(argv, cwd, given, TIMEOUT_S, MAX_BYTES)  # bounded in time and bytes
        return GitResult(ran.code, ran.stdout, ran.stderr.decode("utf-8", "replace"), ran.cut)  # raw

    def _semaphore(self) -> asyncio.Semaphore:
        """The bound of the running loop (a new loop, as in tests, gets its own)."""
        loop = asyncio.get_running_loop()                                    # where the calls wait
        if self._slots is None or self._slots[0] is not loop:                # first call on this loop
            self._slots = (loop, asyncio.Semaphore(CONCURRENCY))             # the bound
        return self._slots[1]                                                # shared by every call on it
