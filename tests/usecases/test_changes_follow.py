"""The Diff tab follows the selected row: `follow` roots one watcher on its checkout and its git
directory and pushes the panel; each batch reads the panel again and is handed on to the tree's feed; a watcher that
cannot start hands over to a slow poll that the panel names; `follow(None)` stops it all and empties the panel.

The watcher starts in a kept task beside the first read, so a case lets the loop turn
(`settle`) before it looks at the watcher or plays a batch; once started, the tree's feed first hears one empty batch
(everything listed is read again).
"""
import asyncio                                                               # the use case is async

from ade.adapters.git_reader import GitResult                                # an answer of project-2
from ade.model.changes import Counts                                         # a row's `+n,-n`
from ade.model.settings import COUNTS_TICK_S, HIDDEN_FOLDERS                 # the slow poll; what is not watched
from ade.model.tree import ADDED, FsEvent                                    # one change
from tests.usecases.changes_rig import (NUMSTAT, ROOT, STATUS, DiffRig, file_state, located,  # the rig
                                        ordinary, status)

OTHER = "/home/user/project-2"                                               # another session's checkout


async def settle() -> None:
    """Let the watcher's task take what was pushed (a few turns of the loop; no time passes)."""
    for _ in range(10):                                                      # enough for a batch, a read, a feed
        await asyncio.sleep(0)                                               # one turn


def two_checkouts() -> DiffRig:
    """Project-1 with one change; project-2 (scripted once rooted there) with another."""
    rig = DiffRig()                                                          # project-1
    rig.repository(ordinary(b"src/a.py"), numstat=b"3\t1\tsrc/a.py\x00")     # one change
    rig.fs.add_dir(OTHER)                                                    # project-2 exists
    return rig                                                               # for the cases


def test_follow_roots_watcher_pushes_and_feeds():
    # Catches: a watcher on the wrong folder (or without the git directory, so a commit never refreshes), a batch
    # that does not read the panel again, or the tree never fed the same batch.
    async def body():
        rig, fed = two_checkouts(), []                                       # a checkout; what the tree heard
        async def feed(row, batch):
            """The tree's `on_events`, recorded."""
            fed.append((row.key, tuple(batch)))                              # who, what
        rig.changes.feed_to(feed)                                            # the launcher's wiring
        row = rig.session()                                                  # the session
        rig.select(row)                                                      # selected
        await rig.changes.follow(row)                                        # rooted
        await settle()                                                       # the watcher started beside the read
        assert rig.watch.watched == [((ROOT, f"{ROOT}/.git"), HIDDEN_FOLDERS)]  # the checkout and its git directory
        assert rig.diff_panel()["second"] == [file_state("src/a.py", "modified", 3, 1)]  # pushed at once
        rig.git.answer(*STATUS, stdout=status(ordinary(b"src/a.py"), ordinary(b"src/b.py")))  # a file changed
        rig.git.answer(*NUMSTAT, stdout=b"3\t1\tsrc/a.py\x001\t0\tsrc/b.py\x00")  # with its numbers
        batch = FsEvent(ADDED, f"{ROOT}/src/b.py")                           # the watcher sees it
        rig.watch.push(batch)                                                # one batch
        await settle()                                                       # taken
        assert [f["path"] for f in rig.diff_panel()["second"]] == ["src/a.py", "src/b.py"]  # read again
        assert fed == [("0000000a", ()), ("0000000a", (batch,))]             # read again once started; the same batch
        await rig.changes.follow(None)                                       # nothing selected
        assert rig.diff_panel() is None                                      # the panel emptied
        rig.watch.push(FsEvent(ADDED, f"{ROOT}/src/c.py"))                   # a change after the stop
        await settle()                                                       # nothing takes it
        assert len(fed) == 2                                                 # the old watcher is gone
    asyncio.run(body())


def test_follow_reroots_on_another_row_and_drops_late_reads():
    # Catches: two watchers left running after a re-root (the old checkout's batches still refreshing the panel
    # and feeding the tree), or the old row's panel pushed over the new one's. One checkout: the watcher is kept,
    # and its batches are B's from the re-root on.
    async def body():
        rig, fed = two_checkouts(), []                                       # a checkout; what the tree heard
        async def feed(row, batch):
            """The tree's `on_events`, recorded."""
            fed.append((row.key, tuple(batch)))                              # who, what
        rig.changes.feed_to(feed)                                            # the launcher's wiring
        a, b = rig.session(), rig.session("0000000b")                        # two sessions in one checkout
        rig.wrote(a, f"{ROOT}/src/a.py")                                     # A edited the change, B did not
        rig.select(a)                                                        # A selected
        await rig.changes.follow(a)                                          # rooted on A
        await settle()                                                       # A's watcher started
        rig.select(b)                                                        # then B
        await rig.changes.follow(b)                                          # re-rooted
        await settle()                                                       # B's watcher started
        assert len(rig.watch.watched) == 1 and rig.watch.live == 1           # one checkout: A's watcher kept for B
        rig.watch.push(FsEvent(ADDED, f"{ROOT}/x"))                          # a change
        await settle()                                                       # taken
        assert [key for key, batch in fed if batch] == ["0000000b"]          # by B's watcher alone
        await rig.changes.refresh(a)                                         # A's counts, on the tick
        assert rig.diff_panel()["counts"] == {"added": 0, "removed": 0}      # A's read pushed nothing over B's
        assert rig.changes.counts(a) == Counts(3, 1)                         # though A's counts were kept
    asyncio.run(body())


