"""A watcher that a test drives: `push` plays changes on disk, `end` closes every stream, `unavailable` stands for
the system's watch limit. Batches are filtered and ordered by the real watcher's own rule, so an event under a
hidden folder is dropped here exactly as it is there.

`start` has the real watcher's two steps: a start that can take time (`start_s`, a root's own in
`start_s_for`, the loop's own sleep; 0 by default, so every scene and test keeps its timing), that a test can hold
(`held`), fail (`fail`) or refuse over the bound of folders (`over_bound`); then the stream. Each start stands for a
helper process: `starts` counts them, `closes` the streams closed, `live` the helpers neither ended nor closed."""
from __future__ import annotations

import asyncio                                                               # one queue per stream; the start's time
from typing import AsyncIterator, Collection, Sequence                       # the stream, its inputs

from ade.adapters.fs_watch import FsWatch, WatchUnavailable, _filtered, _prepared  # the adapter; its two rules
from ade.model.settings import WATCH_MAX_DIRS                               # the bound, in the helper's words
from ade.model.tree import FsEvent                                           # one change


class FakeFsWatch:
    """`watched` holds every (roots, ignored) asked for, in order."""
    ADAPTER = FsWatch                                                        # checked against it

    def __init__(self):
        """No stream yet; a start takes no time."""
        self.watched: list[tuple[tuple[str, ...], tuple[str, ...]]] = []     # what was watched
        self.unavailable = False                                             # a test may hit the watch limit
        self.start_s = 0.0                                                   # seconds a start takes (0: none)
        self.start_s_for: dict[str, float] = {}                              # a first root's own start time
        self.held: asyncio.Event | None = None                               # every start waits for it when set
        self.fail: str | None = None                                         # a start that fails, in these words
        self.over_bound: set[str] = set()                                    # first roots over the bound of folders
        self.starts = self.closes = self.live = 0                            # helpers started, streams closed, alive
        self._streams: list[tuple[asyncio.Queue, list[str], list[tuple[str, ...]]]] = []  # open streams

    async def start(self, roots: Sequence[str], ignored: Collection[str]) -> AsyncIterator[tuple[FsEvent, ...]]:
        """The real watcher's two steps: a start that takes `start_s` (or its first root's own time), held while
        `held` is unset, then refused (the watch limit, `fail`, `over_bound`) or the stream of `push`'s batches."""
        absolute, segments = _prepared(roots, ignored)                       # as the real one compares
        if not absolute:                                                     # the real refusal
            raise WatchUnavailable("no folder to watch")                     # the same message
        self.watched.append((tuple(roots), tuple(ignored)))                  # recorded when asked
        self.starts, self.live = self.starts + 1, self.live + 1              # a helper starts
        try:
            await self._starting(absolute[0])                                # its time, its hold
        except BaseException:                                                # cancelled while starting
            self.live -= 1                                                   # the helper is ended with it
            raise                                                            # the cancellation goes on
        refusal = self._refusal(absolute[0])                                 # what the helper answered
        if refusal is not None:                                              # not ready
            self.live -= 1                                                   # it ended on its own
            raise WatchUnavailable(refusal)                                  # in its words
        queue: asyncio.Queue = asyncio.Queue()                               # this stream's batches
        self._streams.append((queue, absolute, segments))                    # open from now on
        return _Stream(self, queue)                                          # the stream

    async def _starting(self, root: str) -> None:
        """The start's own time and the test's hold; no await at all when there is neither."""
        if self.held is not None:                                            # a test holds it
            await self.held.wait()                                           # until set
        seconds = self.start_s_for.get(root, self.start_s)                   # this root's time
        if seconds:                                                          # some
            await asyncio.sleep(seconds)                                     # the loop's own clock

    def _refusal(self, root: str) -> str | None:
        """The words of a start that is refused, or None when the helper is ready."""
        if self.unavailable:                                                 # the watch limit, made up
            return "the watcher cannot start: made-up watch limit reached"   # made up
        if root in self.over_bound:                                          # too many folders under it
            return f"more than {WATCH_MAX_DIRS:,} folders under {root}: not watched"  # the helper's words
        return self.fail                                                     # a helper that failed, or None

    def push(self, *events: FsEvent) -> None:
        """Changes on disk: each open stream gets one batch, filtered and ordered, when anything is left."""
        for queue, roots, segments in self._streams:                         # every open stream
            batch = _filtered(events, roots, segments)                       # the real rule
            if batch:                                                        # something left
                queue.put_nowait(batch)                                      # delivered

    def end(self) -> None:
        """Close every stream: each iterator ends."""
        for queue, _, _ in self._streams:                                    # every open stream
            queue.put_nowait(None)                                           # the end
        self._streams = []                                                   # none open

    def push_failure(self, words: str) -> None:
        """Every open stream fails, as a helper that stops says it."""
        for queue, _, _ in list(self._streams):                              # each hears it
            queue.put_nowait(WatchUnavailable(words))

    def _closed(self, queue: asyncio.Queue) -> None:
        """A started stream ended or was closed: no longer fed; its helper ended."""
        self._streams = [s for s in self._streams if s[0] is not queue]      # no longer fed
        self.closes, self.live = self.closes + 1, self.live - 1              # the helper ended


class _Stream:
    """A started stream: the batches `push` plays until `end`; closing it, before or after its first batch, ends its
    helper once (an async generator closed before its first step would never run its `finally`)."""

    def __init__(self, fake: FakeFsWatch, queue: asyncio.Queue):
        """Open."""
        self._fake, self._queue, self._open = fake, queue, True              # its watcher, its batches

    def __aiter__(self) -> "_Stream":
        """Itself."""
        return self                                                          # one pass

    async def __anext__(self) -> tuple[FsEvent, ...]:
        """The next batch; the end once `end` was played or the stream was closed."""
        batch = await self._queue.get() if self._open else None              # nothing more once closed
        if isinstance(batch, WatchUnavailable):                              # it stopped, and says why
            await self.aclose()                                              # its helper ended
            raise batch
        if batch is None:                                                    # the end
            await self.aclose()                                              # its helper ended
            raise StopAsyncIteration                                         # the iterator ends
        return batch                                                         # one batch

    async def aclose(self) -> None:
        """End the helper, once."""
        if self._open:                                                       # not yet
            self._open = False                                               # closed
            self._fake._closed(self._queue)                                  # counted
