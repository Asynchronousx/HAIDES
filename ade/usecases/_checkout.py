"""Where a session's reads go: the checkout that contains its folder, and every path confined to it
after its links were followed. A part of `usecases/changes`, apart because locating and confining is a job of its
own; `Changes.root` and `Changes.confine` are its public face. Git is asked through `usecases._asked` alone: in the
session's own folder as it is, in another one only where it may be. In a folder where it may not, the reads go to that
folder all the same, and why git has nothing to say is said.

The root git prints has its links resolved (git 2.54 here: run in `/home/…`, where `/home` is a link to `/var/home`,
it prints `/var/home/…`); the transcripts write paths as the session's folder is spelled, so the root is also given
in that spelling (`written`), from where git says the folder lies under the root (`--show-prefix`).
"""
from __future__ import annotations

import posixpath                                                             # path arithmetic: no disk
from dataclasses import dataclass, replace                                   # a checkout's facts; a picked one
from typing import Callable, Iterable                                        # the picks' reader; touched paths

from ade.adapters.fs_reader import FsReader                                  # link resolution, a folder's names
from ade.adapters.git_place import GitPlaces                                 # a folder's repository, from the disk
from ade.adapters.git_reader import EXECUTABLE, GitMissing, GitReader, GitResult  # raw git output; git's own name; none
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import (LINUX, folded, inner, is_absolute, is_placeless, join, rooted, split,  # a path's
                                 tidy, unslashed)                            # written forms
from ade.model.paths import SESSION_FOLDER, OutsideRoot, is_inside, relative_to_root  # confinement; the folder's name
from ade.model.session import Row                                            # a session
from ade.model.state import Problem                                          # what the page is told
from ade.usecases._asked import Asked, Closed, NoCheckout                    # git, where it may be asked

GIT_KIND = EXECUTABLE                                                        # a git `Problem`'s kind: the tool's own name
_LOCATE = ("rev-parse", "--show-toplevel", "--absolute-git-dir", "--show-prefix")  # top, git dir, prefix
NOT_A_REPOSITORY = "not a git repository"                                    # how git says it (stderr)
CLOSED = "git is not run in this folder: its own settings could start a program"  # said in the place of its changes
RAW_MAX_CHARS = 2000                                                         # what a problem shows of raw output
WORKTREE_SHOWN = "the worktree shown"                                        # how a note names a picked worktree


class Failed(RuntimeError):
    """A git call that failed or printed what does not parse: its `Problem`, raw output included (moved here from
    `usecases.changes`, so that `usecases._file_lines` raises the same failure)."""

    def __init__(self, said: Problem):
        """The message is the problem's; the table answers it as written."""
        super().__init__(said["message"])                                    # said as it is
        self.problem = said                                                  # for a panel's notes


def literal(path: str) -> str:
    """A pathspec that names exactly this path, whatever characters it holds."""
    return f":(literal){path}"                                               # no glob, no magic


def problem(message: str, raw: str | None = None, kind: str = GIT_KIND) -> Problem:
    """A `Problem` with its raw text bounded; an empty raw text is None."""
    return Problem(kind=kind, message=message, raw=raw[:RAW_MAX_CHARS] if raw else None)  # as the page shows it


def reason(error: Closed) -> str:
    """The setting that closes a folder and its file, for the hover: bounded, each character of it one that can be shown
    (a second name may hold any)."""
    return "".join(c if c.isprintable() else "?" for c in str(error))[:RAW_MAX_CHARS]  # as the page shows it


def git_problem(what: str, ran: GitResult) -> Problem:
    """A git call that did not answer: its exit code (or the timeout, or the cut), and what it printed."""
    why = "timed out" if ran.code is None else ("printed more than it may" if ran.cut else f"exited {ran.code}")
    raw = ran.stderr or ran.stdout.decode("utf-8", "replace")                # git's own words
    first = raw.strip().splitlines()[0] if raw.strip() else "nothing said"   # the line that says why
    return problem(f"git {what} {why}: {first}", raw)                        # with the whole output


@dataclass(frozen=True)
class Checkout:
    """Where a row's reads go: the root (links resolved), as the row's folder spells it, and its git directory."""
    root: str                                                                # what reads are confined to; git runs here
    written: str                                                             # the root as the transcripts spell it
    git_dir: str | None                                                      # None: not a repository, or git failed
    problem: Problem | None = None                                           # why there is no git directory
    outside: bool = False                                                    # not a repository
    picked: bool = False                                                     # a worktree picked in Files, not its own
    closed: str | None = None                                                # git is not run there, for this (`reason`)
    missing: bool = False                                                    # there is no git on this machine
    home: str | None = None                                                  # under a pick, the session's own folder


def written(cwd: str, prefix: str, root: str, host: str = LINUX) -> str:
    """The root spelled as the row's folder spells it: `/home/u/p` for the folder `/home/u/p/sub` whose place under
    the root is `sub` (git's `--show-prefix`), whatever links the spelling goes through. The root itself when the
    folder's spelling does not end in that place, as names compare on `host`."""
    rel = prefix.strip("/")                                                  # `sub/` → `sub`; the root: ``
    if not rel:                                                              # the folder is the root
        return cwd                                                           # spelled as the row has it
    under = folded(cwd, host).endswith("/" + folded(rel, host))              # it ends in that place
    return rooted(cwd[:-len(rel) - 1], cwd, host) if under else root         # the same tail cut off, or the root


