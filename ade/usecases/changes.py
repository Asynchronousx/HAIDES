"""Diff and touched files of a session, refreshed on change events; the counts of every row.

Git is asked through `usecases._checkout` (`Locator.ask`: read-only, and only where it may be), its output parsed by
`model.changes` and `model.difftext`. Every read of a file is confined to the session's checkout after resolving links.

Git runs in the checkout's root, so that every path it prints and every path it is given is relative to that root;
a path is given as `:(literal)<path>`, so that a name holding `*` or `[` names that one file. Rename detection is
off in every call (`--no-renames`): a moved file is one deleted and one added file, so that the counts, the groups
and a file's lines always agree. Where a session's reads go, and their confinement, is `usecases/_checkout`.
"""
from __future__ import annotations

import asyncio                                                               # the watcher's task; one follow at a time
import posixpath                                                             # path arithmetic: no disk
from dataclasses import replace                                              # a counted entry
from typing import Awaitable, Callable, Sequence                             # the tree's feed

from ade.adapters.clock import Clock, Timer                                  # the slow poll when the watcher cannot start
from ade.adapters.fs_reader import BinaryFile, FsReader                      # untracked files, link resolution
from ade.adapters.fs_watch import FsWatch, WatchUnavailable                  # change events
from ade.adapters.git_reader import GitReader                                # raw git output
from ade.adapters.highlighter import Highlighter                             # the syntax pieces of a diff's lines
from ade.adapters.log import Log                                             # events
from ade.model.changes import (Counts, FileEntry, Status, StatusReport, parse_numstat, parse_status,  # the rules
                               split_groups, sum_counts)
from ade.model.difftext import untracked_as_added                            # an untracked file's lines, counted
from ade.model.file_views import two_views                                   # its second view's kind
from ade.model.filekind import file_kind                                     # a file's icon, one rule for both pages
from ade.model.paths import (NESTED_MOST, OutsideRoot, is_inside, one_holder,  # leaving the checkout; one folder down
                             unreadable)                                     # a refusal's words
from ade.model.session import Row                                            # a session
from ade.model.settings import (COUNTS_TICK_S, DIFF_FILTER_FROM, DIFF_MAX_BYTES, DIFF_SHOWN_LINES, DIFF_TAB_MAX_BYTES,
                                HIDDEN_FOLDERS, WATCH_AGAIN_S)               # the bounds; how the tab shows its files
from ade.model.state import CountsState, DiffPanel, FileDiffState, FileState, Problem  # the page's shapes
from ade.model.view import picked                                            # the worktree Files shows
from ade.model.watch_note import lost                                        # what is said of a watch that is lost
from ade.model.tree import FsEvent                                           # one change
from ade.usecases._checkout import (Checkout, Failed, Locator, git_problem, literal, problem,  # where reads go
                                    respelled)
from ade.usecases._file_lines import NOTHING, UNREAD, FileLines, unsaid      # one file's lines; what stands for them
from ade.usecases.transcripts import Transcripts                             # the touched paths
from ade.usecases.view import ViewHub                                        # where the panel is pushed

Feed = Callable[[Row, Sequence[FsEvent]], Awaitable[None]]                   # who else hears the watcher (the tree);
                                                                             # an empty batch: anything may have changed

