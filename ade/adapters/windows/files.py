"""The third host's files: a checkout listed and read.

Paths come in the app's one written form, `C:/a/b`, and leave in it (`model.path_form`). The system's calls take both
slashes; a path longer than they take is given with the mark that lifts their limit.

- **What is never looked at.** A path on another computer (`//server/share/…`) or a device (`//./…`): merely asking the
  disk about it makes this machine sign in there, with the person's own name. A link that leads to one is listed as
  leading outside and is not followed. A name the system keeps for a device, a stream (`a.txt:x`) or a name that ends in
  a dot or a space is no file of a checkout (https://docs.python.org/3.14/library/os.path.html#os.path.isreserved).
- **Nobody else is stopped.** A file opened in the ordinary way cannot be renamed or removed by another program while it
  is open, and this app reads a file right after a session wrote it. So it is opened with every way of sharing
  (https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files): a session's next write, git and
  an editor go on.
- **A long path** carries the mark that lifts the system's limit (`_whole`). A listing counts four characters more: it
  adds `\\*.*` to its folder (CPython, `Modules/posixmodule.c`, `_listdir_windows_no_opendir`).
- **A junction is a link** (a folder that is another folder, which the system makes without asking an administrator),
  and a drive can be a folder of another computer: the person gave it its letter, and it keeps it.
- **A folder kept in the cloud is an ordinary one**, and OneDrive keeps many a person's Documents and Desktop. A file
  there may be a name and a size, its text fetched when it is read
  (https://learn.microsoft.com/en-us/windows/win32/cfapi/build-a-cloud-file-sync-engine, «Placeholder files»). To list
  it, to look at it or to follow its path fetches nothing; `away` tells it from one whose text is here. One that cannot
  be fetched, without a network for example, is an error in words: the descriptor's own says «invalid argument».
- **A mark of the kind a link has may be no link's**: such folders carry one, which the system hides from most programs
  (the same page, «Compatibility with applications that use reparse points»), and so do those of other file systems,
  which it shows. It names no other place, the system opens it by itself, and Python raises `ValueError` when it is
  read as a link (`Modules/posixmodule.c`, `os_readlink_impl`).
"""
from __future__ import annotations

import asyncio                                                               # reads off the loop
import errno                                                                 # a folder asked for as a file; a refusal
import ntpath                                                                # its names, one case, on every host
import os                                                                    # scandir, fstat, realpath
import stat                                                                  # a regular file?

from ade.adapters.fs_reader import BinaryFile, FsReader, _decoded, _kind     # the first host's reader; its rules
from ade.adapters.refusal import refused                                     # what is not read, in one sentence
from ade.adapters.windows import winapi                                      # the opening, shared with everybody
from ade.model.path_form import WINDOWS, extended, folded, inner, is_network, native  # a path's written forms
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds

HOPS = 40                                                                    # links followed one after the other
LISTED, NAMED = len("\\*.*"), 256                                            # what a listing adds; a slash and a name
# «The file […] is not fully present locally», «The data of a file is not available immediately»
# (https://learn.microsoft.com/en-us/windows/win32/fileio/file-attribute-constants)
AWAY = 0x00400000 | stat.FILE_ATTRIBUTE_OFFLINE                              # its text comes when it is read
ELSEWHERE = refused("a path on another computer")                            # said of one, and of a device
ONLINE = "it is kept online, and could not be fetched"                       # said when its text does not come


class WinFsReader(FsReader):
    """The disk, read-only."""

    async def list_dir(self, path: str, root: str) -> list[DirEntry]:
        """As the first host's; a junction is a link, and one that leads to another computer is outside."""
        return await asyncio.to_thread(_list, _here(path), root)             # off the loop

    async def list_folders(self, path: str) -> list[str]:
        """As the first host's, of a folder of this computer; a link that leads to another one does not count."""
        return await asyncio.to_thread(_folders, _here(path))                # off the loop

    async def folders_holding(self, folder: str, path: str, most: int) -> list[tuple[str, str]] | None:
        """As the first host's, of a folder of this computer, never through a link to another one; where each leads is
        in the app's form."""
        there = _here(folder, NAMED + 1 + len(path))                         # a name of it, a slash, the path
        return await asyncio.to_thread(_holding, there, native(path, WINDOWS), most)  # off the loop

    async def read_text(self, path: str, max_bytes: int) -> tuple[str, bool]:
        """As the first host's; a name the system keeps for something else raises `BinaryFile`."""
        return await asyncio.to_thread(_text, _here(path), max_bytes)        # off the loop

    async def read_bytes(self, path: str, max_bytes: int) -> tuple[bytes, bool]:
        """As the first host's, by `read_text`'s own read."""
        return await asyncio.to_thread(_read, _here(path), max_bytes)        # off the loop

    async def away(self, path: str) -> bool:
        """As the system marks the file, which is asked of its name: nothing of it is fetched for that."""
        return await asyncio.to_thread(_away, _here(path))                   # off the loop

    async def resolve(self, path: str) -> str:
        """As the first host's, spelled as the disk spells it, in the app's form: `spelled` has nothing to add."""
        return await asyncio.to_thread(_followed, _here(path))               # off the loop

    async def kind_of(self, path: str) -> str | None:
        """As the first host's; a junction is a link."""
        return await asyncio.to_thread(_kind, _here(path))                   # off the loop

    async def resolve_shared(self, path: str) -> str:
        """`resolve`: a device, the one place there that is each program's own, is refused by it."""
        return await self.resolve(path)                                      # the same for every program

    async def program_of(self, pid: int, root: str = "/proc") -> str | None:
        """None, with nothing asked: a program's path says no version there (`model.behind` reads one from it)."""
        return None                                                          # nothing to show


