"""The watcher's helper process, on trees the tests make in `tmp_path`: `FsWatch.start` builds the
recursive watch in a process of its own, so the backend's loop never stalls (built on the loop it held it 17.8 s
on a home folder, 0.6–1.2 s on a project). Every test that starts a helper checks that none is left behind.
"""
import asyncio                                                               # the stream; the heartbeat
import json                                                                  # the helper's lines
import os                                                                    # the process table
import subprocess                                                            # `ps`, where there is no `/proc`
import sys                                                                   # the app's own interpreter
from pathlib import Path                                                     # the trees

import pytest                                                                # expected errors; a shared tree

from ade.adapters.fs_watch import FsWatch, WatchUnavailable                  # under test
from ade.model.settings import WATCH_MAX_DIRS, WATCH_START_MAX_S             # the two new bounds
from ade.model.tree import ADDED, FsEvent                                    # the vocabulary

REPO = Path(__file__).resolve().parents[2]                                   # the helper runs from the package's parent
BOUND_S = 10.0                                                               # generous: never a speed check
HEARTBEAT_S, LATE_MAX_S = 0.010, 0.050                                       # the gate: a 10 ms beat, never 50 ms late


def processes() -> "list[tuple[int, int, bool, bytes]]":
    """Every process as (pid, parent, a zombie of a Python program, its command line): read from `/proc` where there
    is one, else from `ps` (the same four facts)."""
    rows = []                                                                # one per process
    if not Path("/proc/self").exists():                                      # no `/proc`: the table `ps` prints
        table = subprocess.run(["ps", "-ax", "-o", "pid=,ppid=,state=,command="], capture_output=True, text=True,
                               check=False).stdout                           # one line per process
        for text in table.splitlines():
            pid, parent, state, command = (text.split(None, 3) + [""])[:4]   # the command may hold spaces
            rows.append((int(pid), int(parent), state.startswith("Z") and "python" in command, command.encode()))
        return rows                                                          # as listed
    for entry in os.listdir("/proc"):                                        # every process
        if not entry.isdigit():                                              # not a process
            continue
        try:
            stat = Path(f"/proc/{entry}/stat").read_text()                   # `pid (name) state ppid …`
            cmdline = Path(f"/proc/{entry}/cmdline").read_bytes()            # empty for a zombie
        except OSError:                                                      # ended meanwhile
            continue
        name, _, rest = stat.partition("(")[2].rpartition(")")               # the name may hold spaces
        state, parent = rest.split()[:2]                                     # after the name
        rows.append((int(entry), int(parent), state == "Z" and name.startswith("python"), cmdline))  # ended, never reaped: no cmdline left
    return rows                                                              # as read


def helpers() -> list[int]:
    """This process's children that run the watcher's helper, reaped or not (a zombie still names its parent)."""
    return [pid for pid, parent, zombie, cmdline in processes()              # every process
            if parent == os.getpid() and (b"_watch_helper" in cmdline or zombie)]  # ours, alive or a zombie


async def none_left() -> list[int]:
    """The helpers still there after a short grace (the kernel's bookkeeping), empty when every one ended."""
    for _ in range(int(BOUND_S / 0.02)):                                     # bounded
        if not helpers():                                                    # gone and reaped
            return []
        await asyncio.sleep(0.02)                                            # the loop reaps
    return helpers()                                                         # what stayed


class Heartbeat:
    """A task that sleeps 10 ms at a time on the loop and keeps how late each beat woke. `beating()` returns once it
    beats (a beat that never ran before a blocking call would see nothing); `stop` gives the last beat a turn first
    (a beat woken late by a blocking call is recorded only when it runs)."""

    def __init__(self):
        """Started at once."""
        self.late: list[float] = []                                          # seconds past each due instant
        self.task = asyncio.ensure_future(self._beat())                      # on the loop under test

    @classmethod
    async def beating(cls) -> "Heartbeat":
        """A heartbeat that has beaten a few times already."""
        beat = cls()                                                         # started
        await asyncio.sleep(5 * HEARTBEAT_S)                                 # it runs before the work begins
        return beat                                                          # beating

    async def _beat(self) -> None:
        """Beat until cancelled."""
        loop = asyncio.get_running_loop()                                    # its clock
        while True:                                                          # until stopped
            due = loop.time() + HEARTBEAT_S                                  # when it should wake
            await asyncio.sleep(HEARTBEAT_S)                                 # one beat
            self.late.append(loop.time() - due)                              # how late it woke

    async def stop(self) -> float:
        """Stop beating, after giving a late beat its turn; the worst lateness, in seconds."""
        await asyncio.sleep(3 * HEARTBEAT_S)                                 # a beat woken late is recorded
        self.task.cancel()                                                   # ended
        await asyncio.wait([self.task])                                      # and waited for
        return max(self.late, default=0.0)                                   # the worst beat


