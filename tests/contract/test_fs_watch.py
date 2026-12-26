"""Contract of `adapters.fs_watch`, in `tmp_path`. Each event is waited for with a generous
bound and its kind and path are asserted, never how fast it came. The fake filters by the same rule.

The watcher is started with `await start(…)` (its helper process builds the recursive watch, and the start returns
once it is ready), never built on the loop. The helper's own contract (the bound, the time, its end) is
`tests/contract/test_watch_helper.py`.
"""
import asyncio                                                               # the stream

import pytest                                                                # expected errors

from ade.adapters import host                                                # what the system itself adds
from ade.adapters.fs_watch import FsWatch, WatchUnavailable                  # under test
from ade.model.settings import HIDDEN_FOLDERS                                # .git, node_modules, …
from ade.model.tree import ADDED, DELETED, MODIFIED, FsEvent                 # the vocabulary
from tests.contract.test_pty_bridge import open_fds                          # this process's open descriptors
from tests.contract.test_watch_helper import none_left                       # no helper left behind
from tests.fakes.fs_watch import FakeFsWatch                                 # the same filter

BOUND_S = 10.0                                                               # generous: never a speed check
RECENT = {host.MACOS: {ADDED, MODIFIED}}                                     # of a file made just before the watch, the
                                                                             # second host tells the making again with its end


class Collected:
    """Every event a stream yields, gathered by a task until it is stopped."""

    def __init__(self, stream):
        """Start reading `stream` at once."""
        self.events: list[FsEvent] = []                                      # in arrival order
        self.stream = stream                                                 # closed by `stop`
        self.task = asyncio.ensure_future(self._read(stream))                # the consumer

    async def _read(self, stream) -> None:
        """Gather batches."""
        async for batch in stream:                                           # until cancelled
            self.events.extend(batch)                                        # flattened

    def kinds(self, path) -> set[str]:
        """The kinds seen for one path."""
        return {e.kind for e in self.events if e.path == str(path)}          # e.g. {added, modified}

    async def until(self, condition) -> None:
        """Wait for `condition` within the generous bound."""
        for _ in range(int(BOUND_S / 0.02)):                                 # bounded
            if condition():                                                  # seen
                return                                                       # done
            await asyncio.sleep(0.02)                                        # the watcher gets its turn
        assert condition(), f"not seen within {BOUND_S} s; events so far: {self.events}"

    async def stop(self) -> None:
        """Cancel the consumer and close the stream: its helper ends."""
        self.task.cancel()                                                   # the consumer stops
        with pytest.raises(asyncio.CancelledError):                          # the cancellation goes through
            await self.task
        await self.stream.aclose()                                           # as `Changes` closes it


def test_event_vocabulary(tmp_path):
    """A create is one `added`, a delete one `deleted`, a rename one `added` (new) and one `deleted` (old);
    nothing under a hidden folder reaches the stream, while an unfiltered watcher on the same tree does see it
    (so the test cannot pass vacuously). Would catch: a rename seen as a modification, a lost delete, or `.git`
    and `node_modules` churn flooding the tree. On the second host the system may tell a new file's making again when
    it goes (`RECENT`): `Tree` and `Changes` read the folder again for either, so nothing is drawn from it."""
    root = tmp_path.resolve() / "checkout"                                   # the session's folder
    for folder in ("src", ".git", "node_modules", ".claude/worktrees/w1"):   # visible and hidden folders
        (root / folder).mkdir(parents=True)                                  # made before watching
    (root / "src" / "old.txt").write_text("x", encoding="utf-8")             # to rename
    (root / "gone.txt").write_text("x", encoding="utf-8")                    # to delete
    hidden = [root / ".git" / "index.lock", root / "node_modules" / "pkg.js", root / ".claude/worktrees/w1/f.txt"]
    ends = lambda kinds: DELETED in kinds and kinds <= {DELETED} | RECENT.get(host.host(), set())  # its end told

    async def told(filtered, everything):
        """Each kind of change made, and what the two watchers tell of it."""
        for path in hidden:                                                  # churn in hidden folders first
            path.write_text("x", encoding="utf-8")
        (root / "new.txt").write_text("x", encoding="utf-8")                 # a create
        await filtered.until(lambda: ADDED in filtered.kinds(root / "new.txt"))
        await everything.until(lambda: all(ADDED in everything.kinds(p) for p in hidden))  # they did happen
        (root / "gone.txt").unlink()                                         # a delete
        await filtered.until(lambda: ends(filtered.kinds(root / "gone.txt")))
        (root / "src" / "old.txt").rename(root / "src" / "renamed.txt")      # a rename
        await filtered.until(lambda: filtered.kinds(root / "src" / "renamed.txt"))
        await filtered.until(lambda: filtered.kinds(root / "src" / "old.txt"))
        await filtered.stop(), await everything.stop()                       # both released
        assert ends(filtered.kinds(root / "src" / "old.txt"))                # the old name: one deleted
        assert filtered.kinds(root / "src" / "renamed.txt") == {ADDED}       # the new name: one added
        assert filtered.kinds(root / "new.txt") <= {ADDED, MODIFIED}         # a create, perhaps its write
        assert not [e for e in filtered.events if "/.git" in e.path or "node_modules" in e.path
                    or "/.claude/worktrees" in e.path]                       # nothing hidden got through

    async def run():
        filtered = Collected(await FsWatch().start([str(root)], HIDDEN_FOLDERS))  # the app's watcher
        everything = Collected(await FsWatch().start([str(root)], ()))       # the differential one
        try:
            await told(filtered, everything)                                 # the checks
        finally:                                                             # one that fails leaves no helper to the next
            await filtered.stop(), await everything.stop()                   # test: stopped here, whatever happened
        assert await none_left() == []                                       # both helpers ended

    asyncio.run(run())


