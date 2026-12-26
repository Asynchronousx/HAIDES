"""Lazy listing and live updates of the session's folder; a file's text for the file pane.

Listed one level at a time; fed by the watcher of `usecases.changes`; nothing is edited.

The tree is the folder the session was started in, its `cwd`, also when that folder lies below its
checkout's top: listings are keyed by paths relative to that folder (`ls` takes them), nothing above it is listed,
and each node also carries its path relative to the checkout (`checkout_path`), the one `open-file`, `file` and
`file-diff` take. The marks, the branch and its ahead count come from the Diff tab's own
status line (`changes.status`), read again at each batch, and are rebased onto the session's folder.
"""
from __future__ import annotations

import asyncio                                                               # the colours, in a worker thread
import posixpath                                                             # paths inside the checkout
from typing import Callable, Sequence                                        # the worktree switch's facts; a batch

from ade.adapters.fs_reader import FsReader                                  # listing and reading
from ade.adapters.git_reader import EXECUTABLE                               # the kind of a git problem (guard: its literal)
from ade.adapters.highlighter import Highlighter                             # the five syntax classes
from ade.adapters.log import Log                                             # events
from dataclasses import replace                                              # an entry rebased

from ade.model.changes import FileEntry, Status                              # what the status call reported
from ade.model.file_views import two_views                                   # a file shown formatted too
from ade.model.filekind import file_kind                                     # a file's icon, one rule for both pages
from ade.model.outside import offered                                        # a long text, opened outside
from ade.model.path_form import join                                         # a path under a folder, or alone
from ade.model.paths import SESSION_FOLDER, OutsideRoot, unreadable          # its name; above the folder; a refusal's words
from ade.model.session import Row                                            # a session
from ade.model.settings import DIR_MAX_ENTRIES, HIDDEN_FOLDERS               # the cap; folders never listed
from ade.model.state import (FilesPanel, FileTextState, ListingState, NodeState,  # what the page receives
                             Problem)
from ade.model.tree import (DIR, FILE, LINK, FsEvent, Listing, Node, apply_event,  # one change; the rules
                            mark_changes, nodes_from_listing)
from ade.usecases.changes import Changes                                     # the root, confinement, the marks
from ade.usecases.checkout_file import read_file                             # the one way to a file's text
from ade.usecases.formatted import Formatted                                 # a file's other view
from ade.usecases.outside import Outside                                     # a file the pane cannot show
from ade.usecases.pictures import Pictures                                   # a picture file
from ade.usecases.view import ViewHub                                        # where the panel is pushed

_GONE = (FileNotFoundError, NotADirectoryError)                              # a listed folder no longer there


def _order(node: Node) -> tuple:
    """`model.tree.nodes_from_listing`'s own order: folders first, then by name without regard to case."""
    return (node.kind != DIR, node.name.casefold(), node.name)               # the exact name breaks a tie


def _with_deleted(listing: Listing, directory: str, entries: Sequence[FileEntry]) -> Listing:
    """The listing with each file that git reports deleted in `directory`, and that is no longer on disk, put in
    its place by name: the tree shows it struck through (marked `D`). The cut count is unchanged."""
    present = {node.path for node in listing.nodes}                          # what the disk still has
    ghosts = [Node(posixpath.basename(e.path), e.path, FILE) for e in entries  # one line per deleted file
              if e.status is Status.DELETED and posixpath.dirname(e.path) == directory and e.path not in present]
    if not ghosts:                                                           # nothing deleted here
        return listing                                                       # as read
    return Listing(tuple(sorted((*listing.nodes, *ghosts), key=_order)), listing.more)  # in order, the cut kept


def _marked(directory: str, listing: Listing, entries: Sequence[FileEntry], base: str) -> ListingState:
    """One directory as the page draws it: deleted files put back, every node marked (`model.tree.mark_changes`),
    each with its path in the checkout (`base` is the session's folder's place there, `""` at the top)."""
    nodes = mark_changes(_with_deleted(listing, directory, entries), entries).nodes  # marked
    return ListingState(nodes=[_node(n, base) for n in nodes], more=listing.more)  # as JSON


