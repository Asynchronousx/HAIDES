"""The watcher never delays a selection: `Changes.follow` reads and
pushes the Diff tab at once, and starts the watcher beside it in a kept task. When the start ends, what may have
changed meanwhile is read again, the Diff tab and the tree both; a start overtaken by `let_go` or another `follow`
roots nothing and leaves no helper; a start that fails hands over to the slow poll with the tab's own note.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # three ways to fail

from ade.model.settings import COUNTS_TICK_S, HIDDEN_FOLDERS                 # the slow poll; what is not watched
from ade.model.tree import ADDED, FsEvent                                    # one change
from ade.model.view import select                                            # the shared selection
from tests.usecases.changes_rig import (NUMSTAT, OTHER, REV_PARSE, ROOT, STATUS, DiffRig, file_state,  # the rig
                                        located, ordinary, other_checkout, status, untracked)  # git's lines
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

READ = "Files and the Diff tab are read again every 10 s"                     # the tab's words for the slow poll
NOTE = f"the checkout cannot be watched: {READ}, and the watch is tried again every 60 s"
LARGE = f"this folder is too large to be watched: {READ}"                     # never tried again


async def settle() -> None:
    """Let the kept task take its turns (no time passes)."""
    for _ in range(20):                                                      # a start, a re-read, a feed
        await asyncio.sleep(0)                                               # one turn


def held_rig() -> DiffRig:
    """A checkout with one change; every start of the fake watcher held until the test releases it."""
    rig = DiffRig()                                                          # project-1
    rig.repository(ordinary(b"src/a.py"), numstat=b"3\t1\tsrc/a.py\x00")     # one change
    rig.watch.held = asyncio.Event()                                         # starts wait for it
    return rig                                                               # for the case


def recorded(rig: DiffRig) -> list:
    """What the tree's feed hears, as (row key, batch)."""
    fed: list = []                                                           # in order

    async def feed(row, batch):
        """`Tree.on_events`, recorded."""
        fed.append((row.key, tuple(batch)))                                  # who, what
    rig.changes.feed_to(feed)                                                # the launcher's wiring
    return fed                                                               # filled as it comes


def test_the_diff_tab_is_pushed_while_the_watcher_is_still_starting():
    # Catches: a selection whose Diff tab waits for the watcher's start (0.6–1.2 s on a project, 17.8 s on the home,
    # with nothing served meanwhile).
    async def body():
        rig = held_rig()
        row = rig.session()
        rig.select(row)
        await asyncio.wait_for(rig.changes.follow(row), 1.0)                 # returns: the start is still held
        assert rig.diff_panel()["second"] == [file_state("src/a.py", "modified", 3, 1)]  # pushed at once
        await settle()                                                       # the kept task asks for the start
        assert (rig.watch.starts, rig.watch.live) == (1, 1)                  # asked, still starting
        rig.watch.held.set()                                                 # ready now
        await settle()
        assert rig.watch.watched == [((ROOT, f"{ROOT}/.git"), HIDDEN_FOLDERS)]  # the checkout and its git directory
        rig.git.answer(*STATUS, stdout=status(ordinary(b"src/a.py"), ordinary(b"src/b.py")))  # a file changed
        rig.git.answer(*NUMSTAT, stdout=b"3\t1\tsrc/a.py\x001\t0\tsrc/b.py\x00")
        rig.watch.push(FsEvent(ADDED, f"{ROOT}/src/b.py"))                   # the watcher sees it
        await settle()
        assert [f["path"] for f in rig.diff_panel()["second"]] == ["src/a.py", "src/b.py"]  # read again
        await rig.changes.follow(None)                                       # nothing selected
        assert (rig.watch.closes, rig.watch.live) == (1, 0)                  # its helper ended
    asyncio.run(body())


def test_a_let_go_during_the_start_closes_the_late_stream_and_roots_nothing():
    # Catches: a watcher rooted on a row the person already left (its batches refreshing nothing, its helper alive).
    async def body():
        rig = held_rig()
        fed = recorded(rig)
        row = rig.session()
        rig.select(row)
        await rig.changes.follow(row)                                        # the start held
        rig.changes.let_go()                                                 # the selection moves
        pushes = len(rig.pushed)                                             # from here on
        rig.watch.held.set()                                                 # the late start answers
        await settle()
        assert (rig.watch.starts, rig.watch.closes, rig.watch.live) == (1, 1, 0)  # closed at once: no helper left
        rig.watch.push(FsEvent(ADDED, f"{ROOT}/src/c.py"))                   # no stream hears it
        await settle()
        assert len(rig.pushed) == pushes and fed == [] and rig.diff_panel() is None  # nothing rooted, nothing read
    asyncio.run(body())


