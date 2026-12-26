"""The panels say they are loading (`panels.pending`), and Files never waits behind a transcript. A select pushes the
selected session's three names (`files`, `diff`, `artifacts`) with the selection; each name leaves when its follower
ends, read or failed; a follow overtaken by a newer selection, or by a newer re-root of the same row, ends nothing of the
newer one; nothing selected, the agent view's place and a hidden last session name nothing. The tree's group (worktrees,
then tree) runs beside the transcript's (transcripts, then changes): a held transcript read, of this selection or of
the one before, or of the counts' first run at start, never holds Files.

On the rig of `tests/usecases/test_select_follows.py` (three made-up rows; the clock never ticks a poll); every
expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.pending import NAMES                                          # the three names
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_agents_pane import attached, shown                  # the agent view, opened
from tests.usecases.test_select_follows import (A, B, C, PANELS, drain, hold_transcript, holding, reroots, rooted,
                                                select, setup)               # the three rows and their helpers
from tests.usecases.worktree_rig import A as REPO_ROW, SIDE, WorktreeRig    # a session with worktrees

TRANSCRIPT_NAMES = ["diff", "artifacts"]                                     # the names the transcript's group ends


def pending(rig) -> list:
    """`panels.pending` as last pushed."""
    return rig.hub.state()["panels"]["pending"]                              # the names, in order


def files(rig):
    """`panels.files` as last pushed."""
    return rig.hub.state()["panels"]["files"]                                # None until the tree is read


def hold_follows(follower) -> list:
    """Each call of `follower.follow` waits for a gate of its own before it runs as built; the gates, in the order
    of the calls (the list grows as calls come)."""
    gates, original = [], follower.follow                                    # the real re-root, later

    async def follow(row):
        """Held until this call's gate opens, then re-rooted as built."""
        gate = asyncio.Event()                                               # this call's
        gates.append(gate)                                                   # for the test
        await gate.wait()                                                    # slow
        await original(row)                                                  # as built
    follower.follow = follow                                                 # `Sessions` calls it by attribute
    return gates                                                             # filled as calls come


async def until(condition) -> None:
    """Turns of the loop until `condition()` holds (a read parsed in a thread ends in real time), at most 5 s."""
    async def turns():
        """One turn at a time."""
        while not condition():                                               # not yet
            await asyncio.sleep(0)                                           # one turn
    await asyncio.wait_for(turns(), 5.0)                                     # bounded: a test error past it


def timeline(rig, events: list, *names: str) -> None:
    """Record ("<name>", "start"|"end", key) around each named follower's `follow` (`transcripts`, `tree`…)."""
    for name in names:                                                       # each follower named
        follower = getattr(rig.backend, name)                                # the use case
        original = follower.follow                                           # as built

        async def follow(row, name=name, original=original):
            """Recorded around the real re-root."""
            events.append((name, "start", row and row.key))                  # it started
            try:
                await original(row)                                          # the real re-root
            finally:                                                         # read or failed
                events.append((name, "end", row and row.key))                # it ended
        follower.follow = follow                                             # `Sessions` calls it by attribute


def test_files_arrives_while_the_transcript_read_is_held_and_its_name_leaves_alone(tmp_path):
    # Catches (H1, G1): the tree waiting for the transcript's whole read (Files hidden for seconds after a pick), or
    # «files» kept pending after its tree arrived, or the transcript's names dropped before their read ends.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)                                          # A's panels
        gate = hold_transcript(rig, B)                                       # B's transcript read held
        await select(rig, B)                                                 # a click on B
        await rig.settle()                                                   # its re-root runs
        during = (files(rig), list(pending(rig)))                            # while the read is held
        gate.set()                                                           # the read ends
        await drain(tasks)
        return during, pending(rig), holding(rig.hub.state(), B)
    (tree, waiting), after, held = asyncio.run(body())
    assert tree is not None and tree["root"] == "/home/user/project-2"       # B's tree, read meanwhile
    assert waiting == TRANSCRIPT_NAMES                                        # Files no longer pending; the others are
    assert after == [] and held == list(PANELS)                              # all ended; B's four panels