_STATUS = ("status", "--porcelain=v2", "--branch", "-z", "--untracked-files=all", "--no-renames")  # the files
_NUMSTAT = ("diff", "--numstat", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", "HEAD", "--")  # the counts
def _file_state(entry: FileEntry) -> FileState:
    """One changed file, as the Diff tab's index draws it."""
    counts = None if entry.counts is None else CountsState(added=entry.counts.added, removed=entry.counts.removed)
    made = FileState(path=entry.path, status=entry.status.value, counts=counts, old_path=entry.old_path,
                     drawable=entry.drawable, file_kind=file_kind(entry.path))  # every field, and its icon's kind
    views = two_views(entry.path)                                            # Markdown, or another kind of the table
    if views is not None:                                                    # it can be shown formatted too
        made["two_views"] = views                                            # for its head's menu
    return made                                                              # as the page takes it


def _unavailable(error: Exception) -> WatchUnavailable:
    """Any failure of the watcher's start or stream as the slow poll's cause: a `WatchUnavailable` as it is, any other
    error with its type named (none may end the watching in silence)."""
    return error if isinstance(error, WatchUnavailable) else WatchUnavailable(f"{type(error).__name__}: {error}")


def _label(report: StatusReport, files: int) -> str:
    """The summary line («Diff tab»): how many files, against what, on which branch."""
    many = f"{files} file{'' if files == 1 else 's'}"                        # `1 file`, `7 files`
    on = f"on {report.branch}" if report.branch else "on a detached HEAD"    # the branch, or none
    if report.no_commit:                                                     # nothing to compare against
        return f"{many} · no commit yet {on}: every file as added" if files else f"no commit yet {on}"
    against = f"against HEAD {on}" if report.branch else "against a detached HEAD"  # what the lines compare to
    return f"{many} · uncommitted, {against}" if files else f"no changes yet {on}"


def _roots(where: Checkout) -> list[str]:
    """What a watcher on `where` watches: the checkout, and its git directory as a root of its own (a commit changes
    the diff)."""
    return [where.root] + ([where.git_dir] if where.git_dir else [])         # the checkout, its git directory


class Changes:
    """One watcher, on the selected row's checkout; a cache of counts for every row."""

    def __init__(self, git: GitReader, fs: FsReader, watch: FsWatch, transcripts: Transcripts, clock: Clock,
                 hub: ViewHub, log: Log, highlighter: Highlighter | None = None):
        """Nothing is watched until `follow`. `highlighter` gives a diff's lines their syntax pieces (the launcher's
        own; with None every line is one plain piece)."""
        self._fs, self._watch, self._transcripts = fs, watch, transcripts    # the outside world
        self._clock, self._hub, self._log = clock, hub, log                  # timers; the tree; events
        self._locator = Locator(git, fs)                                     # the checkout; git in it; confinement
        self._locator.use_picks(lambda key: picked(hub.view, key))           # every read follows the pick
        self._locator.use_host(lambda: hub.host)                             # and the system the launcher named
        self._lines = FileLines(fs, self._locator, highlighter)              # one file's lines
        self._version = 0                                                    # moved whenever a file's content may have
        self._feed: Feed | None = None                                       # set by `feed_to`
        self._counts: dict[str, Counts | None] = {}                          # row key → its `+n,-n`, as last computed
        self._wrote: dict[str, int] = {}                                     # row key → how many files it had written then
        self._followed: Row | None = None                                    # the row the watcher is rooted on
        self._generation = 0                                                 # bumped by every follow: late reads are dropped
        self._task: asyncio.Task | None = None                               # the watcher's consumer
        self._roots: list[str] | None = None                                 # what that watcher watches
        self._serving = 0                                                    # the follow's generation the watcher serves
        self._poll: Timer | None = None                                      # the slow poll, when the watcher cannot start
        self._watch_note: Problem | None = None                              # says that the slow poll took over
        self._lost: tuple[list[str], float] | None = None                    # what to watch again, tried at (monotonic)
        self._looked_at = False                                              # some window is visible
        self._following = asyncio.Lock()                                     # one follow at a time

    def feed_to(self, feed: Feed) -> None:
        """Hand every debounced batch of the watcher to `feed` as well (the launcher gives `Tree.on_events`), and
        an empty batch once the watcher has started: what changed while it started is known by no batch."""
        self._feed = feed                                                    # one listener

    def visible(self, shown: bool) -> None:
        """Whether any page's window is visible (chained with `Sessions.set_visible`): a lost watch is tried again only
        while somebody can look."""
        self._looked_at = shown                                              # asked at the next slow tick

    async def root(self, row: Row) -> str:
        """The checkout that contains the row's `cwd` (`git rev-parse --show-toplevel`), or the `cwd` itself
        outside a repository: what every read of this session is confined to."""
        return (await self._locator.locate(row)).root                        # links resolved

    def shown_folder(self, row: Row) -> str:
        """The folder Files shows for the session: its own folder, or the top of the worktree picked."""
        return self._locator.shown_folder(row)                               # one answer, the shell's too

    async def confine(self, row: Row, path: str) -> str:
        """`path` (absolute, or relative to the root) as a path relative to `root(row)`, after `fs.resolve`
        followed every link. Raises `model.paths.OutsideRoot` when it leaves the checkout."""
        return await self._locator.confine((await self._locator.locate(row)).root, path)  # against the row's checkout

    async def groups(self, row: Row) -> DiffPanel:
        """The Diff tab of a session, without moving the selection: `git status` through
        `model.changes.parse_status`, `transcripts.touched_paths`, `split_groups`, the counts of `git diff
        --numstat HEAD` (`parse_numstat`; an untracked file's line count up to the cap), and a stated note for a
        folder that is not a repository, a repository with no commit, or an unreadable transcript."""
        return (await self._read(row))[0]                                    # the panel; the counts are refresh's

    async def file_diff(self, row: Row, path: str) -> FileDiffState:
        """One file's lines: `confine`, then `git diff HEAD -- <path>` through
        `model.difftext.parse_diff`, or `fs.read_text` through `untracked_as_added` for an untracked file, capped
        by `cap_lines`; a binary file, a conflict or a submodule is named with its status and not drawn. A file
        that is not there, or cannot be read, is refused in the app's words (`model.paths.unreadable`)."""
        try:
            return await self._lines.read(row, path, self._status)           # the lines, or a note
        except OSError as error:                                             # gone since the status, unreadable
            raise unreadable(path, error) from None                          # never the system's raw words

    async def status(self, row: Row) -> StatusReport | None:
        """What `git status` says of the row's checkout now, with the Diff tab's own line (one bounded call): the
        branch, how far it is ahead of its upstream, every changed file. None outside a repository, and where git is
        not asked (the Diff tab says why); a git that fails, or prints what does not parse, raises `RuntimeError` with
        git's words (the Files tree's marks and its branch: the tree says a failure, never an unmarked tree in
        silence)."""
        where = await self._locator.locate(row)                              # the root, its git directory
        if unsaid(where) == UNREAD:                                          # git failed: its words
            raise Failed(where.problem or problem(UNREAD))                   # said
        return await self._status(where) if where.git_dir is not None else None  # every change, or nothing to mark

    async def on_disk(self, row: Row, path: str) -> bool:
        """True when `path` (relative to `root(row)`, confined already) names something on disk now. `confine`
        accepts a path that is not there (a deleted file's diff is still read); a clicked path is refused when it
        is not there (`usecases.links`)."""
        try:
            await self._fs.resolve(posixpath.join((await self._locator.locate(row)).root, path))  # links followed
        except OSError:                                                      # not there, or a loop of links
            return False                                                     # nothing to open
        return True                                                          # there

    async def nested_holder(self, row: Row, path: str) -> str | None:
        """The one folder directly under `shown_folder(row)` that holds `path` (relative, folded by
        `model.paths.nested_path`), by its name; None when none does, when two different files or more do, or past
        `NESTED_MOST` folders (`model.paths.one_holder`). One look on disk (`fs.folders_holding`) and no git process:
        confining what it found is the caller's (`usecases.links`). Raises `OSError` as the disk does."""
        found = await self._fs.folders_holding(self.shown_folder(row), path, NESTED_MOST)  # one thread, one scan
        return None if found is None else one_holder(found)                  # exactly one file, else none

    def counts(self, row: Row) -> Counts | None:
        """The row's `+n,-n` as last computed: the first group's sums (`model.changes.sum_counts`), None when
        not computed yet or not a repository."""
        return self._counts.get(row.key)                                     # cached by `refresh`

    async def refresh(self, row: Row) -> None:
        """Compute the row's groups and counts again with one bounded status call; `hub.put("panels.diff", …)`
        when the row is the selected one. Called on the watcher's events for the selected row and by
        `Sessions` on a slower tick for the others."""
        generation = self._generation                                        # a follow during the read drops it
        panel, counts = await self._read(row)                                # the groups, the counts
        self._counts[row.key] = counts                                       # the row's `+n,-n` from now on
        if row.key == self._hub.view.selected and generation == self._generation:  # still the selected row's
            self._hub.put("panels.diff", panel)                              # the Diff tab, pushed

    async def polled(self, row: Row | None) -> None:
        """`Sessions.on_selected`'s listener, after every poll, which read the selected conversation on: once the session's
        tools have written more files than at the tab's last read, the tab is read again. A file is the session's from the
        answer to its tool's call on, and that may come after the file's own change was read (a hook runs in between).
        Nothing is read here otherwise, nor while the tab's first read is under way: that one knows them."""
        followed = self._followed                                            # the row whose tab is drawn
        if row is None or followed is None or row.key != followed.key:       # none, or it moves just now
            return                                                           # its own first read says it
        wrote = self._transcripts.wrote(row)                                 # as the poll read them
        if self._wrote.get(row.key, wrote) != wrote:                         # one more came back since
            await self._refreshed(row)                                       # the panel and the counts

    def let_go(self) -> None:
        """The selection is moving: forget the followed row and push the empty Diff tab at once, as
        `follow(None)` does. Synchronous, no read; the watcher is not stopped here (`_stop` awaits: the next
        `follow` stops it, or keeps it on the same roots), and a read still under way for the old row pushes
        nothing afterwards (the generation moved)."""
        self._generation += 1                                                # every read begun before is dropped
        self._followed = None                                                # no row's note is added to a panel
        self._hub.put("panels.diff", None)                                   # nothing of the old row is drawn

    async def follow(self, row: Row | None) -> None:
        """The selected row changed, or its `cwd` did: stop the watcher, locate the checkout, then the
        first read and its push (`refresh`), never waiting for the watcher: it starts beside the read, in a kept
        task (`watch.start`, on the checkout minus the hidden folders plus its git directory). When
        the start ends, what may have changed meanwhile is read again (the Diff tab, and the tree through an empty
        batch), then each batch is read and fed. If the watcher cannot start (`WatchUnavailable`) a slow poll on
        the clock takes over, for the tab and the tree, the panel's notes say so, and the watch is tried again. With None, stop and empty the panel. Overtaken by a
        `let_go` during its awaits, it roots nothing, and a start that answers late is closed. A watcher that runs
        (or is starting) on the very roots the row's checkout has is KEPT: the row is followed from it, its first
        read pushed, no helper started again (a move to another session in the same checkout, a rename)."""
        async with self._following:                                          # two polls never root two watchers
            self._generation += 1                                            # reads started before are dropped
            generation = self._generation                                    # this call's own
            where = None if row is None else await self._locator.locate(row)  # the checkout to watch
            kept = where is not None and self._watching(where)               # already watched: no helper again
            if not kept:                                                     # another checkout, or nothing
                await self._stop()                                           # the old watcher, or the slow poll
            if generation != self._generation:                               # let go meanwhile: a later follow roots
                return                                                       # nothing rooted, nothing pushed
            self._followed, read = row, None                                 # rooted on it from now on
            if row is None:                                                  # nothing selected
                self._hub.put("panels.diff", None)                           # no Diff tab
                return                                                       # nothing to watch
            if kept:                                                         # the same roots
                self._serving = generation                                   # it serves this follow now
            else:                                                            # a watcher of its own
                read = asyncio.get_running_loop().create_future()            # the first read's end, for the task
                self._start(row, _roots(where), generation, read)            # starting beside the first read
        try:
            await self.refresh(row)                                          # the panel and the counts, at once
        finally:                                                             # read, failed or cancelled
            if read is not None and not read.done():                         # once
                read.set_result(None)                                        # the start may go on

    def _watching(self, where: Checkout) -> bool:
        """True when the watcher that runs (or is starting) watches exactly `where`'s roots; False with no watcher,
        under the slow poll, or on other roots."""
        alive = self._task is not None and not self._task.done()             # a watcher, not ended
        return alive and self._roots is not None and _roots(where) == self._roots  # on the very same roots

    async def _stop(self) -> None:
        """Stop the watcher's consumer (its stream closes the watcher) and the slow poll; forget the note."""
        task, self._task, self._roots = self._task, None, None               # nothing rooted
        self._end_poll()                                                     # the slow poll, and its tries
        if task is not None:                                                 # a consumer runs
            task.cancel()                                                    # its stream closes the watcher
            await asyncio.wait([task])                                       # ended before another starts

    def _end_poll(self) -> bool:
        """The slow poll withdrawn, its note and its next try with it; whether there was one."""
        poll, self._poll, self._watch_note, self._lost = self._poll, None, None, None  # none pending
        if poll is not None:
            poll.cancel()
        return poll is not None

    def _start(self, row: Row, roots: list[str], generation: int, read: asyncio.Future) -> None:
        """The kept task that watches the checkout minus the hidden folders, and its git directory (a commit
        changes the diff); `_stop` cancels it, which ends a helper still starting."""
        self._roots, self._serving = roots, generation                       # the git directory is a root of its own
        self._task = asyncio.get_running_loop().create_task(self._watched(row, self._roots, read))  # beside

    async def _watched(self, row: Row, roots: list[str], read: asyncio.Future) -> None:
        """Start the watcher; once it answered and the first read is done, read again what may have changed
        meanwhile, then consume the batches, for the row followed now (a follow that kept it moved it on).
        Overtaken (the generation moved and no follow kept it) it closes the stream: nothing is rooted. A start
        that fails hands over to the slow poll (said in the tab, read again the same way); one under that poll that fails
        changes nothing, and one that works ends the poll and its note."""
        try:
            stream = await self._watch.start(roots, HIDDEN_FOLDERS)          # the helper counts and builds
        except Exception as error:                                           # noqa: BLE001 — any failure (a cancel goes on)
            await read                                                       # after the first read's push
            if self._poll is not None:                                       # a watch tried again: no better
                self._roots = None                                           # the poll goes on, its note stands
                return
            if self._serving == self._generation:                            # still the followed row's
                self._fall_back(self._followed or row, _unavailable(error))  # the slow poll, its note
                await self._caught_up(self._followed or row, self._serving)  # said at once
            return                                                           # nothing to consume
        try:
            await read                                                       # the first read pushed first
            if self._serving != self._generation:                            # let go, or another follow
                self._roots = None                                           # ending: no follow may keep it now
                return                                                       # closed below: nothing rooted
            if self._end_poll():                                             # it was lost, and is back
                self._log.event("watch.back", session=row.key)
            await self._caught_up(self._followed or row, self._serving)      # what changed while it started
            await self._consume(row, stream)                                 # each batch from now on
        finally:                                                             # every way out, cancellation included
            await stream.aclose()                                            # its helper ends

    async def _caught_up(self, row: Row, generation: int) -> None:
        """Read the Diff tab again and push it with a moved `version` only when it differs from the tab shown (a
        re-read that finds nothing pushes nothing: the page would fetch the lines twice); then hand the tree an
        empty batch, which reads its marks and every listed directory again. A failure is logged."""
        try:
            panel, counts = await self._read(row)                            # with the version as it is
        except Exception as error:                                           # noqa: BLE001 — the watcher still starts
            self._log.event("diff.refresh.failed", session=row.key, error=f"{type(error).__name__}: {error}")
        else:                                                                # read
            self._counts[row.key] = counts                                   # the row's `+n,-n` from now on
            ours = row.key == self._hub.view.selected and generation == self._generation  # still the selected row's
            if ours and panel != self._hub.state()["panels"]["diff"]:        # something changed meanwhile
                self._version += 1                                           # a file's lines may have too
                self._hub.put("panels.diff", {**panel, "version": self._version})  # pushed
        if self._feed is not None and generation == self._generation:      # the tree listens
            try:
                await self._feed(row, ())                                    # everything listed, read again
            except Exception as error:                                       # noqa: BLE001 — another use case's failure
                self._log.event("diff.feed.failed", session=row.key, error=f"{type(error).__name__}: {error}")

    def _fall_back(self, row: Row, error: WatchUnavailable) -> None:
        """The slow poll takes over from the watcher, for the tab and the tree; the panel's notes say so."""
        self._log.event("watch.unavailable", session=row.key, error=str(error))  # said in the log too
        said = lost(str(error), self._hub.host)                              # in plain words; the watcher's on hover
        self._watch_note = problem(said.message, said.raw, kind="watch")
        self._lost = (self._roots, self._clock.monotonic()) if said.again and self._roots else None  # worth a try
        self._roots = None                                                   # no watcher runs: none to keep
        self._poll = self._clock.every(COUNTS_TICK_S, lambda: self._ticked(self._followed or row))  # on the clock

    async def _ticked(self, row: Row) -> None:
        """One slow tick: the panel and the tree read again (anything may have changed); then, about every
        `WATCH_AGAIN_S` while a window is visible and no try is under way, the watch tried again in the kept task."""
        await self._on_batch(row, ())
        now = self._clock.monotonic()
        busy = self._task is not None and not self._task.done()              # a try takes its time: one at once
        if self._lost is None or busy or not self._looked_at or self._serving != self._generation \
                or now - self._lost[1] < WATCH_AGAIN_S:                      # not worth it, not now, or not yet
            return
        self._lost = (self._lost[0], now)                                    # the next one, from here
        read = asyncio.get_running_loop().create_future()
        read.set_result(None)                                                # the tab stands already
        self._start(row, self._lost[0], self._generation, read)
    async def _consume(self, row: Row, stream) -> None:
        """Each batch: the panel read again, then the tree fed. A watcher that stops on its own, or whose stream
        fails in any other way, hands over to the slow poll (a cancellation goes on)."""
        try:
            async for batch in stream:                                       # one debounced batch at a time
                await self._on_batch(self._followed or row, batch)           # the row followed now; the tree too
        except Exception as error:                                           # noqa: BLE001 — stopped, or failed otherwise
            self._fall_back(self._followed or row, _unavailable(error))      # the slow poll
            await self._refreshed(self._followed or row)                     # the note shown at once

    async def _refreshed(self, row: Row) -> None:
        """`refresh` from the watcher or the slow poll: a file's content may have changed, so the panel's stamp
        moves (an edit that keeps the counts still reaches the page's lines); a failure is logged, and the next
        batch or tick reads again."""
        self._version += 1                                                   # the lines shown may be stale
        try:
            await self.refresh(row)                                          # the panel and the counts
        except Exception as error:                                           # noqa: BLE001 — a bug must not stop the watcher
            self._log.event("diff.refresh.failed", session=row.key, error=f"{type(error).__name__}: {error}")

    async def _on_batch(self, row: Row, batch: Sequence[FsEvent]) -> None:
        """One batch: `refresh`, then the feed. A failure of either is logged; the watcher goes on."""
        await self._refreshed(row)                                           # the panel and the counts
        if self._feed is not None:                                           # the tree listens
            try:
                await self._feed(row, batch)                                 # the same batch
            except Exception as error:                                       # noqa: BLE001 — another use case's failure
                self._log.event("diff.feed.failed", session=row.key, error=f"{type(error).__name__}: {error}")

    async def _read(self, row: Row) -> tuple[DiffPanel, Counts | None]:
        """The row's panel and its counts (None when not a repository, git failed, or the transcript is unread)."""
        where = await self._locator.locate(row)                              # the root, its spelling, its git directory
        kept = self._counts.get(row.key) if where.picked else None           # a pick never moves the row's
        touched, notes = await self._touched(row, where)                     # the session's paths; what was not read
        if self._followed is not None and row.key == self._followed.key and self._watch_note is not None:
            notes.append(self._watch_note)                                   # the slow poll, said in the tab
        if (said := unsaid(where)) is not None:                              # not a repository, not asked, or failed
            return self._unreported(where, touched, notes, said), kept       # the touched paths by name
        try:
            report = await self._status(where)                               # every change of the checkout
            entries = await self._counted(where, report)                     # with their numbers
        except (Failed, OSError) as error:                                  # git failed, or printed nonsense
            notes.append(error.problem if isinstance(error, Failed) else problem("git cannot run", str(error)))
            return self._unreported(where, touched, notes, UNREAD), kept     # the touched paths by name
        if report.no_commit:                                                 # nothing to compare against
            notes.append(problem("the repository has no commit yet: every file is shown as added"))
        found = split_groups(entries, touched or frozenset(), where.root, self._hub.host)  # the Diff tab's two groups
        panel = DiffPanel(label=_label(report, len(entries)), first=[_file_state(e) for e in found.first],
                          listed=list(found.listed), second=[_file_state(e) for e in found.second],
                          counts=self._counts_state(sum_counts(found.first)), notes=notes, version=self._version,
                          shown={"lines": DIFF_SHOWN_LINES, "filter_from": DIFF_FILTER_FROM})  # the bounds, pushed
        if not self._transcripts.tells_files(row):                           # nobody says which are the session's
            panel["untold"] = True                                           # no change is called another's
        return panel, kept if where.picked else None if touched is None else sum_counts(found.first)  # unread: unknown

    @staticmethod
    def _counts_state(counts: Counts) -> CountsState:
        """A group's sums as the page takes them."""
        return CountsState(added=counts.added, removed=counts.removed)       # `+n,-n`

    def _unreported(self, where: Checkout, touched: frozenset[str] | None, notes: list[Problem],
                    label: str) -> DiffPanel:
        """A panel with no change to show: the touched paths listed by name, and why (never silent)."""
        listed = split_groups((), touched or frozenset(), where.root, self._hub.host).listed  # inside, then outside
        said = label == NOTHING                                              # the summary already says «not a repository»
        reason = [where.problem] if where.problem is not None and not said else []  # git failed: said once
        panel = DiffPanel(label=label, first=[], listed=list(listed), second=[], counts=CountsState(added=0, removed=0),
                          notes=reason + notes, version=self._version,       # said, never an empty panel
                          shown={"lines": DIFF_SHOWN_LINES, "filter_from": DIFF_FILTER_FROM})  # the bounds, pushed
        return panel if where.closed is None else {**panel, "raw": where.closed}  # git is not run there: why, on hover

    async def _touched(self, row: Row, where: Checkout) -> tuple[frozenset[str] | None, list[Problem]]:
        """The files that the file tools of the row's conversations and subagents wrote, respelled onto the root (None when
        they could not be read, or its CLI names none), and the notes: what could not be read, the first line that did not
        parse."""
        notes: list[Problem] = []                                            # what could not be read
        root, host = where.root, self._hub.host                              # as git prints it; whose paths these are
        try:
            found = await self._transcripts.touched_paths(row, where.written)  # spelled as the transcripts write
            touched = None if found is None else frozenset(
                p for p in respelled(found, where.written, root, host)       # onto the root git prints;
                if not where.picked or is_inside(root, p, host))             # under a pick, inside it
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            touched = None                                                   # not known: no group is the session's
            notes.append(problem("the transcript could not be read", str(error), kind="transcript"))  # raw on hover
        self._wrote[row.key] = self._transcripts.wrote(row)                  # as this read knows them (`polled`)
        bad = self._transcripts.problem(row)                                 # a line that did not parse
        return touched, notes + ([bad] if bad is not None else [])           # said in the tab

    async def _status(self, where: Checkout, *paths: str) -> StatusReport:
        """`git status` of the checkout (or of `paths` only), parsed; `Failed` with the raw output otherwise."""
        ran = await self._locator.ask(where, *_STATUS, *(("--", *map(literal, paths)) if paths else ()))  # bounded
        if ran.code != 0 or ran.cut:                                         # failed, timed out or overlong
            raise Failed(git_problem("status", ran))                        # with git's words
        try:
            return parse_status(ran.stdout)                                  # the records
        except ValueError as error:                                          # a record of another shape
            raise Failed(problem(str(error), ran.stdout.decode("utf-8", "replace"))) from error

    async def _counted(self, where: Checkout, report: StatusReport) -> list[FileEntry]:
        """Each entry with its numbers: `git diff --numstat HEAD` for tracked files (a binary file is named, not
        drawn); an untracked file's (or, with no commit yet, every file's) lines read up to the caps."""
        numstat = {} if report.no_commit else await self._numstat(where)     # no HEAD: nothing to count against
        budget, out = DIFF_TAB_MAX_BYTES, []                                 # the tab's cap on what is read
        for entry in report.entries:                                         # in git's order
            if entry.path in numstat and numstat[entry.path] is None:        # `-\t-`: a binary file
                out.append(replace(entry, status=Status.BINARY, drawable=False))  # named, not drawn
            elif entry.path in numstat:                                      # tracked, with its numbers
                out.append(replace(entry, counts=numstat[entry.path]))       # `+n,-n`
            elif entry.drawable and (entry.status is Status.UNTRACKED or report.no_commit):  # every line added
                counted, budget = await self._added(where.root, entry, budget)  # read up to the caps
                out.append(counted)                                          # with its lines counted, or named binary
            else:                                                            # no numbers (a conflict, a submodule)
                out.append(entry)                                            # as git says
        return out                                                           # in git's order

    async def _numstat(self, where: Checkout) -> dict[str, Counts | None]:
        """`git diff --numstat HEAD`, parsed; `Failed` with the raw output otherwise."""
        ran = await self._locator.ask(where, *_NUMSTAT)                      # every tracked change's numbers
        if ran.code != 0 or ran.cut:                                         # failed, timed out or overlong
            raise Failed(git_problem("diff --numstat", ran))                # with git's words
        try:
            return dict(parse_numstat(ran.stdout))                           # path → counts
        except ValueError as error:                                          # a record of another shape
            raise Failed(problem(str(error), ran.stdout.decode("utf-8", "replace"))) from error

    async def _added(self, root: str, entry: FileEntry, budget: int) -> tuple[FileEntry, int]:
        """An untracked file with its lines counted, read (confined) up to the per-file cap and what is left of the
        tab's, and the budget left; a binary file named, not drawn; no numbers when it cannot be read, or not whole, or
        when its text would have to be fetched first (`FsReader.away`): this runs by itself, on every change of the
        checkout."""
        if entry.path.endswith("/") or budget <= 0:                          # a folder reported whole; the cap spent
            return entry, budget                                             # no numbers
        try:
            real = posixpath.join(root, await self._locator.confine(root, entry.path))  # never a link out of the checkout
            if await self._fs.away(real):                                    # nobody asked for it
                return entry, budget                                         # listed; its lines once it is opened
            text, cut = await self._fs.read_text(real, min(DIFF_MAX_BYTES, budget))  # bounded
        except BinaryFile:                                                   # not text
            return replace(entry, status=Status.BINARY, drawable=False), budget  # named, not drawn
        except (OSError, OutsideRoot):                                       # gone since, unreadable, or outside
            return entry, budget                                             # no numbers
        spent = len(text.encode("utf-8", "surrogateescape"))                 # what the tab's cap loses
        if cut:                                                              # its beginning alone was read
            return entry, budget - spent                                     # no number: a part's is not the file's
        return replace(entry, counts=Counts(len(untracked_as_added(text)), 0)), budget - spent  # every line added