def _node(node: Node, base: str) -> NodeState:
    """One marked node as the page draws it; a file with two views names their kind (`model.file_views`)."""
    folder = node.kind == DIR                                                # no kind of file
    made = NodeState(name=node.name, path=node.path, kind=node.kind, mark=node.mark, outside=node.outside,
                     checkout_path=posixpath.join(base, node.path) if base else node.path,  # for the other commands
                     file_kind=OTHER_KIND if folder else file_kind(node.name))  # its icon
    views = None if folder else two_views(node.name)                         # a folder named `a.md` has none
    if views is not None:                                                    # shown formatted too
        made["two_views"] = views                                            # for the row's menu
    return made                                                              # as the page takes it


def _rebased(entries: Sequence[FileEntry], base: str) -> tuple[FileEntry, ...]:
    """The status's entries under `base` (the session's folder in its checkout), relative to it; the others go:
    nothing above the session's folder is listed or marked. An untracked folder reported whole keeps its `/`."""
    if not base:                                                             # the folder is the checkout's top
        return tuple(entries)                                                # as git wrote them
    cut = len(base) + 1                                                      # `base/` off the front
    return tuple(replace(e, path=e.path[cut:], old_path=e.old_path[cut:] if (e.old_path or "").startswith(base + "/")
                         else None) for e in entries if e.path.startswith(base + "/"))  # below the folder only


OTHER_KIND = file_kind("")                                                   # a folder's icon takes no kind's colour


def _coloured(highlighter: Highlighter, path: str, text: str) -> list[list[list[str]]]:
    """In a worker thread: `text` split by `highlighter.tokens` (the five classes, by the file's name), as the JSON
    pairs the page takes. Each line is replaced in place, so its tuples go as its pairs come: half the objects alive at
    once, and the collector's full pass, which holds the interpreter's lock, walks half as many (measured on 1 MB:
    one pause of about 45 ms instead of two, of 44 and 77 ms)."""
    lines = highlighter.tokens(path, text)                                   # (class, text) tuples per line
    for number, line in enumerate(lines):                                    # each line, in place
        lines[number] = [[cls, piece] for cls, piece in line]                # `[class, text]`; its tuples freed
    return lines                                                             # as the page takes them


def _under(path: str, folder: str) -> bool:
    """True for `folder` itself and for anything below it (`""` is the root, above everything)."""
    return folder == "" or path == folder or path.startswith(folder + "/")   # whole segments


