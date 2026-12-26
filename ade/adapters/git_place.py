"""Which repository a folder belongs to, read from the disk alone: git is not run, so nothing that a repository says is
obeyed. `GitPlaces.holding` answers with the checkout's top, its git directory, the one it shares with other worktrees,
and the first thing there that is not known to be harmless; `GitPlaces.unmarked` says whether git would come to a
repository without a `.git` before that.

It looks as git looks (git 2.56.1, `setup.c`: `repo_discovery_find_dir`, `read_gitfile_raw`, `is_git_directory`,
`get_common_dir_noenv`; its manual, «gitrepository-layout»): from the folder upwards the first `.git`, a folder or a
file that says where the git directory is (`gitdir:`), and there the directory it shares (`commondir`). In three things
it looks less: a repository without a `.git` is passed over, as `adapters.git_reader` has git refuse it; a `.git` that
git would stop at with an error is no checkout; and it goes on where another file system begins, where git stops, which
only says which checkout a folder is shown under, for git is then asked in the top itself.

What is judged here has to be what git reads a moment later, in another process with another current folder. So nothing
that is looked at in a git directory may be a link (git makes none of them one), and no path that one of these files
names may lead through a place where each process sees its own (`FsReader.resolve_shared`): either one closes the folder,
and what lies behind it is not looked at.

Whether two paths are one folder is asked of the disk, never told from their texts: a home may be a link, the second
host reaches its usual places through links, and it and the third take a name in any case. So every path is followed and
then spelled as the disk has it (`FsReader.spelled`), which is how git says it too; then one folder is one text.

A path that one of these files names is judged as text before the disk is asked (`model.hostile_path`): on the third
host to look at another computer's folder is to connect to it. Nobody asked for these looks, so a file whose text would
have to be fetched first is one that cannot be read (`FsReader.away`). Every look is bounded: `LEVELS` folders up,
`NAMING_MAX` and `SETTINGS_MAX` bytes a file.
"""
from __future__ import annotations

import re                                                                    # what `HEAD` begins with
from dataclasses import dataclass                                            # what was found
from typing import Iterator                                                  # the folders on the way up

from ade.adapters.fs_reader import BinaryFile, FsReader, Shifting            # the disk; two of its refusals
from ade.model.git_settings import NotUnderstood, Setting, closes, flag, parse, said  # what the settings let git do
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import LINUX, WINDOWS, inner, is_absolute, is_placeless, join, split  # a path's written forms
from ade.model.paths import is_inside                                        # whole segments
from ade.model.tree import DIR, LINK                                         # what a name is

LEVELS = 64                                                                  # folders looked at upwards, at most
NAMING_MAX, SETTINGS_MAX = 8 * 1024, 256 * 1024                              # bytes: a file that names a path; settings
LIST_MARK = {WINDOWS: ";"}                                                   # what parts git's lists of folders, or `:`
ALTERNATES = "objects/info/alternates"                                       # names other repositories' objects
UNMARKED = "a repository with no .git"                                       # closes a folder: git's files lie in it
A_LINK = "{} is a link"                                                      # why a folder is closed: a name of git's
HEAD_READ = 255                                                              # bytes of a `HEAD` that git looks at
_HEAD = re.compile(rb"ref:[\t\n\r ]*refs/|[0-9a-fA-F]{40}")                  # a branch, or a commit; git's own spaces
_NAMES_IT = b"gitdir: "                                                      # what a `.git` that is a file begins with


class _Odd(Exception):
    """Something is there and is not to be followed, or cannot be read whole: its name is the message."""


class _Shut(Exception):
    """Something there closes the folder whatever the rest says, and the rest is not looked at. The message says what."""


@dataclass(frozen=True)
class Place:
    """A checkout as the disk shows it, every path with its links followed. Of one that a link closes only the top is
    known: its git directory is said to be its `.git`, and to name nobody back."""
    top: str                                                                 # the folder that holds the `.git`
    git_dir: str                                                             # its git directory
    common: str                                                              # the one it shares: its own, or another
    mutual: bool                                                             # the git directory names this top back
    bare: bool                                                               # its settings say that it has no files
    closes: str | None                                                       # what is not known to be harmless there


def _upwards(folder: str, host: str, levels: int = LEVELS) -> Iterator[str]:
    """`folder` and the ones above it, `levels` of them at most: the way git looks for a repository."""
    for _ in range(levels):                                                  # one after the other
        yield folder                                                         # this one
        folder, below = split(folder, host)[0], folder                       # one up
        if folder == below:                                                  # the root was the last
            return                                                           # nothing above it


