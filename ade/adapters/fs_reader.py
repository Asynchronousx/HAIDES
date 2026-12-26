"""Listing and reading a checkout: the disk's outside calls for the tree, the diff and the file pane. Reads only.
Beside them, one link read for the session list: the program a process runs (`program_of`).

Confinement is the caller's rule: it resolves a path here, then asks `model.paths.is_inside`. The disk is
read in a worker thread, so a large folder or file never stalls the loop. The caps of `model.settings` are the
caller's: `list_dir` is uncapped (the model counts what its cap leaves out), `read_text` and `read_bytes` read at most
the `max_bytes` they are given.
"""
from __future__ import annotations

import asyncio                                                               # reads off the loop
import codecs                                                                # a decode that keeps a cut character back
import errno                                                                 # a folder asked for as a file
import os                                                                    # scandir, stat, realpath
import stat                                                                  # a regular file?

from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds


HOPS = 40                                                                    # links followed one after the other
SHIFTING = ("/proc", "/dev")                                                 # each process sees its own there


class BinaryFile(ValueError):
    """A file that is not text: named, not drawn."""


class Shifting(PermissionError):
    """A path that is another place for each process: what is read there is not what another program reads."""


def _inside(path: str, root: str) -> bool:
    """True when the absolute, resolved `path` is `root` or lies under it."""
    return path == root or path.startswith(root.rstrip("/") + "/")           # by whole path segments


def _decoded(path: str, data: bytes, cut: bool) -> str:
    """The text of `data` (UTF-8, no NUL); when `cut`, a character split by the cut is left out, not guessed.
    Raises `BinaryFile` naming the file otherwise."""
    if b"\0" in data:                                                        # binary
        raise BinaryFile(f"{path}: not text")                                # named, not drawn
    try:
        return codecs.getincrementaldecoder("utf-8")().decode(data, final=not cut)  # strict
    except UnicodeDecodeError as error:                                      # another encoding, or binary
        raise BinaryFile(f"{path}: not UTF-8 text") from error               # named, not drawn


def _list(path: str, root: str) -> list[DirEntry]:
    """The listing itself, in a worker thread: links are not followed, only resolved to tell `outside`."""
    real_root = os.path.realpath(root)                                       # the checkout, links resolved
    entries = []                                                             # one per name
    with os.scandir(path) as names:                                          # closed whatever happens
        for entry in names:                                                  # unsorted, uncapped
            if entry.is_symlink():                                           # listed, never followed
                target = os.path.realpath(entry.path)                        # where it leads (it may not exist)
                entries.append(DirEntry(entry.name, LINK, outside=not _inside(target, real_root)))
            else:                                                            # a folder or anything else
                entries.append(DirEntry(entry.name, DIR if entry.is_dir(follow_symlinks=False) else FILE))
    return entries                                                           # as the disk gave them


def _folders(path: str) -> list[str]:
    """The folders' names directly under `path`, in a worker thread: a link counts when it leads to a folder; a
    file, a link to a file and a broken link do not. Nothing is opened."""
    with os.scandir(path) as names:                                          # closed whatever happens
        return [entry.name for entry in names if entry.is_dir(follow_symlinks=True)]  # unsorted, uncapped


def _a_folder(entry: os.DirEntry) -> bool:
    """True when the entry is a folder or a link that leads to one; an entry that cannot be read (a loop of links,
    refused) is no folder, so one bad entry never fails the whole look."""
    try:
        return entry.is_dir(follow_symlinks=True)                            # a link followed, as `list_folders`
    except OSError:                                                          # a loop, refused
        return False                                                         # skipped


def _holding(folder: str, path: str, most: int) -> list[tuple[str, str]] | None:
    """The look itself, in a worker thread: one scan of `folder` for its folders (dot names skipped), None at the
    folder past `most`; then, in name order, each folder under which `path` exists, with where it leads."""
    names = []                                                               # the folders looked in
    with os.scandir(folder) as entries:                                      # raises as the disk does
        for entry in entries:                                                # unsorted
            if entry.name.startswith(".") or not _a_folder(entry):           # a dot name, or no folder
                continue                                                     # not looked in
            names.append(entry.name)                                         # one more folder
            if len(names) > most:                                            # past the cap
                return None                                                  # too many: the scan stops here
    found = []                                                               # (name, where `<name>/<path>` leads)
    for name in sorted(names):                                               # in name order
        try:
            found.append((name, os.path.realpath(os.path.join(folder, name, path), strict=True)))  # links followed
        except OSError:                                                      # not there, a loop, a file as a folder
            continue                                                         # not a holder
    return found                                                             # nothing opened, nothing below listed


