"""The git worktrees of a session's repository, the other checkouts it worked in, and which one its Files show (the
Files switch).

The list is `git worktree list --porcelain -z`, run in the session's own checkout (`Locator.locate_own`: git's
resolved top) and parsed by `model.worktrees`. It is read when the session is selected (this use case is a follower
of `usecases.sessions`, rooted before the Diff tab and the tree), when the page opens the list (`worktrees`) and when
a path is picked (`worktree`, validated against the list read at that moment); the list itself is never polled, nor
read by a read of the Diff tab or the tree. A failed or unanswered list of a repository reads as one worktree (the
head as before), said in the log and, while it is true, in `panels.files`' notes (kind `worktree`, git's own words);
a folder outside any repository says nothing. A pick whose folder the list read at a selection no longer names, or that is
not on the disk any more, which each poll looks at, is dropped from the view and said once in `panels.files`' notes; Files
and the Diff tab are rooted again then (`use_anew`). Which worktree is shown is the view's (`model.view.picked`); the
Tree's push asks `head`.

The checkouts worked in (`usecases.worked_folders`, from `Transcripts.worked` once `use_worked` gave it) are read in a
task of their own, one at a time: scheduled at a selection, and after a poll (`polled`) when the selected row's
candidate folders changed or folders were left unasked; awaited by `worktrees` and by a pick, which also accepts a
folder of that list. A worked pick that list no longer names is dropped with the same note; one whose folder is gone
is dropped at its selection.
"""
from __future__ import annotations

import asyncio                                                               # the worked read's own task
from dataclasses import dataclass                                            # what one read found
from typing import Awaitable, Callable, Sequence                             # the worked paths' reader; the ignored

from ade.adapters.fs_reader import FsReader                                  # the home and a folder resolved
from ade.adapters.git_reader import GitReader                                # raw git output
from ade.adapters.log import Log                                             # a list that failed
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import inner, is_absolute, same, tidy               # a path's written forms
from ade.model.session import Row, shown_path                                # a session; a folder as read
from ade.model.state import Problem                                          # the gone pick's note
from ade.model.view import drop_pick, picked                                 # the view's picks
from ade.model.worktree_state import WorktreesState, WorktreeState           # what the page receives
from ade.model.worked_folders import candidates                              # the folders worked in
from ade.model.worktrees import Worktree, accepted, parse_worktrees, switch_rows, switch_state  # the rules
from ade.usecases._checkout import NOT_A_REPOSITORY, Checkout, Locator, git_problem, problem  # the own checkout; words
from ade.usecases.worked_folders import WorkedFolders                        # the checkouts worked in
from ade.usecases.view import ViewHub                                        # the view; the pushed Files

LIST = ("worktree list", "--porcelain", "-z")                                # NUL-separated
KIND = "worktree"                                                            # the kind of the head's notes


@dataclass(frozen=True)
class _Listed:
    """One session's list as last read: its own checkout's root, the worktrees, its folder as the person reads it."""
    own_root: str                                                            # git's resolved top of its own checkout
    trees: tuple[Worktree, ...]                                              # none: one worktree, or not read
    own_head: str                                                            # the session's folder, `~/…`
    problem: Problem | None = None                                           # why its repository's list was not read