def test_a_follow_during_the_start_cancels_it_and_ends_its_helper():
    # Catches: a start of the previous selection still counting and building (the home: 3 s, 17.8 s for real)
    # after the person moved on to another checkout, or its stream rooted beside the new one. (In the same checkout
    # the start is kept: `test_changes_kept_watcher.py`.)
    async def body():
        rig = held_rig()
        other_checkout(rig)                                                  # project-2 answers its own root
        a, b = rig.session(), rig.session("0000000b", cwd=OTHER)             # two sessions in two checkouts
        rig.select(a)
        await rig.changes.follow(a)
        await settle()                                                       # A's start asked, and held
        rig.select(b)
        await rig.changes.follow(b)                                          # B's: A's start is cancelled
        await settle()                                                       # B's start asked, and held
        assert (rig.watch.starts, rig.watch.live) == (2, 1)                  # A's helper ended, B's starting
        rig.watch.held.set()
        await settle()
        assert (rig.watch.starts, rig.watch.closes, rig.watch.live) == (2, 0, 1)  # one stream: B's
        await rig.changes.follow(None)
        assert rig.watch.live == 0                                           # none left
    asyncio.run(body())


def test_a_re_read_that_finds_nothing_neither_pushes_nor_moves_the_version():
    # Catches: the page fetching the tab's lines twice per selection (the version moved by a re-read that found
    # nothing), or no re-read at all when the start ends (what changed while it started never reaches the tab).
    async def body():
        rig = held_rig()
        fed = recorded(rig)
        row = rig.session()
        rig.select(row)
        await rig.changes.follow(row)                                        # the first read, pushed
        version, pushes = rig.diff_panel()["version"], len(rig.pushed)       # as the page has it
        reads = [c for c in rig.git.calls if c[1] == "status"]               # the status calls so far
        rig.watch.held.set()                                                 # ready
        await settle()
        again = [c for c in rig.git.calls if c[1] == "status"]               # after the re-read
        assert len(again) == len(reads) + 1                                  # read again once
        assert rig.diff_panel()["version"] == version and len(rig.pushed) == pushes  # nothing new: nothing pushed
        assert fed == [("0000000a", ())]                                     # the tree reads everything again
    asyncio.run(body())


@pytest.mark.parametrize("how", ["over the bound", "over the time", "a helper that dies"])
def test_a_start_that_fails_hands_over_to_the_slow_poll_with_the_tabs_note(how):
    # Catches: a folder over the bound (a home), a helper not ready in time or one that died leaving the tab
    # frozen, or saying it in other words than the tab already has.
    words = {"over the bound": None, "over the time": "the watcher was not ready within 5 s on ['/home/user/project-1']",
             "a helper that dies": "the watcher ended before it was ready"}[how]  # what the helper or the bound said

    async def body():
        rig = held_rig()
        rig.watch.held.set()                                                 # answers at once
        if words is None:                                                    # too many folders under the checkout
            rig.watch.over_bound = {ROOT}
        rig.watch.fail = words                                               # or another failure
        row = rig.session()
        rig.select(row)
        await rig.changes.follow(row)
        await settle()                                                       # the start fails meanwhile
        notes = rig.diff_panel()["notes"]
        rig.git.answer(*NUMSTAT, stdout=b"9\t1\tsrc/a.py\x00")               # the file changed again
        await rig.clock.advance(COUNTS_TICK_S)                               # one slow tick
        second = rig.diff_panel()["second"]
        await rig.changes.follow(None)
        return notes, second, rig.watch.live
    notes, second, live = asyncio.run(body())
    raw = words or f"more than 30,000 folders under {ROOT}: not watched"     # the helper's words for the bound
    said = NOTE if words else LARGE                                          # which of the two it is
    assert notes == [{"kind": "watch", "message": said, "raw": raw}]         # said, the why on hover
    assert second == [file_state("src/a.py", "modified", 9, 1)] and live == 0  # read again on the clock