def _read(path: str, max_bytes: int) -> tuple[bytes, bool]:
    """The read itself, in a worker thread: one open that never waits (`O_NONBLOCK`: a pipe nobody writes to opens at
    once), then the OPEN file is looked at, so that nothing swapped in after a look is read: a folder raises
    `IsADirectoryError`, anything but a regular file `BinaryFile` (a device is thus opened once before it is
    refused, as `default_app` does). Then read from the same descriptor, one byte past the bound to tell whether the
    file was cut; the descriptor is closed on every path."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)                          # links followed; never waits
    try:
        mode = os.fstat(fd).st_mode                                          # what was opened, not what was looked at
        if stat.S_ISDIR(mode):                                               # a folder is no text
            raise IsADirectoryError(errno.EISDIR, "Is a directory", path)    # as `open` would say
        if not stat.S_ISREG(mode):                                           # a pipe or a device would block or stream
            raise BinaryFile(f"{path}: not a regular file")                  # named, not drawn
        handle = os.fdopen(fd, "rb")                                         # buffered: a short read never cuts the text
    except BaseException:                                                    # refused, or the wrap failed
        os.close(fd)                                                         # closed before the error goes on
        raise                                                                # as raised
    with handle:                                                             # closes the descriptor with it
        data = handle.read(max_bytes + 1)                                    # bounded
    return data[:max_bytes], len(data) > max_bytes                           # the bytes; whether more was there


def _text(path: str, max_bytes: int) -> tuple[str, bool]:
    """The same read, as text: in the same worker thread."""
    data, cut = _read(path, max_bytes)                                       # its bytes
    return _decoded(path, data, cut), cut                                    # the text, and whether it was cut


def _kind(path: str) -> str | None:
    """What the name itself is, in a worker thread: nothing is followed, nothing is opened."""
    if os.path.islink(path) or os.path.isjunction(path):                     # the third host's junction leads away too
        return LINK                                                          # wherever it leads, there or not
    try:
        return DIR if stat.S_ISDIR(os.lstat(path).st_mode) else FILE         # a pipe or a device counts as a file
    except (FileNotFoundError, NotADirectoryError):                          # nothing there
        return None                                                          # said, not raised


def _shifting(path: str) -> bool:
    """Whether the absolute `path` lies where each process sees its own (`/proc/self`, `/dev/fd`), in any case."""
    return any(_inside(path.lower(), base) for base in SHIFTING)             # the second host's disk minds no case


def _shared(path: str) -> str:
    """The absolute `path` with every link followed, in a worker thread, one name after the other as the system goes:
    `Shifting` as soon as a name on the way lies where each process sees its own."""
    done, left, hops = "/", path.split("/")[::-1], 0                         # known so far; the names to go, last first
    while left:                                                              # the next name
        name = left.pop()                                                    # as written
        if name in ("", ".", ".."):                                          # none, or one up from where the links led
            done = os.path.dirname(done) if name == ".." else done           # the root is its own parent
            continue                                                         # the next one
        here = os.path.join(done, name)                                      # one down
        if _shifting(here):                                                  # what follows would be this process's
            raise Shifting(errno.EACCES, "another place for each process", path)  # nothing there was asked
        try:
            said = os.readlink(here)                                         # a link's own text
        except OSError as error:                                             # no link; or nothing there, or refused
            if error.errno != errno.EINVAL:                                  # nothing to go through
                raise                                                        # as the disk says it
            done = here                                                      # a file or a folder
            continue                                                         # the next one
        if (hops := hops + 1) > HOPS:                                        # a ring of links
            raise OSError(errno.ELOOP, "Too many levels of symbolic links", path)  # as the system
        done = "/" if said.startswith("/") else done                         # from the top, or from its folder
        left += said.split("/")[::-1]                                        # its names before the rest
    return done                                                              # the same for every process


def _program(link: str) -> str | None:
    """The link's target as written, in a worker thread; None for any `OSError` (gone, refused, not a link)."""
    try:
        return os.readlink(link)                                             # as written: never resolved further
    except OSError:                                                          # no such process, refused, no `/proc`
        return None                                                          # what cannot be read says nothing


