"""A checkout in memory: files, folders and links under absolute made-up paths; nothing touches the disk. Links
resolve segment by segment as `os.path.realpath` does, and the real reader's own rules decide what is text and what
lies outside the root, so the fake cannot drift from it."""
from __future__ import annotations

import errno                                                                 # the system's error numbers
import posixpath                                                             # path arithmetic only

from ade.adapters.fs_reader import FsReader, Shifting, _decoded, _inside, _shifting  # the adapter; its rules
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds

_MAX_HOPS = 40                                                               # links followed before «too many levels»


class FakeFsReader:
    """`files`, `dirs` and `links` (path → target as written) are the whole disk; `root` is the checkout; `programs`
    (pid → program) is what `program_of` reads, empty until a test or a scene fills it."""
    ADAPTER = FsReader                                                       # checked against it

    def __init__(self, root: str):
        """An empty checkout at `root` (its parent folders exist)."""
        self.root = posixpath.normpath(root)                                 # absolute
        self.files: dict[str, bytes] = {}                                    # path → content
        self.dirs: set[str] = set()                                          # every folder
        self.links: dict[str, str] = {}                                      # path → target, as written
        self.programs: dict[int, str] = {}                                   # pid → its program, as its link writes it
        self.elsewhere: set[str] = set()                                     # files whose text comes when it is read
        self.fetched: list[str] = []                                         # each of them that was read, in order
        self._folder(self.root)                                              # the checkout and its parents

    def add_file(self, path: str, data: bytes | str = b"") -> str:
        """A file at `path` (relative to the root, or absolute), its folders created; its absolute path."""
        full = self._abs(path)                                               # where it goes
        self._folder(posixpath.dirname(full))                                # its folders
        self.files[full] = data.encode("utf-8") if isinstance(data, str) else bytes(data)  # as on disk
        return full                                                          # for the test

    def add_dir(self, path: str) -> str:
        """A folder at `path`; its absolute path."""
        full = self._abs(path)                                               # where it goes
        self._folder(full)                                                   # it and its parents
        return full                                                          # for the test

    def add_link(self, path: str, target: str) -> str:
        """A link at `path` to `target` (absolute, or relative to the link's folder, as `ln -s` writes it)."""
        full = self._abs(path)                                               # where it goes
        self._folder(posixpath.dirname(full))                                # its folder
        self.links[full] = target                                            # as written
        return full                                                          # for the test

    def add_checkout(self, top: str, settings: str = "", git_dir: str = ".git") -> str:
        """A repository at `top`, as much of it as is looked at without git: a branch, objects, refs, its settings. In
        `<top>/.git`, or in `git_dir`, which the file `.git` then names. The git directory's path."""
        there = posixpath.join(top, git_dir)                                 # beside the files, or elsewhere
        self.add_file(f"{there}/HEAD", "ref: refs/heads/main\n")             # a branch
        self.add_dir(f"{there}/objects"), self.add_dir(f"{there}/refs")      # the two that make it one
        self.add_file(f"{there}/config", settings)                           # what it says
        if git_dir != ".git":                                                # kept elsewhere
            self.add_file(f"{top}/.git", f"gitdir: {git_dir}\n")             # where
        return there                                                         # for a worktree of it

    def add_worktree(self, top: str, common: str, name: str = "side") -> str:
        """A linked worktree at `top` of the repository whose git directory is `common`, as `git worktree add` makes it:
        each names the other. Its own git directory's path."""
        own = f"{common}/worktrees/{name}"                                   # in the repository's
        self.add_file(f"{own}/HEAD", "ref: refs/heads/side\n")               # its own branch
        self.add_file(f"{own}/commondir", "../..\n")                         # the rest is the repository's
        self.add_file(f"{own}/gitdir", f"{top}/.git\n")                      # whose it is
        self.add_file(f"{top}/.git", f"gitdir: {own}\n")                     # and where its own is
        return own                                                           # for the test

    async def list_dir(self, path: str, root: str) -> list[DirEntry]:
        """The names directly in `path`, a link listed (never followed) with `outside` as the real one sets it."""
        folder = self._real(path, strict=True)                               # a link to a folder lists the folder
        if folder not in self.dirs:                                          # a file
            raise NotADirectoryError(errno.ENOTDIR, "Not a directory", path)  # as `os.scandir` says
        real_root = self._real(root, strict=False)                           # the checkout, links resolved
        names = {p for p in (*self.files, *self.dirs, *self.links) if posixpath.dirname(p) == folder and p != folder}
        return [DirEntry(posixpath.basename(p), LINK, outside=not _inside(self._real(p, strict=False), real_root))
                if p in self.links else DirEntry(posixpath.basename(p), DIR if p in self.dirs else FILE)
                for p in names]                                              # unsorted, uncapped

    async def list_folders(self, path: str) -> list[str]:
        """The folders' names directly in `path`, a link counted when it leads to a folder."""
        folder = self._real(path, strict=True)                               # a link to a folder lists the folder
        if folder not in self.dirs:                                          # a file
            raise NotADirectoryError(errno.ENOTDIR, "Not a directory", path)  # as `os.scandir` says
        names = [p for p in (*self.files, *self.dirs, *self.links) if posixpath.dirname(p) == folder and p != folder]
        return [posixpath.basename(p) for p in names if self._leads_to_folder(p)]  # unsorted, uncapped

    async def folders_holding(self, folder: str, path: str, most: int) -> list[tuple[str, str]] | None:
        """The folders directly in `folder` (dot names skipped, a link to a folder counted; None past `most`) under
        which `path` exists, with where it leads, in name order, as the real one answers it."""
        real = self._real(folder, strict=True)                               # a link to a folder looks in the folder
        if real not in self.dirs:                                            # a file
            raise NotADirectoryError(errno.ENOTDIR, "Not a directory", folder)  # as `os.scandir` says
        inside = [p for p in (*self.files, *self.dirs, *self.links) if posixpath.dirname(p) == real and p != real]
        names = sorted(posixpath.basename(p) for p in inside                 # in name order
                       if not posixpath.basename(p).startswith(".") and self._leads_to_folder(p))  # folders only
        if len(names) > most:                                                # past the cap
            return None                                                      # too many
        found = []                                                           # (name, where it leads)
        for name in names:                                                   # each folder
            try:
                found.append((name, self._real(posixpath.join(folder, name, path), strict=True)))  # links followed
            except OSError:                                                  # not there, a loop
                continue                                                     # not a holder
        return found                                                         # as the real one

    def _leads_to_folder(self, path: str) -> bool:
        """True for a folder, or a link that resolves to one; a broken link is no folder."""
        try:
            return self._real(path, strict=True) in self.dirs                # followed, as `is_dir()` follows
        except OSError:                                                      # a link to nowhere, a loop
            return False                                                     # not a folder

    async def read_text(self, path: str, max_bytes: int) -> tuple[str, bool]:
        """The text up to `max_bytes` and whether it was cut, by the real reader's rule."""
        data, cut = self._bytes(path, max_bytes)                             # its bytes
        return _decoded(path, data, cut), cut                                # as text, or named

    async def read_bytes(self, path: str, max_bytes: int) -> tuple[bytes, bool]:
        """The bytes up to `max_bytes` and whether the file was cut."""
        return self._bytes(path, max_bytes)                                  # as on disk

    def _bytes(self, path: str, max_bytes: int) -> tuple[bytes, bool]:
        """One bounded read; a folder raises as the real one does."""
        real = self._real(path, strict=True)                                 # links followed
        if real in self.dirs:                                                # a folder holds no bytes
            raise IsADirectoryError(errno.EISDIR, "Is a directory", path)    # as the real one says
        if real in self.elsewhere:                                           # its text comes now
            self.elsewhere.remove(real), self.fetched.append(real)           # and stays
        return self.files[real][:max_bytes], len(self.files[real]) > max_bytes  # bounded

    async def away(self, path: str) -> bool:
        """Whether `path` is one of `elsewhere` (empty by default: no file is, as on the first host)."""
        return self._abs(path) in self.elsewhere                             # nothing is fetched for it

    async def kind_of(self, path: str) -> str | None:
        """What the name itself is, its folders' links followed, its own not; None when nothing is there. `<folder>/.` is
        the folder, and nothing for a file."""
        folder, name = posixpath.split(path)                                 # where it is, and what
        try:
            place = self._real(folder, strict=True)                          # its folder
        except OSError:                                                      # not even that
            return None                                                      # nothing
        if name == ".":                                                      # seen from inside
            return DIR if place in self.dirs else None                       # only a folder is
        place = self._down(place, name)                                      # the name in it
        return LINK if place in self.links else DIR if place in self.dirs else FILE if place in self.files else None

    async def resolve(self, path: str) -> str:
        """The path with every link followed; `FileNotFoundError` when it does not exist."""
        return self._real(path, strict=True)                                 # as `realpath(strict=True)`

    async def resolve_shared(self, path: str) -> str:
        """The same; `Shifting` when a step of the way lies where each process sees its own, by the real reader's rule."""
        return self._real(path, strict=True, shared=True)                    # nothing of that is in memory

    async def spelled(self, path: str) -> str:
        """`path` as it is: a name has one spelling here, as on the first host."""
        return path                                                          # nothing is asked

    async def program_of(self, pid: int, root: str = "/proc") -> str | None:
        """The program `programs` gives the pid (empty by default: no pid has one), or None; never the real `/proc`."""
        return self.programs.get(pid)                                        # from the table only

    def _abs(self, path: str) -> str:
        """`path` made absolute against the root."""
        return posixpath.normpath(posixpath.join(self.root, path))           # an absolute path stays

    def _folder(self, path: str) -> None:
        """`path` and every parent of it are folders."""
        while path not in self.dirs:                                         # up to one already known
            self.dirs.add(path)                                              # a folder
            if path == "/":                                                  # the top
                break                                                        # done
            path = posixpath.dirname(path)                                   # its parent

    def _down(self, folder: str, name: str) -> str:
        """Where `name` is in `folder`: letter for letter (a disk that finds names otherwise gives its own)."""
        return posixpath.join(folder, name)                                  # there or not

    def _real(self, path: str, strict: bool, hops: int = 0, shared: bool = False) -> str:
        """`os.path.realpath`: segment by segment, `..` after the links before it; with `strict`, the result
        must exist; with `shared`, no step may lie where each process sees its own."""
        current = "/"                                                        # from the top
        for part in path.split("/"):                                         # each segment as written
            if part in ("", "."):                                            # nothing to do
                continue                                                     # the next one
            if part == "..":                                                 # up from where the links led
                current = posixpath.dirname(current)                         # the parent
                continue                                                     # the next one
            current = self._down(current, part)                              # one step down
            if shared and _shifting(current):                                # not what another program would find
                raise Shifting(errno.EACCES, "another place for each process", path)  # as the real one says
            if current in self.links:                                        # a link: follow it
                if hops >= _MAX_HOPS:                                        # a loop of links
                    raise OSError(errno.ELOOP, "Too many levels of symbolic links", path)
                current = self._real(posixpath.join(posixpath.dirname(current), self.links[current]), False, hops + 1,
                                     shared)                                 # by the same rule
        if strict and current not in self.files and current not in self.dirs:  # nothing there
            raise FileNotFoundError(errno.ENOENT, "No such file or directory", path)
        return current                                                       # absolute