def test_the_select_pushes_the_three_names_with_the_new_selection(tmp_path):
    # Catches (G2): the first state the page gets with the new selection holding emptied panels and no name (the
    # page would draw «none in this session» and hide Files for a frame).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        hold_transcript(rig, B)                                              # B's read held: nothing ends early
        await select(rig, B)                                                 # the click's step
        state = rig.hub.state()                                              # as the page gets it at the end
        for task in tasks:                                                   # the held re-root, ended with the test
            task.cancel()
        return state
    state = asyncio.run(body())
    assert state["view"]["selected"] == B                                    # the new selection
    assert set(state["panels"]["pending"]) | ({"files"} if state["panels"]["files"] else set()) == set(NAMES)


def test_the_tree_starts_while_the_transcript_read_waits(tmp_path):
    # Catches (H9, G1): the four followers run one after the other again (the tree after the transcripts).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        events: list = []                                                    # the followers' starts and ends
        timeline(rig, events, "transcripts", "tree")                         # recorded
        gate = hold_transcript(rig, B)                                       # B's transcript read held
        await select(rig, B)
        await rig.settle()
        during = list(events)                                                # while the read is held
        gate.set()
        await drain(tasks)
        return during, events
    during, events = asyncio.run(body())
    assert ("tree", "start", B) in during and ("tree", "end", B) in during    # the tree started and ended meanwhile
    assert ("transcripts", "start", B) in during and ("transcripts", "end", B) not in during  # the read still held
    assert ("transcripts", "end", B) in events                               # then it ended


def test_a_pick_after_a_pick_gets_its_panels_while_the_first_transcript_read_is_held(tmp_path):
    # Catches (H9b, C5, G1): one lock over the whole re-root, so B's tree waits for A's transcript read; or B's
    # strip and artifacts that wait for it, seconds when A's record is a gigabyte.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, C)                                          # C's panels
        gate = hold_transcript(rig, A)                                       # A's transcript read held
        await select(rig, A)                                                 # a pick
        await rig.settle()                                                   # held in A's read
        await select(rig, B)                                                 # a pick after it
        for _ in range(500):                                                 # B's own read: a worker thread's
            if not pending(rig):
                break
            await asyncio.sleep(0.01)                                        # five seconds at most
        during = (files(rig), list(pending(rig)), rig.hub.view.selected, holding(rig.hub.state(), B))  # A held
        gate.set()                                                           # A's read ends
        await drain(tasks)
        return during, pending(rig), holding(rig.hub.state(), B)
    (tree, waiting, selected, had), after, held = asyncio.run(body())
    assert selected == B and tree is not None and tree["root"] == "/home/user/project-2"  # B's tree meanwhile
    assert waiting == [] and had == list(PANELS)                             # B's four panels, nothing awaited
    assert after == [] and held == list(PANELS)                              # A's end changes nothing of it


def test_a_follower_that_raises_leaves_no_name(tmp_path):
    # Catches (H3, G2): a sign that never ends because its follower failed (the name ended on a return only).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)

        async def broken(row):
            """A follower whose read fails."""
            raise RuntimeError("made-up failure")                            # raised
        rig.backend.tree.follow = broken                                     # Files' follower
        rig.backend.changes.follow = broken                                  # the Diff tab's
        await select(rig, B)
        await drain(tasks)
        failed = [fields["name"] for kind, fields in rig.log.events if kind == "follow.failed"]  # said in the log
        return pending(rig), failed
    names, failed = asyncio.run(body())
    assert names == [] and sorted(failed) == ["Changes", "Tree"]             # no name left; both failures said


