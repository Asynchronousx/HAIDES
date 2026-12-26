"""A directory tree → debounced change events. With `_watch_helper`, the only importer of `watchfiles` (guard).

The vocabulary is `model.tree.FsEvent`: a rename arrives as one `added` and one `deleted`.

The recursive watch is built in a helper process (`ade.adapters._watch_helper`), never on the backend's
loop: building it walks the whole tree and holds the interpreter's lock while it does (17.8 s on a home folder,
0.6–1.2 s on a project; a worker thread was measured 219 ms late on 20,200 folders). `start` runs the helper with the
app's own interpreter (packaged, the app itself: `self_exec.helper_argv`), waits at most
`WATCH_START_MAX_S` for its first line, kept with the loop's own clock, and returns the stream of its batches; a tree
over `WATCH_MAX_DIRS` folders (a home, the root), a helper not ready in time, or one that cannot start or ends early
raise `WatchUnavailable`, and the slow poll takes over. Closing the stream (or cancelling the start) ends the helper;
the helper also ends by itself when its input closes, so none outlives the backend.

Everything under the roots is watched; a path under an ignored folder is dropped from the events. A path
is judged against the deepest root that holds it, so a git directory given as its own root keeps its events even
though `.git` is ignored inside the checkout.
"""
from __future__ import annotations

import asyncio                                                               # the bound on the start
import json                                                                  # the helper's lines
import os                                                                    # absolute roots
from pathlib import Path                                                     # where the package lies
from typing import AsyncIterator, Callable, Collection, Iterable, Sequence   # the stream, its inputs; the host's start

from watchfiles import Change                                                # added, modified, deleted

from ade.adapters._process import Failed, Streamed, stream                   # the one streamed run
from ade.adapters.self_exec import helper_argv                               # the helper's line, from source or packaged
from ade.model.path_form import LINUX, inner                                 # whose paths; the one form of a path
from ade.model.settings import WATCH_MAX_DIRS, WATCH_START_MAX_S             # the folder bound; the start's bound
from ade.model.tree import ADDED, DELETED, MODIFIED, FsEvent                 # one change

_PACKAGE_PARENT = str(Path(__file__).resolve().parents[2])                   # the folder `ade` lies in: `-m` finds it
_KINDS = {Change.added: ADDED, Change.modified: MODIFIED, Change.deleted: DELETED}  # the backend's ints → ours
_ORDER = {ADDED: 0, MODIFIED: 1, DELETED: 2}                                 # a stable order inside a batch
_SHOWN = 200                                                                 # characters of an odd line in a message


class WatchUnavailable(RuntimeError):
    """The watcher cannot start or stopped (the system's watch limit, a tree over the bound, a helper not ready in
    time or gone): the slow poll takes over and the tab says so."""


def _parts(path: str) -> tuple[str, ...]:
    """A path's segments, empty ones dropped."""
    return tuple(part for part in path.split("/") if part)                   # `a//b/` → (a, b)


def _kept(path: str, roots: Sequence[str], ignored: Collection[tuple[str, ...]]) -> bool:
    """False when `path`, read from the deepest root that holds it, lies in (or is) an ignored folder; an ignored
    entry may have several segments (`.claude/worktrees`)."""
    holders = [root for root in roots if path == root or path.startswith(root.rstrip("/") + "/")]  # roots holding it
    rel = _parts(path[len(max(holders, key=len)):]) if holders else _parts(path)  # from the deepest one
    return not any(rel[i:i + len(seq)] == seq for seq in ignored for i in range(len(rel) - len(seq) + 1))


def _filtered(events: Iterable[FsEvent], roots: Sequence[str], ignored: Collection[tuple[str, ...]]) -> tuple[FsEvent, ...]:
    """One batch: duplicates merged, ignored paths dropped, ordered by path then kind (the fake uses it too)."""
    kept = {event for event in events if _kept(event.path, roots, ignored)}  # a set merges repeats
    return tuple(sorted(kept, key=lambda event: (event.path, _ORDER[event.kind])))  # stable for the reader


def _prepared(roots: Sequence[str], ignored: Collection[str],
              host: str = LINUX) -> tuple[list[str], list[tuple[str, ...]]]:
    """The roots made absolute, in the one form of `host`'s paths, and the ignored folders split into segments (the
    fake uses it too)."""
    return [inner(os.path.abspath(root), host) for root in roots], [p for p in map(_parts, ignored) if p]  # as compared


def _answer(raw: bytes) -> object:
    """One line of the helper as JSON; `WatchUnavailable` for a line that is not."""
    try:
        return json.loads(raw)                                               # an object or a list
    except ValueError as error:                                              # not JSON
        raise WatchUnavailable(f"the watcher printed something else: {raw[:_SHOWN]!r}") from error


def _batch(raw: bytes, roots: Sequence[str], ignored: Collection[tuple[str, ...]],
           host: str = LINUX) -> tuple[FsEvent, ...]:
    """One batch line, its paths in the one form of `host`'s, filtered and ordered; `WatchUnavailable` for the helper's
    `unavailable` line or a line of another shape."""
    value = _answer(raw)                                                     # parsed
    if isinstance(value, dict) and isinstance(value.get("unavailable"), str):  # it stopped, and says why
        raise WatchUnavailable(value["unavailable"])                         # in its words
    try:
        return _filtered((FsEvent(_KINDS[Change(c)], inner(p, host)) for c, p in value), roots, ignored)  # ours
    except (TypeError, ValueError, KeyError) as error:                       # not a list of [change, path]
        raise WatchUnavailable(f"the watcher printed something else: {raw[:_SHOWN]!r}") from error