def test_a_git_directory_given_as_its_own_root_keeps_its_events(tmp_path):
    """With the checkout and its git directory both as roots, a change in the git directory is kept
    (judged from its own root) while `node_modules` stays hidden. Would catch: a commit made in the pane never
    refreshing the diff because `.git` is hidden inside the checkout."""
    root = tmp_path.resolve() / "checkout"                                   # the session's folder
    (root / ".git").mkdir(parents=True), (root / "node_modules").mkdir()     # its git directory; a hidden folder

    async def run():
        seen = Collected(await FsWatch().start([str(root), str(root / ".git")], HIDDEN_FOLDERS))  # two roots
        (root / "node_modules" / "x.js").write_text("x", encoding="utf-8")   # hidden churn first
        (root / ".git" / "index").write_text("x", encoding="utf-8")          # a change git made
        await seen.until(lambda: ADDED in seen.kinds(root / ".git" / "index"))
        await seen.stop()                                                    # released
        assert not seen.kinds(root / "node_modules" / "x.js")                # still hidden

    asyncio.run(run())


def test_a_watcher_that_cannot_start_raises_at_once(tmp_path):
    """A root that does not exist (or no root at all) raises `WatchUnavailable` when the start is awaited, and no
    helper is left. Would catch: a tab that waits for events that can never come instead of falling back to the
    slow poll."""
    async def run():
        with pytest.raises(WatchUnavailable, match="cannot start"):          # the system refused
            await FsWatch().start([str(tmp_path / "absent")], HIDDEN_FOLDERS)
        with pytest.raises(WatchUnavailable, match="no folder"):             # nothing asked for
            await FsWatch().start([], HIDDEN_FOLDERS)
        assert await none_left() == []                                       # the refused helper ended

    asyncio.run(run())


def test_a_stopped_consumer_releases_the_watcher(tmp_path):
    """Breaking out of the stream and closing it ends the helper: its pipes leave this process's descriptor table
    and no child is left. Would catch: one helper (and its inotify descriptors) leaked per selected session."""
    async def run():
        table = open_fds                                                     # the open descriptors
        before = table()                                                     # the table before
        stream = await FsWatch().start([str(tmp_path)], ())                  # watching
        assert table() != before                                             # the helper's pipes are held
        (tmp_path / "a.txt").write_text("x", encoding="utf-8")               # one change
        async for _ in stream:                                               # its first batch
            break                                                            # the consumer stops
        await stream.aclose()                                                # as `Changes` closes it
        for _ in range(int(BOUND_S / 0.02)):                                 # bounded
            if table() == before:                                            # released
                break                                                        # done
            await asyncio.sleep(0.02)                                        # the loop closes the pipes
        assert table() == before and await none_left() == []                # nothing left open, no child

    asyncio.run(run())


def test_the_fake_filters_by_the_same_rule_and_can_be_unavailable(tmp_path):
    """The fake drops what the real one drops, orders a batch the same way, ends on `end`, and raises
    `WatchUnavailable` when told. Would catch: a test fed hidden-folder events the app never sees."""
    root = str(tmp_path)                                                     # a made-up checkout

    async def run():
        fake = FakeFsWatch()                                                 # no stream yet
        stream = await fake.start([root], HIDDEN_FOLDERS)                    # one stream
        fake.push(FsEvent(DELETED, f"{root}/b"), FsEvent(ADDED, f"{root}/.git/x"), FsEvent(ADDED, f"{root}/b"),
                  FsEvent(MODIFIED, f"{root}/a"))                            # one batch with a hidden event
        fake.end()                                                           # the stream ends
        batches = [batch async for batch in stream]                          # everything it yielded
        assert batches == [(FsEvent(MODIFIED, f"{root}/a"), FsEvent(ADDED, f"{root}/b"), FsEvent(DELETED, f"{root}/b"))]
        assert fake.watched == [((root,), HIDDEN_FOLDERS)]                   # recorded
        fake.unavailable = True                                              # the watch limit
        with pytest.raises(WatchUnavailable):                                # as the real one raises
            await fake.start([root], HIDDEN_FOLDERS)

    asyncio.run(run())