def test_a_then_b_keeps_b_s_names_until_b_s_followers_end(tmp_path):
    # Catches (H4): A's follow, overtaken and ending late, taking B's names out while B's reads are under way.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, C)
        events: list = []                                                    # the transcripts' starts and ends
        timeline(rig, events, "transcripts")                                 # recorded
        held_a, held_b = hold_transcript(rig, A), hold_transcript(rig, B)    # each row's transcript read held
        await select(rig, A)                                                 # A's re-root, held
        await rig.settle()
        await select(rig, B)                                                 # B before A's ends
        await rig.settle()
        held_a.set()                                                         # A's read ends
        await until(lambda: ("transcripts", "start", B) in events)           # A's group ended; B's read began, held
        late = list(pending(rig))                                            # B's names, after A's late end
        held_b.set()                                                         # B's read ends
        await drain(tasks)
        return late, pending(rig), holding(rig.hub.state(), B)
    waiting, after, held = asyncio.run(body())
    assert waiting == TRANSCRIPT_NAMES                                       # B's names stayed past A's end
    assert after == [] and held == list(PANELS)                              # then ended by B's own followers


def test_a_b_a_keeps_the_newest_selections_names_until_its_followers_end(tmp_path):
    # Catches (H4b, C2): names guarded by the row's key, so that the first A's late end clears the second A's signs.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, C)
        gates = hold_follows(rig.backend.transcripts)                        # every transcripts re-root held
        for key in (A, B, A):                                                # A, B, then A again
            await select(rig, key)
            await rig.settle()
        before = list(pending(rig))                                          # the second A's
        gates[0].set()                                                       # the first A's read ends
        await until(lambda: len(gates) == 2)                                 # the second A's re-root, held
        late = (len(gates), list(pending(rig)))                              # B's group never ran
        gates[1].set()                                                       # the second A's read ends
        await drain(tasks)
        return before, late, pending(rig), holding(rig.hub.state(), A)
    before, (calls, waiting), after, held = asyncio.run(body())
    assert before == TRANSCRIPT_NAMES and calls == 2 and waiting == TRANSCRIPT_NAMES  # kept past the old A's end
    assert after == [] and held == list(PANELS)                              # then ended by its own followers


def test_a_worktree_pick_keeps_its_names_past_the_same_rows_older_follow(tmp_path):
    # Catches (H4b, C2, C3): a worktree pick re-roots the SAME row: the older follow's late end clears the new signs,
    # or the pick begins no sign at all (Files hidden, «none in this session» meanwhile).
    async def body():
        rig = WorktreeRig(tmp_path)                                          # a repository of three worktrees
        tasks = reroots(rig)                                                 # the re-roots the commands start
        await rig.sessions.poll_once()                                       # the rows
        gates = hold_follows(rig.backend.transcripts)                        # every transcripts re-root held
        await rig.call("select", session=REPO_ROW)                           # the first follow, held
        await rig.settle()
        await rig.call("worktree", path=SIDE)                                # the pick: the same row again
        await rig.settle()
        picked = (rig.files()["root"], list(rig.hub.state()["panels"]["pending"]))  # its tree; its names
        gates[0].set()                                                       # the older follow's read ends
        await until(lambda: len(gates) == 2)                                 # the pick's re-root, held
        late = (len(gates), list(rig.hub.state()["panels"]["pending"]))      # still the pick's names
        gates[1].set()
        await drain(tasks)
        return picked, late, rig.hub.state()["panels"]["pending"]
    (root, waiting), (calls, still), after = asyncio.run(body())
    assert root == SIDE and waiting == TRANSCRIPT_NAMES                      # the pick's tree; its signs
    assert calls == 2 and still == TRANSCRIPT_NAMES and after == []          # kept past the older end, then ended


def test_nothing_selected_names_nothing(tmp_path):
    # Catches (H5): a sign drawn with no session (names begun for a selection of nothing).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rig.sessions.poll_once()                                       # listed, nothing selected
        await rig.sessions.follow_soon()                                     # a re-root of nothing
        return pending(rig), [s["panels"]["pending"] for s in pushes]
    now, every = asyncio.run(body())
    assert now == [] and all(names == [] for names in every)                 # never a name


