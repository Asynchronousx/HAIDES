"""The only module that runs `git` (guard): read-only subcommands of one allow-list, raw output, each call
bounded in bytes, time and concurrency. Parsing is `model.changes` and `model.difftext`.

Git obeys the repository it runs in. Whatever the folder, the session's own included, every call takes four things out
of a repository's hands: a file monitor, its hooks, a repository that is an ordinary folder's content (`BASE_OPTIONS`;
git's manual, `safe.bareRepository`), and fetching what it lacks (`ALONE`: these calls read the disk, never the
network). Whether git is asked in a folder at all is `usecases._asked`'s to say.

Hooks are looked for in `NOWHERE`, which holds nothing because it is no folder: `/dev/null`, as git's manual says
(`core.hooksPath`). Git on the third host takes that for an ordinary path on whatever drive it stands on
(`compat/mingw.c`), so there it is a file that is known to be one: this program's own.

Which program stands for git is asked before each call (`GitProgram`): the word itself on the first host; where that word
may stand for something else, that host's half says which, or that there is none (`GitMissing`: nothing is run).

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
import os                                                                    # the system's empty device
import sys                                                                   # this program's own file
from dataclasses import dataclass                                            # a result
from pathlib import Path                                                     # a path's slashes
from typing import Callable, Mapping                                         # the host's own run; the environment's part

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.env import Env                                             # what every call inherits
from ade.model.git_settings import CARRIED, carried                          # what goes along into any folder

EXECUTABLE = "git"                                                           # found on the PATH
ALLOWED = ("status", "diff", "rev-parse", "merge-base", "worktree list", "show")  # read-only; the guard holds the same list
NOWHERE = os.devnull if os.path.isabs(os.devnull) else sys.executable        # a whole path that is no folder
NO_PLACE = f"{NOWHERE}/none"                                                 # below it: never there
BASE_OPTIONS = ("--no-optional-locks", "-c", "core.fsmonitor=",              # no optional lock; no monitor: any word here,
                                                                             # `false` too, is a program before git 2.36
                "-c", f"core.hooksPath={NOWHERE}",                           # no hook
                "-c", "safe.bareRepository=explicit")                        # never a repository with no `.git`
ALONE: Mapping[str, str] = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}  # nothing is fetched; no protocol,
                                                                             # for a git older than the first (2.45)
POINTING = frozenset({                                                       # never inherited: git's own list of what is
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_IMPLICIT_WORK_TREE",  # local to a
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",  # repository
    "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_CONFIG", "GIT_INTERNAL_SUPER_PREFIX",  # (`environment.c`)
    "GIT_REFERENCE_BACKEND"})                                                # and, since 2.54, where its branches are
CEILING = "GIT_CEILING_DIRECTORIES"                                          # where git stops looking upwards
APART: Mapping[str, str] = {                                                 # nothing that holds for every repository:
    "HOME": NO_PLACE, "XDG_CONFIG_HOME": NO_PLACE,                           # the person's files, for a git of any age;
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",                    # the machine's;
    "GIT_CONFIG_GLOBAL": NO_PLACE, "GIT_CONFIG_SYSTEM": NO_PLACE}            # and both by their names since 2.32
UNWRITTEN = ("-c", "diff.autoRefreshIndex=false")                            # and the index is left as it is
THEIRS = ("config", "--null", "--get-regexp", f"^({'|'.join(CARRIED)})$".replace(".", "\\."))  # what a person set
CARRIED_FOR_S = 10.0                                                         # it is read again after this long
MAX_BYTES, TIMEOUT_S, CONCURRENCY = 4 * 1024 * 1024, 10.0, 4                 # per call; calls at once
_WRITING_OPTION = "--output"                                                 # `diff` and `show` write a file with it


class GitRefused(ValueError):
    """A subcommand outside `ALLOWED`: nothing was run."""


class GitMissing(FileNotFoundError):
    """There is no git on this machine: nothing was run. A folder that is not there is not said by this one."""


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


def _home(environ: Mapping[str, str]) -> str:
    """The folder that git calls the person's home, with forward slashes: `HOME`; on the third host, which seldom sets it,
    the home share where it can be reached now, else the profile (`setup_windows_environment`, `compat/mingw.c`). "" where
    nothing says one. It may wait for another computer's disk."""
    drive, below = environ.get("HOMEDRIVE"), environ.get("HOMEPATH")         # the home share's two halves
    share = drive + below if drive and below else ""                         # one is not enough
    home = environ.get("HOME") or (share if os.path.isdir(share) else environ.get("USERPROFILE", ""))  # the first there is
    return Path(home).as_posix() if home else ""                             # as git writes a path