def _here(path: str, room: int = LISTED) -> str:
    """`path` as the disk is asked about it and about what is put after it, at most `room` characters, when that reaches
    no other computer and no device; else `OSError`, and nothing was asked."""
    if _elsewhere(path):                                                     # by its text alone
        raise OSError(errno.EACCES, ELSEWHERE, path)                         # said in the page
    return _whole(path, room)                                                # however long it is


def _whole(path: str, room: int = LISTED) -> str:
    """`path`, in any of its forms, with the mark of a long one when it needs it with `room` characters more; else as
    given."""
    plain = inner(path, WINDOWS)                                             # one form
    there = extended(plain, WINDOWS, room)                                   # as the system takes it
    return path if there == native(plain, WINDOWS) else there                # changed only by the mark


def _elsewhere(path: str) -> bool:
    """Whether the text `path`, in any of its forms, begins as another computer's or a device's."""
    return is_network(inner(path, WINDOWS), WINDOWS)                         # two slashes, a long path's mark aside


def _turned(path: str) -> str:
    """A path the system gave, in the app's form."""
    return inner(path, WINDOWS)                                              # `C:/a/b`, the drive's letter a capital


def _followed(path: str) -> str:
    """`path` with every link followed, spelled as the disk has it. Raises `OSError` when it does not exist, and when a
    link on the way leads to another computer."""
    if _leads(path):                                                         # nothing out there was asked
        raise OSError(errno.EACCES, ELSEWHERE, path)                         # never followed
    return _turned(_lettered(os.path.realpath(path, strict=True), os.path.splitdrive(path)[0]))  # the system's answer


def _lettered(real: str, drive: str) -> str:
    """`real` under `drive` (`Z:`) when the system names it by the other computer's folder that drive is; else as it
    is."""
    if not drive or not _elsewhere(real):                                    # a place of this computer
        return real                                                          # as the system says it
    base = os.path.realpath(drive + os.sep).rstrip(os.sep)                   # that folder
    return drive + real[len(base):] if _inside(_known(real), _known(base)) else real  # refused when it is asked for


def _leads(path: str, hops: int = HOPS) -> bool:
    """Whether following `path` reaches another computer or a device. From the drive down, so that no name is asked
    about before the folders above it are known to be here; a link is read, never followed, and what it says is looked
    at in its place. A ring of links counts as leading away."""
    if _elsewhere(path) or hops == 0:                                        # by its text, or no end to it
        return True                                                          # not followed
    chain = [path]                                                           # the path and each folder above it
    while (above := os.path.dirname(chain[-1])) != chain[-1]:                # up to the drive
        chain.append(above)                                                  # one up
    for folder in reversed(chain):                                           # the drive first
        try:
            said = os.readlink(folder)                                       # the link's own text
        except (OSError, ValueError):                                        # no link, or nothing there; or a mark that
            continue                                                         # is no link's: one down
        rest = path[len(folder):].lstrip("/\\")                              # what stands under it
        there = os.path.join(os.path.dirname(folder), said, *([rest] if rest else []))  # where it says
        return _leads(there if _elsewhere(there) else _whole(os.path.normpath(there)), hops - 1)  # in its place
    return False                                                             # every name is here


def _list(path: str, root: str) -> list[DirEntry]:
    """The listing itself, in a worker thread: a link is not followed, only resolved to tell `outside`."""
    real_root = _known(os.path.realpath(root))                               # the checkout, links resolved
    entries = []                                                             # one per name
    with os.scandir(path) as names:                                          # closed whatever happens
        for entry in names:                                                  # unsorted, uncapped
            if entry.is_symlink() or entry.is_junction():                    # listed, never followed
                outside = _leads(entry.path) or not _inside(_known(os.path.realpath(entry.path)), real_root)
                entries.append(DirEntry(entry.name, LINK, outside=outside))  # where it leads (it may not exist)
            else:                                                            # a folder or anything else
                entries.append(DirEntry(entry.name, DIR if entry.is_dir(follow_symlinks=False) else FILE))
    return entries                                                           # as the disk gave them