def test_a_read_started_before_a_reroot_is_dropped():
    # Catches: the panel of the row's old folder, read slowly, pushed over its new folder's after `/cd` (same row,
    # same selection, another checkout).
    async def body():
        rig, gate = two_checkouts(), asyncio.Event()                         # a checkout; the old read's hold
        scripted = rig.git.run                                               # the table of answers
        async def run(cwd, subcommand, *args):
            """Project-2 answers its own root and change; project-1's status waits for the gate."""
            if cwd == OTHER and subcommand == "rev-parse":                   # where project-2 is
                return GitResult(0, located(OTHER), "", False)
            if cwd == OTHER and subcommand in ("status", "diff"):            # its one change
                return GitResult(0, status(ordinary(b"moved.py")) if subcommand == "status" else b"1\t0\tmoved.py\0",
                                 "", False)
            if subcommand == "status":                                       # project-1's read
                await gate.wait()                                            # held until the re-root is done
            return await scripted(cwd, subcommand, *args)                    # scripted
        rig.git.run = run                                                    # the use case calls it by attribute
        row = rig.session()                                                  # the session in project-1
        rig.select(row)                                                      # selected
        old = asyncio.ensure_future(rig.changes.follow(row))                 # its read is held
        await settle()                                                       # waiting at the gate
        await rig.changes.follow(rig.session(cwd=OTHER))                     # the same row moved to project-2
        assert [f["path"] for f in rig.diff_panel()["second"]] == ["moved.py"]  # the new folder's panel
        gate.set()                                                           # the old read ends now
        await old                                                            # and finishes
        assert [f["path"] for f in rig.diff_panel()["second"]] == ["moved.py"]  # dropped: not pushed over it
    asyncio.run(body())


def test_unavailable_watcher_falls_back_to_a_slow_poll_and_says_so():
    # Catches: a watcher that cannot start (the system's watch limit) leaving the tab frozen, or doing so silently.
    async def body():
        rig = two_checkouts()                                                # a checkout
        rig.watch.unavailable = True                                         # the watch limit, made up
        row = rig.session()                                                  # the session
        rig.select(row)                                                      # selected
        await rig.changes.follow(row)                                        # rooted, without a watcher
        await settle()                                                       # the start failed beside the read
        (note,) = rig.diff_panel()["notes"]                                  # the limit, in plain words; its own on hover
        assert note["kind"] == "watch" and note["raw"].endswith("\nthe watcher cannot start: made-up watch limit reached")
        assert note["message"] == ("too many programs watch files at once on this computer: Files and the Diff tab are "
                                   "read again every 10 s, and the watch is tried again every 60 s")
        rig.git.answer(*NUMSTAT, stdout=b"9\t1\tsrc/a.py\x00")               # the file changed again
        await rig.clock.advance(COUNTS_TICK_S)                               # one slow tick
        assert rig.diff_panel()["counts"] == {"added": 0, "removed": 0}      # untouched by this session: second
        assert rig.diff_panel()["second"] == [file_state("src/a.py", "modified", 9, 1)]  # read again on the clock
        await rig.changes.follow(None)                                       # stopped
        rig.git.calls.clear()                                                # from here on
        await rig.clock.advance(COUNTS_TICK_S * 3)                           # no tick left
        assert rig.git.calls == []                                           # the slow poll is gone
    asyncio.run(body())


def test_a_failing_feed_or_refresh_never_stops_the_watcher():
    # Catches: one failure of the tree's feed (or of a read) ending the watcher's task, so the tab freezes.
    async def body():
        rig, calls = two_checkouts(), []                                     # a checkout; the feed's calls
        async def feed(row, batch):
            """A tree that fails every time."""
            calls.append(tuple(batch))                                       # called
            raise RuntimeError("made-up failure of the tree")                # and fails
        rig.changes.feed_to(feed)                                            # wired
        row = rig.session()                                                  # the session
        rig.select(row)                                                      # selected
        await rig.changes.follow(row)                                        # rooted
        await settle()                                                       # started: the empty batch fails first
        for name in ("x", "y"):                                              # two batches
            rig.watch.push(FsEvent(ADDED, f"{ROOT}/{name}"))                 # one each
            await settle()                                                   # taken
        assert len([c for c in calls if c]) == 2 and calls[0] == ()          # the second still came
        assert [e for e in rig.log.events if e[0] == "diff.feed.failed"]     # each failure logged
    asyncio.run(body())