@pytest.fixture(scope="module")
def wide(tmp_path_factory) -> Path:
    """A tree of 20,000 folders (100 × 200), made once for the module: built on the loop the heartbeat
    was 251 ms late, built in a thread 242 ms (measured on 2026-11-20); 2,000 would pass even in a thread: not used."""
    root = tmp_path_factory.mktemp("wide").resolve()                         # its own folder
    for a in range(100):                                                     # 100 folders …
        for b in range(200):                                                 # … of 200 each
            os.makedirs(root / f"a{a:03d}" / f"b{b:03d}")                    # 20,000 leaves (and 100 parents)
    return root                                                              # shared, read-only


def test_the_two_bounds_are_the_plans():
    # Catches: a bound changed in passing (30,000 folders, 5 s to be ready).
    assert (WATCH_MAX_DIRS, WATCH_START_MAX_S) == (30_000, 5.0)


def test_the_loop_never_stalls_while_the_watcher_starts_on_20000_folders(wide):
    # Catches: the recursive watch built on the loop or in a thread of the backend (the constructor
    # holds the interpreter's lock: 219 ms late measured in a thread), so a selection freezes everything.
    async def body():
        beat = await Heartbeat.beating()                                     # on the loop from now on
        stream = await FsWatch().start([str(wide)], ())                      # the helper counts and builds
        worst = await beat.stop()                                            # the worst beat during the start
        (wide / "a000" / "made-up.txt").write_text("x", encoding="utf-8")    # one change
        try:
            batch = await asyncio.wait_for(anext(stream), BOUND_S)           # it is watched
        finally:
            await stream.aclose()                                            # the helper ends
            (wide / "a000" / "made-up.txt").unlink()                         # the shared tree as it was
        return worst, batch, await none_left()
    worst, batch, left = asyncio.run(body())
    print(f"heartbeat worst lateness while starting on 20,000 folders: {worst * 1000:.1f} ms")
    assert worst < LATE_MAX_S, f"the loop was {worst * 1000:.0f} ms late"    # never stalled
    assert FsEvent(ADDED, str(wide / "a000" / "made-up.txt")) in batch and left == []


def test_closing_the_stream_leaves_no_child(tmp_path):
    # Catches: a helper left running (or a zombie never reaped) after its stream is closed, one per selection.
    async def body():
        stream = await FsWatch().start([str(tmp_path)], ())                  # ready
        alive = helpers()                                                    # one helper of ours
        await stream.aclose()                                                # closed before any batch
        return alive, await none_left()
    alive, left = asyncio.run(body())
    assert len(alive) == 1 and left == []


def test_closing_the_helpers_input_ends_it(tmp_path):
    # Catches: a helper that outlives a backend that died (its input closes when the backend ends).
    async def body():
        child = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "ade.adapters._watch_helper", str(tmp_path), cwd=REPO,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)   # as the backend starts it
        first = json.loads(await asyncio.wait_for(child.stdout.readline(), BOUND_S))  # its first line
        child.stdin.close()                                                  # the backend is gone
        code = await asyncio.wait_for(child.wait(), BOUND_S)                 # it ends by itself
        return first, code
    first, code = asyncio.run(body())
    assert first == {"ready": True} and code == 0


def test_a_tree_over_the_bound_answers_unavailable(tmp_path):
    # Catches: a home folder (or the root) watched recursively: the helper counts first and refuses over the bound.
    for n in range(12):                                                      # 13 folders with the root
        (tmp_path / f"d{n}").mkdir()

    async def body():
        with pytest.raises(WatchUnavailable, match="more than 10 folders") as refused:
            await FsWatch(max_dirs=10).start([str(tmp_path)], ())            # a small bound, for the test
        return str(refused.value), await none_left()
    said, left = asyncio.run(body())
    assert said == f"more than 10 folders under {tmp_path}: not watched" and left == []


def test_a_helper_not_ready_in_time_is_ended_and_said(wide):
    # Catches: a selection whose watcher never answers left waiting, or its helper left running after the bound.
    async def body():
        with pytest.raises(WatchUnavailable, match="not ready within 0.01 s") as refused:
            await FsWatch(start_max_s=0.01).start([str(wide)], ())           # it cannot be ready that fast
        return str(refused.value), await none_left()
    said, left = asyncio.run(body())
    assert said.startswith("the watcher was not ready within 0.01 s") and left == []


def test_a_start_cancelled_while_starting_ends_its_helper(wide):
    # Catches: `_stop` cancelling a start whose helper keeps counting and building after the selection moved on.
    async def body():
        start = asyncio.ensure_future(FsWatch().start([str(wide)], ()))      # counting 20,000 folders
        for _ in range(int(BOUND_S / 0.005)):                                # until the helper runs
            if helpers():
                break
            await asyncio.sleep(0.005)
        start.cancel()                                                       # the selection moved on
        with pytest.raises(asyncio.CancelledError):
            await start
        return await none_left()
    assert asyncio.run(body()) == []


def test_a_missing_root_or_none_is_refused(tmp_path):
    # Catches: a tab that waits for events that can never come instead of falling back to the slow poll.
    async def body():
        with pytest.raises(WatchUnavailable, match="cannot start"):          # the system refused
            await FsWatch().start([str(tmp_path / "absent")], ())
        with pytest.raises(WatchUnavailable, match="no folder"):             # nothing asked for
            await FsWatch().start([], ())
        return await none_left()
    assert asyncio.run(body()) == []