class Worktrees:
    """The lists of the sessions followed, by key; the pick's checks; the head's facts for `panels.files`."""

    def __init__(self, git: GitReader, fs: FsReader, hub: ViewHub, home: str, log: Log):
        """Nothing read until `follow`. `home` is the environment's (the launcher's): folders are pushed `~/…`."""
        self._fs, self._hub, self._home, self._log = fs, hub, home, log      # what it asks
        self._locator = Locator(git, fs)                                     # the session's own checkout, never a pick
        self._locator.use_host(lambda: hub.host)                             # of the system the launcher named
        self._lists: dict[str, _Listed] = {}                                 # key → its list as last read
        self._gone: dict[str, Problem] = {}                                  # key → a dropped pick's note, said once
        self._unsaid: set[str] = set()                                       # keys whose note no panel has shown yet
        self._anew: Callable[[], object] = lambda: None                      # roots every panel again
        self._homes: tuple[str, ...] = (home,)                               # the home as given, then resolved
        self._home_resolved = False                                          # resolved once, at the first read
        self._epoch = 0                                                      # moved by `follow` and `let_go`
        self._folders = WorkedFolders(self._locator, fs)                     # the checkouts worked in, per folder
        self._paths: Callable[[Row], Awaitable[tuple[str, ...]]] | None = None  # a row's worked paths; None: not read
        self._ignored: Callable[[], Sequence[str]] = tuple                   # folders never offered; none until given
        self._worked: dict[str, tuple[str, ...]] = {}                        # key → the checkouts worked in, as read
        self._asked: dict[str, tuple[str, ...]] = {}                         # key → the folders its last read began with
        self._left: set[str] = set()                                         # keys whose last read left folders unasked
        self._task: asyncio.Task | None = None                               # the worked read under way, one at a time

    def use_worked(self, worked: Callable[[Row], Awaitable[tuple[str, ...]]],
                   ignored: Callable[[], Sequence[str]]) -> None:
        """Read the checkouts a row worked in from `worked` (its worked paths: `Transcripts.worked`), never offering a
        folder at or under one `ignored` gives (`<config>/projects`, every account's: `Sources.own_folders`)."""
        self._paths, self._ignored = worked, ignored                         # asked at each worked read

    def use_anew(self, anew: Callable[[], object]) -> None:
        """Root every panel again by `anew` when a pick was dropped: Files and the Diff tab were on its folder."""
        self._anew = anew                                                    # the launcher's, once

    def picked(self, key: str) -> str | None:
        """The folder Files shows for the session `key` (None: its own), from the shared view."""
        return picked(self._hub.view, key)                                   # as every read of the session follows it

    async def follow(self, row: Row | None) -> None:
        """A follower: read `row`'s list and schedule the read of the checkouts it worked in; a pick the list no
        longer names, or whose folder is gone from the disk, is dropped from the view (the own shown, an open file
        closed) and said once. Overtaken by another `follow` or a `let_go`, it drops nothing."""
        self._epoch += 1                                                     # this call's own
        epoch = self._epoch                                                  # checked after the read
        if row is None:                                                      # nothing selected
            return                                                           # nothing to read
        if row.key not in self._unsaid:
            self._gone.pop(row.key, None)                                    # said once: not again
        self._unsaid.discard(row.key)                                        # this time the panels say it
        self._folders.forget_none()                                          # a clone made since is found
        trees = await self._read(row)                                        # the list now
        self._worked_soon(row)                                               # the folders worked in, in the background
        folder = self.picked(row.key)                                        # the pick, if any
        if folder is None:                                                   # its own is shown
            return
        named = trees is None or any(t.folder == folder for t in trees)      # a failed list proves nothing
        there = await self._real(folder) is not None                         # on the disk
        if epoch == self._epoch and not (there and (named or folder in self._worked.get(row.key, ()))):
            self._drop(row, folder)                                          # the own shown, said once

    def let_go(self) -> None:
        """The selection is moving: a read still under way drops nothing afterwards (the Tree empties Files)."""
        self._epoch += 1                                                     # overtaken

    async def listed(self, row: Row) -> list[WorktreeState]:
        """`worktrees`: the list and the checkouts worked in, read now, as rows (the own first; none outside a
        repository or when git failed, unless the session worked in another checkout); for the selected row the
        pushed `panels.files` follows at once."""
        await self._read(row)                                                # the list now
        await self._worked_now(row, drop=True)                               # the folders worked in, now
        found = self._lists[row.key]                                         # as just read
        self._push(row)                                                      # drawn now: its list follows
        return switch_rows(found.trees, found.own_root, self.picked(row.key), self._homes,
                           self._worked.get(row.key, ()), self._hub.host)    # as read now

    async def folders_of(self, folder: str) -> frozenset[str] | None:
        """The tops of every worktree of the repository that `folder`, where a session is started, is in, read now;
        None when git did not say, or there is no repository."""
        own = await self._locator.locate_folder(folder)                      # git's resolved top
        trees = (await self._list(own))[0] if own.git_dir is not None else None  # a repository's
        return None if trees is None else frozenset(tree.folder for tree in trees)

    async def pick(self, row: Row, path: str | None) -> str | None:
        """The folder `worktree [path]` picks for `row`: the list read now, or the checkouts worked in read now, must
        name it (as pushed, or once its links are followed); None for the session's own. `ValueError` in words
        otherwise."""
        await self._read(row)                                                # the list at this moment
        worked = await self._worked_now(row, drop=False)                     # and the folders worked in
        found, host = self._lists[row.key], self._hub.host                   # as just read; whose paths these are
        path = None if path is None else inner(path, host)                   # in the one form
        real = (await self._real(path) if path and is_absolute(path, host)   # its links followed, when it may be
                and not barred(path, host, near=found.own_root) else None)   # looked up
        for spelled in dict.fromkeys(p for p in (path, real) if p is not None):  # as written, then resolved
            top = next((w for w in worked if same(w, tidy(spelled, host), host)), None)  # a checkout worked in
            if top is not None:                                              # one of them
                return top                                                   # picked
        try:
            return accepted(found.trees, path, found.own_root, host)         # listed, or the own
        except ValueError as refused:                                        # not as written: perhaps through a link
            if real is None or real == path:                                 # nothing else to try
                raise                                                        # refused in words
            try:
                return accepted(found.trees, real, found.own_root, host)     # listed once resolved
            except ValueError:                                               # not listed either way
                raise refused from None                                      # named as asked

    async def polled(self, row: Row | None) -> None:
        """`Sessions.on_selected`'s listener, after every poll: a pick whose folder is not on the disk any more is dropped;
        when the selected row's candidate folders changed since its last worked read began, or that read left folders
        unasked, one more is scheduled in a task of its own (none while one runs: the next poll looks again). It awaits
        no git, only the disk and the transcripts; every error is logged and none raised, so the poll and its other
        listeners go on."""
        if row is None or row.key not in self._lists:                        # nothing selected, read or followed
            return                                                           # nothing to look at
        folder, epoch = self.picked(row.key), self._epoch                    # another worktree shown, if any
        if folder is not None and await self._real(folder) is None:          # taken away meanwhile
            if epoch == self._epoch and folder == self.picked(row.key):      # and still the one shown
                self._drop(row, folder)
            return
        if self._paths is None:                                              # a backend built without that reader
            return
        if self._task is not None and not self._task.done():                 # a read under way
            return                                                           # one at a time
        try:
            ignored = await self._folders.ignored(self._ignored())           # as given now, and resolved
            folders = candidates(await self._paths(row), ignored, self._hub.host)  # now
            if folders != self._asked.get(row.key) or row.key in self._left:  # changed, or folders left
                self._worked_soon(row)                                       # read in the background
        except Exception as error:                                           # noqa: BLE001 — a listener never ends
            self._log.event("worktree.worked.failed", session=row.key,       # the poll: said, not hidden
                            error=f"{type(error).__name__}: {error}")

    def head(self, row: Row) -> tuple[WorktreesState | None, list[Problem]]:
        """What `panels.files` carries for `row`: the list and the head's facts (None with one worktree and no
        checkout worked in, or not read yet), the note of a pick dropped (said once) and the note of a list that
        could not be read (said while it is true)."""
        notes = [self._gone[row.key]] if row.key in self._gone else []        # a gone pick, said
        found = self._lists.get(row.key)                                     # as last read
        if found is None:                                                    # not read yet
            return None, notes                                               # the head as before
        if found.problem is not None:                                        # its last list failed
            notes.append(found.problem)                                      # said until a read succeeds
        return switch_state(found.trees, found.own_root, self.picked(row.key), self._homes, found.own_head,
                            self._worked.get(row.key, ()), self._hub.host), notes  # with the folders worked in

    def _worked_soon(self, row: Row, drop: bool = True, asked: bool = False) -> asyncio.Task | None:
        """One worked read for `row` in a task of its own, after the one under way (never two at once); the task, so
        that a command awaits it (`asked`: read even if the selection moved before it began). None when no reader
        was given."""
        if self._paths is None:                                              # a backend built without it
            return None                                                      # nothing read
        before, epoch = self._task, self._epoch                              # the read under way; the selection now
        read = self._worked_read(row, before, epoch, drop, asked)            # the read, once its turn comes
        self._task = asyncio.get_running_loop().create_task(read)            # beside whatever asked
        return self._task                                                    # for a command to await

    async def _worked_now(self, row: Row, drop: bool) -> tuple[str, ...]:
        """The checkouts `row` worked in, read now (after a read under way); none when no reader was given."""
        task = self._worked_soon(row, drop, asked=True)                      # scheduled after the one under way
        if task is not None:                                                 # read
            await task                                                       # its errors are said in the log
        return self._worked.get(row.key, ())                                 # as just read

    async def _worked_read(self, row: Row, before: asyncio.Task | None, epoch: int, drop: bool, asked: bool) -> None:
        """The task: after `before`, `row`'s candidate folders read into checkouts and kept (none when the selection
        moved before its turn, unless a command `asked`); then, unless the selection moved, a worked pick no longer
        listed dropped (`drop`) and the list pushed. Every error is logged, none raised."""
        if before is not None:                                               # one read at a time
            await asyncio.wait([before])                                     # its end, whatever it was
        if epoch != self._epoch and not asked:                               # overtaken before its turn
            return                                                           # the next selection reads its own
        listed = self._lists.get(row.key)                                    # the own top and the worktrees, as read
        trees = tuple(t.folder for t in listed.trees) if listed else ()      # the worktrees, never offered again
        try:
            ignored = await self._folders.ignored(self._ignored())           # as given now, and resolved
            folders = candidates(await self._paths(row), ignored, self._hub.host)  # its worked paths' folders, now
            self._asked[row.key] = folders                                   # what this read began with
            found, left = await self._folders.read(folders, ignored, listed.own_root if listed else row.cwd, trees)
        except Exception as error:                                           # noqa: BLE001 — a task says, never raises
            self._log.event("worktree.worked.failed", session=row.key, error=f"{type(error).__name__}: {error}")
            return                                                           # the list as it was
        previous, self._worked[row.key] = self._worked.get(row.key, ()), found  # kept for the head and the pick
        (self._left.add if left else self._left.discard)(row.key)           # folders left for the next read
        folder = self.picked(row.key)                                        # the pick, if any
        if epoch != self._epoch:                                             # the selection moved meanwhile
            return                                                           # nothing dropped, nothing pushed
        if drop and folder in previous and folder not in found and folder not in trees:  # a worked pick, unlisted
            self._drop(row, folder)                                          # the own shown, said once
        self._push(row)                                                      # its list follows

    def _drop(self, row: Row, folder: str) -> None:
        """The pick of `row` dropped from the view (an open file closed with it), every panel rooted again, and said once
        in Files' notes."""
        before = self._hub.view.file                                         # an open file of the gone folder
        if self._hub.apply(lambda view: drop_pick(view, row.key)).file is None and before is not None:
            self._hub.put("panels.file", None)                               # closed with it
        shown = shown_path(folder, self._homes, self._hub.host)              # as the person reads it
        message = f"{shown} is gone: the session's own worktree is shown"    # the words
        self._gone[row.key] = Problem(kind="worktree", message=message, raw=None)  # said once
        self._unsaid.add(row.key)                                            # by the panels, once they are rooted again
        self._anew()

    def _push(self, row: Row) -> None:
        """For the selected row whose Files are drawn, the pushed `panels.files` with its list as read now, and its
        notes: those of kind `worktree` replaced by the head's present ones (the tree's own kept as it put them)."""
        files = self._hub.state()["panels"]["files"]                         # the Files shown, if any
        if row.key == self._hub.view.selected and files is not None:         # drawn now: its list follows
            head, said = self.head(row)                                      # the list; its notes now
            notes = [n for n in files["notes"] if n["kind"] != KIND] + said  # never one more at each read
            self._hub.put("panels.files", {**files, "worktrees": head, "notes": notes})  # the rest as the Tree put it

    async def _read(self, row: Row) -> tuple[Worktree, ...] | None:
        """Read `row`'s list now and keep it; None when it could not be read (kept as one worktree)."""
        own = await self._locator.locate_own(row)                            # git's resolved top, never a pick
        trees, said = await self._list(own) if own.git_dir is not None else (None, None)  # a repository's
        await self._learn_homes()                                            # the home resolved, once
        self._lists[row.key] = _Listed(own.root, trees or (), await self._shown(row.cwd), said)  # kept for the head
        return trees                                                         # None: not read

    async def _list(self, own: Checkout) -> tuple[tuple[Worktree, ...] | None, Problem | None]:
        """`git worktree list --porcelain -z` in the session's checkout, parsed, and no problem; when git fails, is cut
        or times out, None (logged) and the head's note with git's words (`git_problem`); when git cannot run or
        what it printed does not parse, the reason's own words. Git saying «not a git repository»: outside any
        repository now, so no note."""
        try:
            ran = await self._locator.ask(own, *LIST)                        # bounded, read-only
        except OSError as error:                                             # no git, or the folder is gone
            return self._failed(error, problem(f"git worktree list could not run: {error}", str(error), KIND))
        if ran.code != 0 or ran.cut:                                         # failed, timed out, or overlong
            error = ValueError(f"git worktree list exited {ran.code}{' (cut)' if ran.cut else ''}: {ran.stderr[:200]}")
            outside = ran.code is not None and NOT_A_REPOSITORY in ran.stderr  # no repository there now
            return self._failed(error, None if outside else {**git_problem("worktree list", ran), "kind": KIND})
        try:
            return parse_worktrees(ran.stdout, self._hub.host), None         # the worktrees, nothing to say
        except ValueError as error:                                          # what does not parse
            return self._failed(error, problem(f"git worktree list could not be read: {error}", str(error), KIND))

    def _failed(self, error: Exception, said: Problem | None) -> tuple[None, Problem | None]:
        """A list that was not read: the cause in the log (`worktree.list.failed`), and the head's note, if any."""
        self._log.event("worktree.list.failed", error=f"{type(error).__name__}: {error}")  # said in the log
        return None, said                                                    # one worktree, and why

    async def _learn_homes(self) -> None:
        """The home as given and, once, resolved on disk (on the person's machine `/home` is a link)."""
        if not self._home_resolved:                                          # not resolved yet
            home = inner(self._home, self._hub.host)                         # in the one form of a path
            self._homes = tuple(dict.fromkeys((home, await self._real(home) or home)))  # both
            self._home_resolved = True                                       # once

    async def _shown(self, folder: str) -> str:
        """`folder` as the person reads it, as `usecases.sessions` shows a row's: against the homes as written,
        else once its links are followed; outside every home, as written."""
        shown = shown_path(folder, self._homes, self._hub.host)              # as written
        if shown != folder:                                                  # under a home
            return shown                                                     # `~/…`
        real = await self._real(folder)                                      # its links followed
        through = shown_path(real, self._homes, self._hub.host) if real else folder  # under a home once resolved?
        return through if real and through != real else folder              # `~/…`, or as written

    async def _real(self, path: str) -> str | None:
        """`path` with its links followed on disk; None when it cannot be (gone, a loop)."""
        try:
            return await self._fs.resolve(path)                              # the adapter's `realpath`
        except OSError:                                                      # nothing there
            return None                                                      # not resolved