class GitPlaces:
    """The disk, asked where a folder's repository is. Keeps nothing: every answer is of now."""

    def __init__(self, fs: FsReader):
        """`fs` is the host's own reader, so that what it refuses to look at is refused here too."""
        self._fs = fs                                                        # the one way to the disk

    async def holding(self, folder: str, host: str = LINUX, levels: int = LEVELS) -> Place | None:
        """The checkout that holds `folder` on `host`, looked for in `levels` folders upwards (one: `folder` itself is
        its top). None when there is none, when git would stop at an error on the way, for a folder that is gone, and
        for one inside a git directory (no files of a checkout are there)."""
        try:
            start = await self._fs.resolve(folder)                           # its links followed: so is each one above
            for top in _upwards(start, host, levels):                        # as git looks
                place = await self._at(top, host)                            # what its `.git` makes of it
                if place is not None:                                        # the first one counts
                    start = await self._fs.spelled(start)                    # as the place is
                    own = [base for base in (place.git_dir, place.common) if not is_inside(base, place.top, host)]  # one may
                    return None if any(is_inside(base, start, host) for base in own) else place  # hold its own worktrees;
                                                                             # else, as git: no work tree in a git directory
        except (OSError, _Odd):                                              # gone; or git would stop here
            pass                                                             # no checkout
        return None                                                          # none

    async def unmarked(self, folder: str, host: str = LINUX) -> bool:
        """Whether git, started in `folder` on `host`, may come to a repository with no `.git` before it comes to a checkout:
        there or in a folder above lie the files of a git directory, which any content of a checkout may be. A git before
        2.38 obeys it whatever it is told (its manual, `safe.bareRepository`)."""
        try:
            for top in _upwards(await self._fs.resolve(folder), host):       # as git looks: in each, for a `.git` first
                if await self._stops(top, host):                             # a checkout's top
                    return False                                             # git goes no further
                if await self._plain(top, host):                             # git's files in plain sight
                    return True                                              # it would take them
        except OSError:                                                      # gone
            pass                                                             # git will say so
        return False                                                         # none on the way

    async def _stops(self, top: str, host: str) -> bool:
        """Whether git goes no further than `top`, because of its `.git`. One that is a link or cannot be read says
        nothing for sure: no."""
        try:
            kind = await self._fs.kind_of(join(top, ".git", host=host))      # what git looks for first
            return kind is not None and await self._git_dir(top, kind, host) is not None  # one that git takes
        except (_Odd, _Shut):                                                # not to be followed here
            return False                                                     # further on, then

    async def _plain(self, top: str, host: str) -> bool:
        """Whether what makes a git directory lies in `top` itself, its own or another one's: told by the names alone,
        whatever each is."""
        async def there(name: str) -> bool:
            """Whether `top` has something of that name."""
            return await self._fs.kind_of(join(top, name, host=host)) is not None  # one look
        return await there("HEAD") and (await there("commondir") or await there("objects") and await there("refs"))

    async def _at(self, top: str, host: str) -> Place | None:
        """The checkout whose top is `top`, or None when its `.git` is not there or only has the name."""
        kind = await self._fs.kind_of(join(top, ".git", host=host))          # the one name, looked at once
        if kind is None:                                                     # none here
            return None                                                      # one up
        top = await self._fs.spelled(top)                                    # one folder, one text
        try:
            found = await self._git_dir(top, kind, host)                     # what its `.git` is or names
            return None if found is None else await self._place(top, *found, host)  # looked at whole
        except _Shut as shut:                                                # not looked at any further
            dot = join(top, ".git", host=host)                               # all that is known of it
            return Place(top, dot, dot, False, False, str(shut))             # nobody's, and closed

    async def _git_dir(self, top: str, kind: str, host: str) -> tuple[str, str] | None:
        """The git directory that `top`'s `.git` is or names (`kind`: a folder, a file, or a link, which closes), and the
        one it shares; None for a folder that only has the name: git looks further up then."""
        if kind == LINK:                                                     # as every other name of git's
            raise _Shut(A_LINK.format(".git"))                               # wherever it leads
        if kind == DIR:                                                      # the ordinary form: a folder
            return await self._whole(join(top, ".git", host=host), host)     # one that git takes, or only the name
        data = await self._bytes(top, ".git", NAMING_MAX, host)              # a file that says where it is
        there = None if not data.startswith(_NAMES_IT) else await self._followed(  # another file
            top, data[len(_NAMES_IT):].rstrip(b"\r\n"), host)                # from the folder that holds it
        found = None if there is None else await self._whole(there, host)    # where it says
        if found is None:                                                    # nothing to follow, or no git directory
            raise _Odd(".git")                                               # git stops
        return found                                                         # that one

    async def _whole(self, git_dir: str, host: str) -> tuple[str, str] | None:
        """`git_dir` with the directory it shares, when git takes it for a git directory: a `HEAD` that names a branch
        or a commit, and `objects` and `refs` in the shared one, which it can enter; else None."""
        head = await self._read(git_dir, "HEAD", NAMING_MAX, host)           # the first thing git looks at
        if head is None or not _HEAD.match(head[:HEAD_READ]):                # none, or something else
            return None                                                      # no git directory
        named = await self._read(git_dir, "commondir", NAMING_MAX, host)     # where a linked worktree's is
        common = git_dir if named is None else await self._followed(git_dir, named.rstrip(b"\r\n"), host)  # or its own
        if common is None:                                                   # it says a place that is not looked at
            raise _Odd("commondir")                                          # nor is the rest
        for name in ("objects", "refs"):                                     # the other two
            if await self._kind(common, name, host) is None or not await self._entered(common, name, host):
                return None                                                  # not there, or shut: no git directory
        return git_dir, common                                               # one

    async def _entered(self, git_dir: str, name: str, host: str) -> bool:
        """Whether this process can go into the folder `name` of `git_dir`: git asks it of both (`access`), and passes over
        a `.git` where it cannot. On the third host, where no such thing is asked, whatever is there will do for both."""
        try:
            return await self._fs.kind_of(join(git_dir, name, ".", host=host)) is not None  # seen from inside
        except OSError:                                                      # not let in
            return False                                                     # as git

    async def _place(self, top: str, git_dir: str, common: str, host: str) -> Place:
        """What was found, with the first reason not to have git asked there. In order: how the directories hang
        together, the settings, what else would lead git elsewhere."""
        linked = common != git_dir                                           # a worktree of its own
        formed = linked and split(git_dir, host)[0] == join(common, "worktrees", host=host)  # as git makes one
        settings, why = await self._settings(common, "config", host)         # the repository's
        own, why_own = await self._settings(git_dir, "config.worktree", host)  # this worktree's, whenever it is there
        obeyed = not linked or flag(said(settings, "extensions", "worktreeconfig")) is not False  # `setup.c`: which
        both = settings + own                                                # the later one counts
        way = said(both, "core", "worktree") if obeyed else None             # where it says that its files are
        home = way.value if way and await self._leads(git_dir, way.value, top, host) else None  # here, as a submodule's
        own_dir = not linked and git_dir == join(top, ".git", host=host)     # the ordinary form
        mutual = await self._names_back(top, git_dir, host) if formed else own_dir or (home is not None and not linked)
        for name, found in (("config", settings), ("config.worktree", own)):  # each file's first
            key = closes(found, obeyed, home)                                # not known to be harmless
            why = why or (f"{key} ({name})" if key else None)                # named with its file
        if linked and not formed:                                            # a directory shared in another way
            why = "commondir"                                                # not one that git makes
        elif not (mutual or is_inside(top, git_dir, host)):                  # elsewhere, and it does not say this top
            why = "a git directory outside the folder"                       # another folder's
        why = why or why_own or await self._elsewhere(top, git_dir, common, host)  # the first of all
        return Place(top, git_dir, common, mutual, obeyed and flag(said(both, "core", "bare")) is True, why)

    async def _settings(self, folder: str, name: str, host: str) -> tuple[tuple[Setting, ...], str | None]:
        """The settings in the file `name` of `folder`, none when it is not there; and why they cannot be judged."""
        try:
            data = await self._read(folder, name, SETTINGS_MAX, host)        # whole, or not at all
            return () if data is None else parse(data), None                 # as git reads them
        except _Shut as shut:                                                # a link: whose the folder is can be said
            return (), str(shut)                                             # all the same
        except NotUnderstood as error:                                       # a line that is not read for sure
            return (), f"{name}, {error}"                                    # which one
        except _Odd:                                                         # a pipe, a folder, refused, too long
            return (), f"{name} cannot be read"                              # by its name

    async def _elsewhere(self, top: str, git_dir: str, common: str, host: str) -> str | None:
        """What else would lead git to another place: an index that is a link, through which git writes, objects kept in
        another repository, the files of a git directory in the top itself, which git takes should it pass over the `.git`,
        and a path in which it would not see where to stop looking upwards (`GitReader.run_at`)."""
        await self._kind(git_dir, "index", host)                             # `git diff` writes it anew where it leads
        if await self._plain(top, host):                                     # a second repository beside the `.git`
            return UNMARKED                                                  # nobody keeps two in one folder
        if await self._kind(common, "objects/info", host) and await self._kind(common, ALTERNATES, host):  # borrowed
            return ALTERNATES                                                # whatever it says
        mark = LIST_MARK.get(host, ":")                                      # it parts two folders there
        return f"the {mark} in its path" if mark in split(top, host)[0] else None  # said, or nothing

    async def _names_back(self, top: str, git_dir: str, host: str) -> bool:
        """Whether a linked worktree's git directory says that it is `top`'s (its file `gitdir`, `worktree.c`)."""
        try:
            data = await self._read(git_dir, "gitdir", NAMING_MAX, host) or b""  # `/home/u/side/.git`
        except _Odd:                                                         # not to be read
            return False                                                     # it does not say so
        return await self._reaches(git_dir, data.rstrip().removesuffix(b"/.git"), top, host)  # the checkout it is of

    async def _leads(self, git_dir: str, way: str | None, top: str, host: str) -> bool:
        """Whether `core.worktree` says `top` as git writes it in a submodule's settings: by a relative path."""
        if way is None or is_absolute(way, host):                            # nothing; or as only a person writes it
            return False                                                     # judged like any other setting
        return await self._reaches(git_dir, way.encode("utf-8", "surrogateescape"), top, host)  # from the git directory

    async def _reaches(self, folder: str, named: bytes, top: str, host: str) -> bool:
        """Whether the path `named` in a file of `folder` is `top`, however it is written: the disk is asked."""
        try:
            return await self._followed(folder, named, host) == top          # both as the disk spells them
        except OSError:                                                      # refused, or a ring of links
            return False                                                     # not known to be

    async def _kind(self, folder: str, name: str, host: str) -> str | None:
        """What `name` is in `folder`, whose links are followed already: a file, a folder, or None when it is not there.
        `_Shut` for a link: git would follow it by itself, and may arrive elsewhere."""
        kind = await self._fs.kind_of(join(folder, name, host=host))         # the name itself, nothing opened
        if kind == LINK:                                                     # git makes none of these a link
            raise _Shut(A_LINK.format(name))                                 # wherever it leads
        return kind                                                          # as the disk says

    async def _read(self, folder: str, name: str, most: int, host: str) -> bytes | None:
        """The file `name` of a git directory; None when it is not there, `_Shut` for a link, else as `_bytes`."""
        there = await self._kind(folder, name, host)                         # the name itself, first
        return None if there is None else await self._bytes(folder, name, most, host)  # said by the caller, or read

    async def _bytes(self, folder: str, name: str, most: int, host: str) -> bytes:
        """What the file `name` of `folder` says. `_Odd` when it cannot be read whole: a folder, a pipe, more than `most`
        bytes, refused by the disk, gone since, or a text that would be fetched from the cloud."""
        path = join(folder, name, host=host)                                 # no link on the way to it
        try:
            away = await self._fs.away(path)                                 # its text is not on this disk
            data, cut = (b"", True) if away else await self._fs.read_bytes(path, most)  # nobody asked for that; bounded
        except (OSError, BinaryFile) as error:                               # there, and not a file to read
            raise _Odd(name) from error                                      # by its name
        if cut:                                                              # not whole
            raise _Odd(name)                                                 # never judged by a part
        return data                                                          # all of it

    async def _followed(self, folder: str, named: bytes, host: str) -> str | None:
        """Where the path `named` in a file of `folder` leads, its links followed; None for one that names nothing, and
        for one that is not looked up: a text that `barred` refuses, and one from the third host's current drive.
        `_Shut` for one that git, by itself, may follow to another place."""
        path = named.decode("utf-8", "surrogateescape")                      # as the disk names files
        drive = host == WINDOWS and path[:1] in ("/", "\\") and path[1:2] not in ("/", "\\")  # `/c/a`: not Git Bash's
        full = join(folder, inner(path, host), host=host)                    # from there, or absolute
        if not path or "\0" in path or drive or is_placeless(full, host) or barred(full, host, near=folder):  # as text
            return None                                                      # the disk is not asked
        try:
            return await self._fs.spelled(await self._fs.resolve_shared(full))  # refused when a link leads away
        except Shifting:                                                     # through `/proc` or `/dev`
            raise _Shut("a path that is another one for each program") from None  # it is not looked at
        except (FileNotFoundError, NotADirectoryError):                      # nothing there
            return None                                                      # nothing to follow