class _Batches:
    """The stream `start` returns: each non-empty batch of the helper. Closing it, before or after its first batch,
    ends the helper (an async generator closed before its first step would never run its `finally`)."""

    def __init__(self, child: Streamed, roots: list[str], ignored: list[tuple[str, ...]], host: str = LINUX):
        """Ready: the helper said so."""
        self._child, self._roots, self._ignored, self._open = child, roots, ignored, True  # its helper, its filter
        self._host = host                                                    # whose paths it says

    def __aiter__(self) -> "_Batches":
        """Itself."""
        return self                                                          # one pass

    async def __anext__(self) -> tuple[FsEvent, ...]:
        """The next non-empty batch; `WatchUnavailable` (the helper ended) when it stopped on its own."""
        while self._open:                                                    # until closed
            try:
                raw = await self._child.line()                               # the next line, as it comes
                if raw is None:                                              # it ended on its own
                    raise WatchUnavailable(f"the watcher ended by itself{_words(self._child)}")
                batch = _batch(raw, self._roots, self._ignored, self._host)  # filtered
            except WatchUnavailable:                                         # it stopped, or said something else
                await self.aclose()                                          # ended before it is said
                raise                                                        # as it came
            except Failed as error:                                          # a line past the bound
                await self.aclose()                                          # ended before it is said
                raise WatchUnavailable(str(error)) from error                # the slow poll takes over
            if batch:                                                        # something left after the filter
                return batch                                                 # one batch
        raise StopAsyncIteration                                             # closed

    async def aclose(self) -> None:
        """End the helper, once; reaped."""
        if self._open:                                                       # not yet
            self._open = False                                               # no more batches
            await self._child.end()                                          # input, terminate, kill: reaped


def _words(child: Streamed) -> str:
    """`: <what it wrote on stderr, its last line>`, or nothing."""
    said = child.said()                                                      # its words
    return f": {said.splitlines()[-1]}" if said else ""                      # the last line says why


class FsWatch:
    """Watches folders recursively, through a helper process."""

    def __init__(self, max_dirs: int = WATCH_MAX_DIRS, start_max_s: float = WATCH_START_MAX_S,
                 start: Callable | None = None, host: str = LINUX):
        """The bounds: folders a watch takes, seconds a helper has to be ready (a test gives small ones). `start`: the
        host's own start of the helper (`adapters.hosted`; None: `_process.stream`); `host`: whose paths these are."""
        self._max_dirs, self._start_max_s = max_dirs, start_max_s            # the settings' bounds, by default
        self._start, self._host = start or stream, host                      # how the helper starts; its paths

    async def start(self, roots: Sequence[str], ignored: Collection[str]) -> AsyncIterator[tuple[FsEvent, ...]]:
        """Start a helper on `roots` and wait for it to be ready, at most `start_max_s` by the loop's clock; then
        batches of events, each after the trailing-edge debounce of `model.settings.WATCH_DEBOUNCE_MS`. A path under
        a folder named in `ignored` is filtered out of the events, not left unwatched. Raises `WatchUnavailable` when
        the watcher cannot start: no root, a tree over `max_dirs` folders, a helper that cannot start, is not ready
        in time, or ends early. Closing the stream (`aclose`) or cancelling the start ends the helper."""
        absolute, segments = _prepared(roots, ignored, self._host)           # as compared
        if not absolute:                                                     # nothing to watch
            raise WatchUnavailable("no folder to watch")                     # stated
        argv = [*helper_argv("watch"), "--max-dirs", str(self._max_dirs), *absolute]  # `-m`, or the app itself
        try:
            child = await self._start(argv, _PACKAGE_PARENT, None)           # started, its lines read as they come
        except OSError as error:                                             # the interpreter cannot start
            raise WatchUnavailable(f"the watcher's helper cannot start: {error}") from error
        try:
            await self._ready(child, absolute)                               # its first line
        except BaseException:                                                # refused, late, gone or cancelled
            await child.end()                                                # never left behind
            raise                                                            # as it came
        return _Batches(child, absolute, segments, self._host)               # watching from now on

    async def _ready(self, child: Streamed, absolute: list[str]) -> None:
        """Wait for the helper's first line; `WatchUnavailable` unless it says it is ready."""
        try:
            raw = await asyncio.wait_for(child.line(), self._start_max_s)    # the loop's own clock
        except TimeoutError:                                                 # still counting or building
            raise WatchUnavailable(f"the watcher was not ready within {self._start_max_s:g} s on {absolute}") from None
        except Failed as error:                                              # a line past the bound
            raise WatchUnavailable(str(error)) from error
        if raw is None:                                                      # it ended before a word
            raise WatchUnavailable(f"the watcher ended before it was ready{_words(child)}")
        value = _answer(raw)                                                 # parsed
        if isinstance(value, dict) and isinstance(value.get("unavailable"), str):  # refused, and says why
            raise WatchUnavailable(value["unavailable"])                     # in its words
        if value != {"ready": True}:                                         # another answer
            raise WatchUnavailable(f"the watcher printed something else: {raw[:_SHOWN]!r}")