def test_the_agent_views_place_names_nothing(tmp_path):
    # Catches (H5): the agent view's row taken for a session row, its panels named pending for good.
    async def body():
        rig, _page = await attached(tmp_path, chosen=None)                   # nothing selected
        await shown(rig)                                                     # the agent view open: its place
        await rig.sessions.poll_once()                                       # a poll meanwhile
        await rig.sessions.follow_soon()                                     # a re-root
        return rig.hub.state()["panels"]["pending"], rig.hub.view.agents
    names, place = asyncio.run(body())
    assert place is not None and names == []                                 # the view's place; no name


def test_a_hidden_last_session_leaves_no_name(tmp_path):
    # Catches (H5, C3): the hidden row's names left with nothing selected (`_arrow(None)` begins nothing, and the
    # held follow's late ends are stale).
    key, sid = "0000000a", "00000000-0000-4000-8000-00000000000a"            # one session, not running here
    async def body():
        rig = Rig(tmp_path, [entry(key, pid=None, cwd="/home/user/project-2")])  # no process: hidden with no stop
        tasks = reroots(rig)
        rig.fs.add_file("/home/user/project-2/one.txt", "made-up\n")         # its folder
        await rig.sessions.load_record()                                     # the record, written from here on
        await rig.sessions.poll_once()                                       # listed and recorded
        gate, original = asyncio.Event(), rig.transcripts_reader.find_transcript  # its transcript read held

        async def find_transcript(session_id):
            """Held for its conversation until the gate opens."""
            if session_id == sid:                                            # its own
                await gate.wait()                                            # slow
            return await original(session_id)                                # as found
        rig.transcripts_reader.find_transcript = find_transcript             # used by `Transcripts`
        await select(rig, key)                                               # selected, its reads held
        await rig.settle()
        before = list(pending(rig))                                          # its names
        hide = asyncio.create_task(rig.table.call("hide", {"session": key}, PAGE_CALLER))  # nothing left to select
        await rig.settle()                                                   # its poll waits for the held group
        gate.set()                                                           # the held read ends, late
        answer = await hide
        await drain(tasks)
        return before, answer, rig.hub.view.selected, pending(rig)
    before, answer, selected, after = asyncio.run(body())
    assert before == TRANSCRIPT_NAMES and answer["ok"]                       # pending while held; hidden
    assert selected is None and after == []                                  # nothing selected, no name


def test_a_pick_during_the_counts_first_run_gets_its_files(tmp_path):
    # Catches (C11): the counts' first run at start holding the follow (a lock, a shared read), or not run before the
    # first tick (a pick seconds after the start finds nothing read).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rig.sessions.poll_once()                                       # listed, nothing selected
        gate, refreshed = asyncio.Event(), []                                # C's counts read held; the rows read
        original = rig.backend.changes.refresh                               # as built

        async def refresh(row):
            """Recorded; C's held until the gate opens; then read as built."""
            refreshed.append(row.key)                                        # which row
            if row.key == C:                                                 # the held one
                await gate.wait()                                            # slow
            await original(row)                                              # the real read
        rig.backend.changes.refresh = refresh                                # what `_refresh_counts` calls
        rig.sessions.start()                                                 # the timers, and the first counts run
        await rig.settle()                                                   # no clock tick
        held_at = refreshed[-1:]                                             # where the first run waits
        await select(rig, B)                                                 # a pick during the run
        await rig.settle()
        during = (held_at, files(rig), list(pending(rig)))                   # the counts still held at C
        gate.set()
        await drain(tasks)
        rig.sessions.stop()                                                  # no timer left
        return during, pending(rig)
    (first, tree, waiting), after = asyncio.run(body())
    assert first == [C]                                                      # the first run began at start; held at C
    assert tree is not None and tree["root"] == "/home/user/project-2" and "files" not in waiting  # B's Files at once
    assert after == []                                                       # every name ended