def _a_folder(entry: os.DirEntry) -> bool:
    """Whether a name is a folder, or a link that leads to one on this computer; one that cannot be read is none."""
    try:
        led = (entry.is_symlink() or entry.is_junction()) and _leads(entry.path)  # its text, before it is followed
        return not led and entry.is_dir(follow_symlinks=True)                # as the first host's
    except OSError:                                                          # a ring of links, refused
        return False                                                         # one bad name never fails the look


def _folders(path: str) -> list[str]:
    """The folders' names directly under `path`, in a worker thread. Nothing is opened."""
    with os.scandir(path) as names:                                          # closed whatever happens
        return [entry.name for entry in names if _a_folder(entry)]           # unsorted, uncapped


def _holding(folder: str, path: str, most: int) -> list[tuple[str, str]] | None:
    """The look itself, in a worker thread, as the first host's: the folders of `folder` but the dot names, None past
    `most`; then, in name order, each under which `path` is there, with where it leads."""
    names = []                                                               # the folders looked in
    with os.scandir(folder) as entries:                                      # raises as the disk does
        for entry in entries:                                                # unsorted
            if not entry.name.startswith(".") and _a_folder(entry):          # one to look in
                names.append(entry.name)                                     # kept
            if len(names) > most:                                            # past the cap
                return None                                                  # too many: the scan stops here
    found = []                                                               # (name, where `<name>/<path>` leads)
    for name in sorted(names):                                               # in name order
        try:
            found.append((name, _followed(os.path.join(folder, name, path))))  # links followed, on this computer
        except OSError:                                                      # not there, or it leads away
            continue                                                         # not a holder
    return found                                                             # nothing opened, nothing below listed


def _known(path: str) -> str:
    """A path as two spellings of it compare: one slash, one case, none at the end."""
    return folded(inner(path, WINDOWS), WINDOWS).rstrip("/")                 # `C:/A/B`


def _inside(path: str, root: str) -> bool:
    """True when the resolved `path` is `root` or lies under it, both as `_known` gives them."""
    return path == root or path.startswith(root + "/")                       # by whole path segments


def _read(path: str, max_bytes: int) -> tuple[bytes, bool]:
    """The read itself, in a worker thread. The name is looked at first, then the OPEN file: a folder raises
    `IsADirectoryError`, anything but a regular file `BinaryFile`. One byte past the bound tells whether it was cut."""
    if ntpath.isreserved(path):                                              # a device, a stream, a name with a tail
        raise BinaryFile(f"{path}: not a regular file")                      # named, not drawn, never opened
    if os.path.isdir(path):                                                  # the system would say «access denied»
        raise IsADirectoryError(errno.EISDIR, "Is a directory", path)        # as on the first host
    with os.fdopen(_opened(path), "rb") as handle:                           # buffered: a short read cuts nothing
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):              # what was opened, not what was looked at
            raise BinaryFile(f"{path}: not a regular file")                  # named, not drawn
        try:
            data = handle.read(max_bytes + 1)                                # bounded; fetched now when it is away
        except OSError:                                                      # whatever the descriptor makes of it
            if _away(path):                                                  # it did not come
                raise OSError(errno.EIO, ONLINE, path) from None             # said in words
            raise                                                            # another reason, as it is
    return data[:max_bytes], len(data) > max_bytes                           # the bytes; whether more was there


def _marks(path: str) -> int:
    """The system's marks of `path` (`FILE_ATTRIBUTE_…`), links followed."""
    return os.stat(path).st_file_attributes                                  # of its name: no text is read


def _away(path: str) -> bool:
    """Whether the text of `path` is not on this disk; one that is not there has none to fetch."""
    try:
        return bool(_marks(path) & AWAY)                                     # as whoever keeps it marked it
    except OSError:                                                          # gone, or refused
        return False                                                         # its reader says so


def _text(path: str, max_bytes: int) -> tuple[str, bool]:
    """The same read, as text: in the same worker thread."""
    data, cut = _read(path, max_bytes)                                       # its bytes
    return _decoded(path, data, cut), cut                                    # the text, and whether it was cut


def _opened(path: str) -> int:
    """A descriptor that reads `path` and lets every other program read, write, rename and remove it meanwhile; no child
    inherits it."""
    handle = winapi.CreateFileW(path, winapi.GENERIC_READ, winapi.SHARE_ALL, None, winapi.OPEN_EXISTING, 0, None)
    try:
        import msvcrt                                                        # here: only that system has it
        return msvcrt.open_osfhandle(handle, os.O_RDONLY | getattr(os, "O_BINARY", 0))  # it owns the handle from here
    except BaseException:                                                    # no descriptor left
        winapi.CloseHandle(handle)                                           # given back
        raise                                                                # as raised