def respelled(paths: Iterable[str], spelled: str, root: str, host: str = LINUX) -> frozenset[str]:
    """Paths under `spelled` moved onto `root`; any other path as written."""
    if spelled == root:                                                      # one spelling only
        return frozenset(paths)                                              # as written
    return frozenset(posixpath.join(root, relative_to_root(spelled, p, host)) if is_inside(spelled, p, host) else p
                     for p in paths)                                         # each under the one spelling


def _located_lines(ran: GitResult, host: str = LINUX) -> list[str] | None:
    """The root, the git directory and the prefix `_LOCATE` printed, when it answered as a repository; else None. The
    two folders in the inner form of `host`'s paths."""
    lines = ran.stdout.decode("utf-8", "surrogateescape").split("\n")        # root, git directory, prefix, ""
    found = [*(inner(line, host) for line in lines[:2]), *lines[2:3]]        # the first two are folders
    ok = ran.code == 0 and len(lines) == 4 and is_absolute(found[0], host) and is_absolute(found[1], host)  # all there
    return found if ok else None                                             # or not a repository's answer


class Locator:
    """Finds a row's checkout with git, asks git there, and confines paths to it on disk. Keeps one thing between
    calls: a folder outside any repository, resolved once per path (as `usecases.sessions` keeps a folder's shown
    form)."""

    def __init__(self, git: GitReader, fs: FsReader):
        """The two readers it asks; no pick is read until `use_picks`, no other system's paths until `use_host`."""
        self._fs, self._places = fs, GitPlaces(fs)                           # the disk; which repository is where on it
        self._asked = Asked(git, self._places)                               # git, kept there alone
        self._resolved: dict[str, str] = {}                                  # folder as written → resolved, once each
        self._picks: Callable[[str], str | None] = lambda key: None          # a session's picked worktree
        self._host: Callable[[], str] = lambda: LINUX                        # whose paths these are

    def use_picks(self, picks: Callable[[str], str | None]) -> None:
        """Read each session's pick through `picks` (its key → the worktree Files shows, as git lists its folder, or
        None for its own; W: `Changes` hands it a reader of the shared view, once)."""
        self._picks = picks                                                  # asked at every `locate`

    def use_host(self, host: Callable[[], str]) -> None:
        """Read the system whose paths these are through `host` (`ViewHub.host`, which the launcher names once)."""
        self._host = host                                                    # asked at every read
        self._asked.use_host(host)                                           # and before every run of git

    @property
    def host(self) -> str:
        """The system whose paths these are, as `usecases.worked_folders` asks it too."""
        return self._host()                                                  # as named now

    async def locate(self, row: Row) -> Checkout:
        """The checkout the row's reads go to: under a pick, the picked worktree's (git run in its folder, which is
        then also the spelling of `written`, when it may be asked there), marked `picked`; else `locate_own`."""
        folder = self._picks(row.key)                                        # the worktree Files shows, if another
        if folder is None:                                                   # the session's own
            return await self.locate_own(row)                                # as before the switch
        home = tidy(row.cwd, self.host)                                      # whose worktrees may be asked in
        return replace(await self._located(folder, WORKTREE_SHOWN, home), picked=True, home=home)  # its answer there

    async def locate_own(self, row: Row) -> Checkout:
        """The row's own checkout, whatever is picked (`_located` in its folder)."""
        return await self.locate_folder(row.cwd)                             # as any folder a session runs in

    async def locate_folder(self, folder: str) -> Checkout:
        """The checkout of a folder that a session runs in, or is about to."""
        return await self._located(tidy(folder, self.host), SESSION_FOLDER)  # one spelling of the folder

    def shown_folder(self, row: Row) -> str:
        """The folder Files shows for the row: the picked worktree's top, or the session's own folder."""
        return self._picks(row.key) or row.cwd                               # one answer

    async def checkout_of(self, folder: str) -> str | None:
        """The top of the checkout that holds `folder`, links resolved, as the disk shows it: no git is run, whatever
        the folder; None outside any repository, and for one that has no files."""
        place = await self._places.holding(folder, self.host)                # a few looks at the disk
        return None if place is None or place.bare else place.top            # its top, or none

    async def ask(self, where: Checkout, subcommand: str, *args: str) -> GitResult:
        """Git in the checkout `where`: the session's own, or under a pick another one, looked at again right before.
        `Failed` with the reason when it may not be asked there any more; `OSError` as the reader raises it."""
        try:
            return await (self._asked.own(where.root, subcommand, *args) if where.home is None  # bounded, read-only
                          else self._asked.run(where.root, where.home, subcommand, *args))  # the same, where it may be
        except NoCheckout:                                                   # its `.git` is gone since
            raise Failed(problem(f"{WORKTREE_SHOWN}: {NOT_A_REPOSITORY}")) from None  # said
        except Closed as error:                                              # it says something else since
            raise Failed(problem(CLOSED, reason(error))) from None           # said

    async def _located(self, cwd: str, named: str, home: str | None = None) -> Checkout:
        """A folder's checkout: `git rev-parse --show-toplevel --absolute-git-dir --show-prefix` in it (git prints
        the root with its links resolved, and where the folder lies under it); outside a repository, where git may not
        be asked (`home`: the session's own folder, for another one than that), where there is no git, or when git cannot
        answer, the folder itself resolved on disk, with the reason (`named`: how a note names the folder)."""
        try:
            ran = await (self._asked.own(cwd, *_LOCATE) if home is None      # the session's own; bounded, read-only
                         else self._asked.run(cwd, home, *_LOCATE))          # another, where it may be asked
        except NoCheckout as error:                                          # outside any repository, seen on the disk
            return Checkout(await self._folder(cwd), cwd, None, problem(f"{named}: {NOT_A_REPOSITORY}",
                                                                        str(error)), True)  # the folder itself
        except Closed as error:                                              # a repository that git would obey
            return Checkout(await self._folder(cwd), cwd, None, closed=reason(error))  # its files alone
        except GitMissing:                                                   # there is no git on this machine
            return Checkout(await self._folder(cwd), cwd, None, missing=True)  # its files alone
        except OSError as error:                                             # the folder is gone, or git cannot start
            gone = isinstance(error, FileNotFoundError) and str(error.filename) == cwd  # the words of Files for it
            return Checkout(await self._folder(cwd), cwd, None, problem(f"{named} is gone" if gone else
                                                                        f"git cannot run in {named}", str(error)))
        lines = _located_lines(ran, self.host)                               # root, git directory, prefix
        if lines:                                                            # a repository
            return Checkout(lines[0], written(cwd, lines[2], lines[0], self.host), lines[1])  # its facts
        if ran.code is not None and NOT_A_REPOSITORY in ran.stderr:          # outside any repository
            return Checkout(await self._folder(cwd), cwd, None, problem(f"{named}: {NOT_A_REPOSITORY}",
                                                                        ran.stderr), True)  # the folder itself
        return Checkout(await self._folder(cwd), cwd, None, git_problem("rev-parse", ran))  # git failed: its words

    async def _folder(self, cwd: str) -> str:
        """A folder outside any repository, its links followed once per path (as written when it cannot be: gone,
        or a loop of links), the answer kept as `usecases.sessions` keeps a folder's shown form."""
        if cwd not in self._resolved:                                        # not asked before
            try:
                self._resolved[cwd] = await self._fs.resolve(cwd)            # the adapter's `realpath`
            except OSError:                                                  # nothing there
                self._resolved[cwd] = cwd                                    # as written
        return self._resolved[cwd]                                           # the first answer, kept

    async def confine(self, root: str, path: str) -> str:
        """`path` (absolute, or relative to `root`) relative to `root` after every link was followed; `OutsideRoot`
        when it leaves it: a link out, a climb out, an absolute path elsewhere, an empty path or one with a NUL, and,
        before the disk is asked, a text that must not be looked up (`hostile_path.barred`)."""
        if not isinstance(path, str) or not path or "\0" in path:            # nothing, or not one path
            raise OutsideRoot(f"not a path of the checkout: {path!r}")       # refused, named
        full = join(root, inner(path, self.host), host=self.host)            # absolute, as asked or under the root
        if is_placeless(full, self.host) or barred(full, self.host, near=root):  # never even looked up
            raise OutsideRoot(f"not a path of the checkout: {path!r}")       # refused, named; the disk is not asked
        real = await self._real(unslashed(full, self.host), root)            # every link followed
        return relative_to_root(root, real, self.host)                       # refused when outside

    async def _real(self, path: str, root: str) -> str:
        """`path` with every link followed. A path that does not exist (a deleted file) is its longest existing
        folder, resolved, then the rest as written; a link there that leads nowhere is refused, never placed."""
        tail: list[str] = []                                                 # the segments that do not exist
        while True:                                                          # up to an existing folder
            try:
                real = await self._fs.resolve(path)                          # every link followed
            except FileNotFoundError:                                        # not there (or a link to nowhere)
                path, name = split(path, self.host)                          # its folder, its name
                if name in ("", ".", ".."):                                  # a climb past what does not exist
                    raise OutsideRoot("climbs out of a folder that does not exist")  # no path the app resolved
                tail.append(name)                                            # placed after its folder
                continue                                                     # one folder up
            if tail:                                                         # under an existing folder
                await self._no_link(real, tail[-1], root)                    # the first missing name is no link
            return posixpath.join(real, *reversed(tail))                     # the folder, then the rest as written

    async def _no_link(self, folder: str, name: str, root: str) -> None:
        """Refuse a name that `resolve` could not follow although the folder lists it: a link that leads nowhere."""
        if any(entry.name == name for entry in await self._fs.list_dir(folder, root)):  # it is there after all
            raise OutsideRoot("a link that leads nowhere is not followed")   # no path the app resolved