class Tree:
    """The Files section of the selected row, and reads for any named session."""

    def __init__(self, fs: FsReader, highlighter: Highlighter, changes: Changes, hub: ViewHub, log: Log):
        """Nothing is listed until `follow` or a `listing` call."""
        self._fs, self._highlighter, self._changes, self._hub, self._log = fs, highlighter, changes, hub, log
        self._row: Row | None = None                                         # the row followed (the selected one)
        self._where: tuple[str, str, str] | None = None                      # (checkout, folder, base) once listed
        self._listings: dict[str, Listing] = {}                              # directory → its listing, unmarked
        self._entries: tuple[FileEntry, ...] = ()                            # the status's files, rebased on the folder
        self._branch: tuple[str | None, int | None] = (None, None)           # the branch and its ahead count
        self._notes: dict[str, Problem] = {}                                 # what could not be read, by what it is about
        self._epoch = 0                                                      # moved by `let_go` and `follow`: late reads drop
        self._head = lambda row: (None, [])                                  # the worktree switch's facts
        self.formatted = Formatted(fs, highlighter, changes)                 # a file with two views as pieces, same reader
        self.outside = Outside(fs, changes)                                  # one opened outside the app, same reader
        self.pictures = Pictures(fs, changes)                                # a picture file, same reader

    def use_worktrees(self, head: Callable[[Row], tuple]) -> None:
        """Push `head(row)` with Files (`Worktrees.head`: the list and its note; the launcher's, once)."""
        self._head = head                                                    # asked at every push

    async def listing(self, row: Row, path: str = "") -> ListingState:
        """One directory of the row's folder (`path` relative to its `cwd`), confined by `changes.confine`:
        `fs.list_dir` through `model.tree.nodes_from_listing` (hidden folders, the cap) and `mark_changes`. For
        the selected row the listing also joins the pushed `panels.files`, so that it stays live. A folder that is
        not there, or cannot be read, is refused in the app's words (`model.paths.unreadable`); nothing above the
        session's folder is listed (`OutsideRoot`)."""
        epoch = self._epoch                                                  # a re-root meanwhile: not kept
        try:
            where = await self._located(row)                                 # checkout, folder, its place
            directory = await self._inside(row, where[2], path)              # confined; refused when above it
            followed = self._follows(row) and self._where is not None        # the selected row's tree
            entries = self._entries if followed else (await self._status(row, where[2]))[0]  # its marks, or another's
            listing = await self._read(where, directory)                     # the disk, capped
        except OSError as error:                                             # gone, unreadable
            raise unreadable(path, error) from None                          # never the system's raw words
        if followed and epoch == self._epoch:                                # stays live from now on, if still this tree
            self._listings[directory] = listing                              # kept, unmarked
            self._push()                                                     # drawn
        return _marked(directory, listing, entries, where[2])                # the answer

    async def file_text(self, row: Row, path: str) -> FileTextState:
        """A file's text, read-only, up to `FILE_MAX_BYTES`, split by `highlighter.tokens` in a worker thread (1 MB
        took 1.6 s on the loop); confined by `changes.confine`; a file that is not text is named, not
        drawn. A file that is not there, or cannot be read, is refused in the app's words (`model.paths.unreadable`).
        An answer for a file the pane has left meanwhile is dropped by the page (`js/filepane.js`)."""
        try:
            return await self._text(row, path)                               # read, or named
        except OSError as error:                                             # gone, unreadable, a loop of links
            raise unreadable(path, error) from None                          # never the system's raw words

    async def _text(self, row: Row, path: str) -> FileTextState:
        """`file_text` itself: `path` relative to the checkout, confined, read up to the cap, split by the
        highlighter."""
        read = await read_file(self._fs, self._changes, row, path)           # confined, bounded; or named
        if read.note is not None:                                            # not text, a folder
            return FileTextState(path=path, lines=[], cut=False, note=read.note)  # said, nothing drawn
        lines = await asyncio.to_thread(_coloured, self._highlighter, read.relative, read.text)  # off the loop, as pairs
        answer = FileTextState(path=path, lines=lines, cut=read.cut, note=None)  # cut: more was there
        return FileTextState(**answer, outside=True) if read.cut and offered(path) else answer  # whole, in another program

    async def on_events(self, row: Row, events: Sequence[FsEvent]) -> None:
        """A batch from the watcher: for each event `model.tree.apply_event` names the listed directory
        to read again; those are listed anew and `panels.files` is pushed. An empty batch (the watcher has just
        started: what changed while it started is known by no event) reads the marks and every listed
        directory again. A session's folder that is not listed, gone for a while say, is looked for at each batch."""
        if not self._follows(row):                                           # a late batch of another row, or let go
            return                                                           # nothing of this tree
        epoch = self._epoch                                                  # a `let_go` or `follow` meanwhile ends it
        if self._where is None:                                              # its folder is not known
            if "root" in self._notes:                                        # it was not there: it may be now
                await self._root(row, epoch)
            return                                                           # else it is being looked for
        named: set[str] = set() if events else set(self._listings)           # the directories to read again
        for event in events:                                                 # each change
            try:
                directory = apply_event(self._listings.keys(), self._where[1], event, self._hub.host)  # under its folder
            except ValueError as error:                                      # a kind the watcher should not yield
                self._notes["watch"] = Problem(kind="watch", message=str(error), raw=None)  # said
                continue                                                     # the rest of the batch
            if directory is not None:                                        # one of ours
                named.add(directory)                                         # read again below
        if "" not in self._listings:                                         # gone, or it could not be read
            named.add("")                                                    # it may be back: no event is under a folder
                                                                             # that is not listed
        await self._remark(row, epoch)                                       # the marks may have moved
        for directory in sorted(named, key=lambda d: (d.count("/") if d else -1, d)):  # parents before children
            if epoch != self._epoch:                                         # overtaken: the tree is another row's now
                return                                                       # nothing written, nothing pushed
            if directory in self._listings or directory == "":               # not forgotten by its parent's read
                await self._reread(directory, epoch)                         # listed anew
        if epoch == self._epoch:                                             # still this tree's batch
            self._push()                                                     # drawn

    def let_go(self) -> None:
        """The selection is moving: forget the followed row and everything listed for it, and push
        the empty Files section at once, as `follow(None)` does. Synchronous, no read: a read or a batch still under
        way for the old row writes and pushes nothing afterwards (the epoch moved)."""
        self._epoch += 1                                                     # every call begun before is overtaken
        self._row, self._where, self._listings, self._entries, self._notes = None, None, {}, (), {}  # forgotten
        self._branch = (None, None)                                          # not known
        self._hub.put("panels.files", None)                                  # nothing of the old row is drawn

    async def follow(self, row: Row | None) -> None:
        """The selected row changed, or its `cwd` did: forget the listed directories, list the new
        root, push `panels.files` with the folder's path, the branch and its ahead count; with None, empty it.
        A later `follow` or `let_go` overtakes it: from then on it writes and pushes nothing."""
        self._epoch += 1                                                     # this call's own epoch
        epoch = self._epoch                                                  # checked after every await
        self._row, self._where, self._listings, self._entries, self._notes = row, None, {}, (), {}  # forgotten
        self._branch = (None, None)                                          # not known yet
        self._hub.put("panels.files", None)                                  # the old tree goes at once
        if row is not None:                                                  # else nothing is selected: emptied
            await self._root(row, epoch)

    async def _root(self, row: Row, epoch: int) -> None:
        """Find the followed row's folder and list it, or say why that cannot be: then `on_events` tries again."""
        try:
            where = await self._located(row)                                 # the checkout, the folder, its place
        except (OSError, ValueError) as error:                               # gone, unreadable
            if epoch == self._epoch:                                         # still the current re-root
                message = f"{SESSION_FOLDER} could not be listed"            # the app's words; the system's on hover
                self._notes["root"] = Problem(kind="files", message=message, raw=str(error))  # said, never empty
                self._push()                                                 # drawn with its note
            return                                                           # nothing listed
        if epoch != self._epoch:                                             # overtaken during the read
            return                                                           # nothing of this row is written
        self._where = where                                                  # from now on
        await self._remark(row, epoch)                                       # the marks, the branch
        if epoch != self._epoch:                                             # let go during the marks' read
            return                                                           # nothing listed, nothing raised
        await self._reread("", epoch)                                        # the session's folder
        if epoch == self._epoch:                                             # not overtaken meanwhile
            self._push()                                                     # drawn

    def _follows(self, row: Row) -> bool:
        """True when `row` is the row this tree follows, in the same folder."""
        shown = self._changes.shown_folder                                   # the folder Files shows
        return self._row is not None and row.key == self._row.key and shown(row) == shown(self._row)  # same place

    async def _located(self, row: Row) -> tuple[str, str, str]:
        """The row's checkout (links resolved), its folder on disk under it, and the folder's place in it (`""` at
        the top): the tree's top is the folder the session was started in."""
        checkout = await self._changes.root(row)                             # git's top level, or the folder
        base = await self._changes.confine(row, self._changes.shown_folder(row))  # its place; a pick's top: ""
        return checkout, posixpath.join(checkout, base) if base else checkout, base  # its three facts

    async def _inside(self, row: Row, base: str, path: str) -> str:
        """`path` (relative to the session's folder) as a directory of the tree, relative to that folder, confined
        after every link is followed. `OutsideRoot` for a path that leaves the checkout or lies above the folder."""
        if not path:                                                         # the session's folder itself
            return ""                                                        # the tree's top
        full = join(self._changes.shown_folder(row), path, host=self._hub.host)  # under it, or alone when absolute
        relative = await self._changes.confine(row, full)                    # inside
        if base and relative != base and not relative.startswith(base + "/"):  # above the session's folder
            raise OutsideRoot(f"{path!r} lies above the session's folder: only its own tree is listed")
        return relative[len(base) + 1:] if base and relative != base else ("" if base else relative)

    async def _read(self, where: tuple[str, str, str], directory: str) -> Listing:
        """One directory from disk under the session's folder: hidden folders left out, sorted, capped."""
        checkout, folder, _base = where                                      # a link's `outside` is judged by the checkout
        names = await self._fs.list_dir(posixpath.join(folder, directory) if directory else folder, checkout)
        return nodes_from_listing(directory, names, HIDDEN_FOLDERS, DIR_MAX_ENTRIES)  # the model's rules

    async def _status(self, row: Row, base: str) -> tuple[tuple[FileEntry, ...], tuple[str | None, int | None]]:
        """The checkout's changed files under the session's folder (rebased on it), and the branch with its ahead
        count, from the Diff tab's own status line (`changes.status`); none outside a repository. A git that fails
        raises, so that the tree says it (never an unmarked tree in silence)."""
        report = await self._changes.status(row)                             # one bounded call
        if report is None:                                                   # not a repository
            return (), (None, None)                                          # nothing to mark, no branch
        return _rebased(report.entries, base), (report.branch or report.commit, report.ahead)  # below the folder

    async def _remark(self, row: Row, epoch: int) -> None:
        """Read the marks and the branch again; a status that cannot be read lists the tree unmarked, with no
        branch, and says why. Overtaken before or during the read (`epoch` moved), it reads and writes nothing."""
        if epoch != self._epoch:                                             # overtaken before it began
            return                                                           # `_where` may be None by now
        try:
            report = await self._status(row, self._where[2])                 # fresh
        except (OSError, ValueError, RuntimeError) as error:                 # git failed, or a record it could not parse
            if epoch == self._epoch:                                         # still this tree's read
                self._entries, self._branch = (), (None, None)               # no mark rather than an old one
                self._notes["marks"] = Problem(kind=EXECUTABLE, message="the marks could not be read", raw=str(error))
            return                                                           # said, or dropped
        if epoch == self._epoch:                                             # still this tree's read
            self._entries, self._branch = report                             # the marks, the branch
            self._notes.pop("marks", None)                                   # nothing to say any more

    async def _reread(self, directory: str, epoch: int) -> None:
        """List one followed directory again; a folder gone is forgotten with everything under it, and an opened
        folder no longer in its parent's whole listing goes too. Overtaken before or during the read, it reads and
        writes nothing (its place is gone once let go)."""
        if epoch != self._epoch:                                             # overtaken before it began
            return                                                           # `_where` may be None by now
        try:
            listing = await self._read(self._where, directory)               # the disk now
        except _GONE as error:                                                # deleted, or no longer a folder
            if epoch != self._epoch:                                         # overtaken: another row's tree now
                return                                                       # nothing written
            self._forget(directory)                                          # its listing and those under it
            if directory == "":                                              # the session's folder itself
                self._notes["root"] = Problem(kind="files", message=f"{SESSION_FOLDER} is gone", raw=str(error))  # said
            return                                                           # nothing to list
        except OSError as error:                                             # unreadable: the old listing stays
            if epoch == self._epoch:                                         # still this tree's read
                self._notes[f"dir:{directory}" if directory else "root"] = Problem(
                    kind="files", message=f"{directory or SESSION_FOLDER} could not be listed", raw=str(error))  # named
                                                                             # as asked; raw on hover
            return                                                           # kept as it was
        if epoch != self._epoch:                                             # overtaken during the read
            return                                                           # nothing written
        self._notes.pop(f"dir:{directory}" if directory else "root", None)   # read: nothing to say
        self._listings[directory] = listing                                  # the new listing
        opened = {node.path for node in listing.nodes if node.kind in (DIR, LINK)}  # folders it still holds
        if not listing.more:                                                 # a whole listing tells what is gone
            for key in [k for k in self._listings if k and posixpath.dirname(k) == directory and k not in opened]:
                self._forget(key)                                            # an opened folder no longer there

    def _forget(self, directory: str) -> None:
        """Drop a directory's listing and every listing under it."""
        for key in [k for k in self._listings if _under(k, directory)]:      # it and below
            del self._listings[key]                                          # forgotten

    def _push(self) -> None:
        """`panels.files` as the page draws it: the followed row's folder, its listings marked, the branch and its
        ahead count, the notes."""
        if self._row is None:                                                # nothing followed
            return                                                           # nothing to draw
        base = self._where[2] if self._where else ""                         # the folder's place in its checkout
        listings = {key: _marked(key, listing, self._entries, base) for key, listing in sorted(self._listings.items())}
        branch, ahead = self._branch                                         # from the last status
        worktrees, said = self._head(self._row)                              # the list; a gone pick's note
        root = self._changes.shown_folder(self._row)                         # the session's folder, or a pick's top
        top = self._where[0] if self._where and base else root               # the checkout, for a file above the folder
        self._hub.put("panels.files", FilesPanel(root=root, top=top, base=base, branch=branch, ahead=ahead, listings=listings,
                                                 notes=list(self._notes.values()) + said, worktrees=worktrees))