class GitProgram:
    """Which program stands for git (`adapters.hosted`, the row `git_program`): on the first host the word itself, which the
    run finds on the PATH."""

    async def now(self, environ: Mapping[str, str]) -> str:
        """The program a call with `environ` starts, asked before each one; `GitMissing` where it is known that there is
        none."""
        return EXECUTABLE                                                    # nothing is looked up before the run


class GitReader:
    """Runs git; never writes with it."""

    def __init__(self, run: Callable | None = None, program: GitProgram | None = None):
        """No call yet; the bound on calls at once is made on the first one, on the running loop. `run`: the host's own
        (`adapters.hosted`); None: `_process`'s, read at each call. `program`: the host's own too; None: the word."""
        self._run, self._program = run, program or GitProgram()              # what starts one; which one
        self._slots: tuple[asyncio.AbstractEventLoop, asyncio.Semaphore] | None = None  # (loop, semaphore)
        self._along: tuple[float, tuple[str, ...]] | None = None             # when it was read, and what goes along

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """`git <BASE_OPTIONS> <subcommand> <args…>` in `cwd`. `subcommand` is one entry of `ALLOWED` (two words for
        `worktree list`); anything else raises `GitRefused`. A non-zero exit is a result, not an error. No git on this
        machine raises `GitMissing`; no such folder, the `OSError` that says so."""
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
        given = {**_inherited(), "GIT_DIR": NO_PLACE}                        # as the person's own git, of no repository
        ran = await self._ran(os.path.abspath(os.sep), (EXECUTABLE, *THEIRS), given)  # it reads, no more
        if ran.code not in (0, 1) or ran.cut:                                # 1: none of them is set
            return ()                                                        # never a part of it
        home = await asyncio.to_thread(_home, given)                         # nothing else waits for that disk
        return carried(ran.stdout, home, given.get("XDG_CONFIG_HOME"))       # as options

    async def _ran(self, cwd: str, line: tuple[str, ...], given: Mapping[str, str]) -> GitResult:
        """One bounded call of this line, in this folder, with this environment, of the program that stands for git."""
        async with self._semaphore():                                        # at most CONCURRENCY at once
            argv = (await self._program.now(given), *line[1:])               # the word, or this system's own answer
            try:
                ran = await (self._run or _process.run)(argv, cwd, given, TIMEOUT_S, MAX_BYTES)  # bounded in time and bytes
            except FileNotFoundError as error:                               # the program, or the folder
                if error.filename == cwd:                                    # the folder is gone
                    raise                                                    # as the system says it
                raise GitMissing(error.errno, error.strerror, EXECUTABLE) from error  # no git
        return GitResult(ran.code, ran.stdout, ran.stderr.decode("utf-8", "replace"), ran.cut)  # raw

    def _semaphore(self) -> asyncio.Semaphore:
        """The bound of the running loop (a new loop, as in tests, gets its own)."""
        loop = asyncio.get_running_loop()                                    # where the calls wait
        if self._slots is None or self._slots[0] is not loop:                # first call on this loop
            self._slots = (loop, asyncio.Semaphore(CONCURRENCY))             # the bound
        return self._slots[1]                                                # shared by every call on it