class FsReader:
    """The disk, read-only."""

    async def list_dir(self, path: str, root: str) -> list[DirEntry]:
        """The names of one directory with their kinds, unsorted and uncapped; a link is listed, never followed,
        and `outside` is True when its target does not resolve inside `root`."""
        return await asyncio.to_thread(_list, path, root)                    # off the loop

    async def list_folders(self, path: str) -> list[str]:
        """The names of the directories directly under `path` (a link that leads to a directory counts), unsorted
        and uncapped, read off the loop; names only, no file named, nothing opened (for the new-session
        panel's folder list). Raises `OSError` as the disk does (gone, not a folder, refused)."""
        return await asyncio.to_thread(_folders, path)                       # off the loop

    async def folders_holding(self, folder: str, path: str, most: int) -> list[tuple[str, str]] | None:
        """Which folders directly under `folder` hold `path` (relative), in ONE worker thread: one scan of `folder`
        (a name that starts with a dot skipped, a link to a folder counted); past `most` folders the scan stops and
        the answer is None. Otherwise `(name, real path)`, in name order, for each folder under which `<name>/<path>`
        exists, links followed (the real path is where it leads). Nothing is opened and nothing below is listed; an
        entry that cannot be read is skipped. Raises `OSError` as the disk does for `folder` itself."""
        return await asyncio.to_thread(_holding, folder, path, most)         # off the loop

    async def read_text(self, path: str, max_bytes: int) -> tuple[str, bool]:
        """The file's text up to `max_bytes`, and whether it was cut. Raises `BinaryFile` for a file that is not
        text and `OSError` for one that cannot be read."""
        return await asyncio.to_thread(_text, path, max_bytes)               # off the loop

    async def read_bytes(self, path: str, max_bytes: int) -> tuple[bytes, bool]:
        """The file's bytes up to `max_bytes`, and whether it was cut: `read_text`'s read, for a file that is not text.
        Raises `BinaryFile` for anything but a regular file and `OSError` for one that cannot be read."""
        return await asyncio.to_thread(_read, path, max_bytes)               # off the loop

    async def away(self, path: str) -> bool:
        """Whether the file's text is somewhere else and would be fetched to be read, as that of a file kept in the
        cloud may be. The app fetches what a person opens, never what it looks at by itself. False here, with nothing
        asked: this system does not say it of a file."""
        return False                                                         # what is on the disk is all there is

    async def kind_of(self, path: str) -> str | None:
        """What the name `path` itself is, `DIR`, `FILE` or `LINK`, never followed; None when nothing is there."""
        return await asyncio.to_thread(_kind, path)                          # off the loop

    async def resolve(self, path: str) -> str:
        """The absolute path after following every link, for the confinement check. Raises `OSError` when it does
        not exist."""
        return await asyncio.to_thread(os.path.realpath, path, strict=True)  # a loop of links raises too

    async def resolve_shared(self, path: str) -> str:
        """`resolve`, for a path that another program will follow by itself: `Shifting` when a step of the way, as
        written or in a link, lies in `/proc` or `/dev`, where each process sees its own files."""
        return await asyncio.to_thread(_shared, path)                        # off the loop

    async def spelled(self, path: str) -> str:
        """`path`, a folder whose links were followed, letter for letter as the disk has it, which is how git says it. It
        is so here, and nothing is asked: a name on this system's disks has one spelling."""
        return path                                                          # the only one

    async def program_of(self, pid: int, root: str = "/proc") -> str | None:
        """The program process `pid` runs: the link `<root>/<pid>/exe` as written (` (deleted)` at its end when the
        file was removed since), read off the loop; None when it cannot be read (no such process, another user's, a
        host with no `/proc`). Nothing is opened and nothing is run."""
        return await asyncio.to_thread(_program, os.path.join(root, str(pid), "exe"))  # off the loop