def test_a_file_created_and_one_edited_during_the_start_reach_the_tree_and_the_diff(tmp_path):
    # Catches: changes made while the watcher started (no batch can carry them) missing from the Files tree and the
    # Diff tab until some later change happens to come.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", cwd=ROOT)])                   # one session in project-1
        git, fs, watch = rig.adapters.git, rig.fs, rig.adapters.watch        # the fakes
        git.answer(*REV_PARSE, stdout=located(ROOT))                         # a checkout
        git.answer(*STATUS, stdout=status(ordinary(b"a.py")))                # one change
        git.answer(*NUMSTAT, stdout=b"1\t1\ta.py\x00")
        fs.add_file(f"{ROOT}/a.py", "a\n"), fs.add_file(f"{ROOT}/b.py", "b\n")  # on disk
        watch.held = asyncio.Event()                                         # the start held
        await rig.sessions.poll_once()                                       # listed
        rig.hub.apply(lambda view: select(view, "0000000a"))                 # selected
        await rig.sessions.follow()                                          # the panels, the start held
        first = rig.hub.state()["panels"]
        fs.add_file(f"{ROOT}/new.py", "n\n")                                 # created during the start
        git.answer(*STATUS, stdout=status(ordinary(b"a.py"), ordinary(b"b.py"), untracked(b"new.py")))  # and b edited
        git.answer(*NUMSTAT, stdout=b"1\t1\ta.py\x002\t0\tb.py\x00")
        watch.held.set()                                                     # the watcher is ready
        await settle()
        return first, rig.hub.state()["panels"]
    first, then = asyncio.run(body())
    nodes = lambda panels: [(n["name"], n["mark"]) for n in panels["files"]["listings"][""]["nodes"]]
    assert nodes(first) == [("a.py", "modified"), ("b.py", None)]            # as read at the selection
    assert nodes(then) == [("a.py", "modified"), ("b.py", "modified"), ("new.py", "added")]  # read again
    assert [f["path"] for f in then["diff"]["second"]] == ["a.py", "b.py", "new.py"]  # the Diff tab too
    assert then["diff"]["version"] == first["diff"]["version"] + 1           # its lines may have changed: one move


class Broken:
    """A started stream whose first batch fails with an error nobody named (an `OSError` of the pipe)."""

    def __init__(self):
        """Open."""
        self.closed = False                                                  # closed by the use case

    def __aiter__(self) -> "Broken":
        """Itself."""
        return self                                                          # one pass

    async def __anext__(self):
        """Fails at once."""
        raise OSError(5, "made-up input/output error")                       # not a `WatchUnavailable`

    async def aclose(self) -> None:
        """Ended."""
        self.closed = True                                                   # its helper would end here


@pytest.mark.parametrize("where", ["start", "stream"])
def test_a_watcher_that_fails_otherwise_hands_over_to_the_slow_poll(where):
    # Catches: an error out of the start or the stream that is not `WatchUnavailable` ending the
    # kept task in silence, leaving the session with neither a watcher nor the slow poll.
    broken = Broken()                                                        # the stream case's stream
    words = {"start": "RuntimeError: made-up failure",
             "stream": "OSError: [Errno 5] made-up input/output error"}[where]  # the type and the message

    async def start(roots, ignored):
        """The watcher's start: it fails, or it hands out a stream that fails."""
        if where == "start":                                                 # the start itself
            raise RuntimeError("made-up failure")                            # nobody named this
        return broken                                                        # started; fails at its first batch

    async def body():
        rig = held_rig()
        rig.watch.start = start                                              # the use case calls it by attribute
        row = rig.session()
        rig.select(row)
        await rig.changes.follow(row)
        await settle()                                                       # the failure, beside the first read
        notes = rig.diff_panel()["notes"]
        logged = [fields for kind, fields in rig.log.events if kind == "watch.unavailable"]
        rig.git.answer(*NUMSTAT, stdout=b"9\t1\tsrc/a.py\x00")               # the file changed again
        await rig.clock.advance(COUNTS_TICK_S)                               # one slow tick
        second = rig.diff_panel()["second"]
        await rig.changes.follow(None)                                       # stopped: the poll goes too
        rig.git.calls.clear()
        await rig.clock.advance(COUNTS_TICK_S * 3)
        return notes, logged, second, rig.git.calls
    notes, logged, second, later = asyncio.run(body())
    assert notes == [{"kind": "watch", "message": NOTE, "raw": words}]       # the tab's note, the error's type on hover
    assert logged == [{"session": "0000000a", "error": words}]               # logged with its type
    assert second == [file_state("src/a.py", "modified", 9, 1)] and later == []  # polled, then stopped with the row
    assert broken.closed is (where == "stream")                              # a failed stream is closed all the same
