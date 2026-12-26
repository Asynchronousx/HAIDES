"""The reads follow the pick: for the session whose Files show another worktree, the
tree, the Diff tab, the file pane, a clicked path and the watcher read that worktree; every other session reads its
own. The row's counts never follow a pick; «touched by this session» is judged in the worktree shown.
Real wiring over the fakes (`tests/usecases/worktree_rig.py`); every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # what git says of a worktree gone

from ade.model.changes import Counts                                         # a row's `+n,-n`
from tests.fakes.worktree_git import LIST, porcelain                         # the list, as git prints it
from tests.usecases.changes_rig import (DIFF, NUMSTAT, REV_PARSE, STATUS, file_state, ordinary,  # C's lines
                                        status)
from tests.usecases.worktree_rig import AGENT, A, B, ELSEWHERE, MAIN, SIDE, TREES, WorktreeRig  # the repository

ONE = ":(literal)README.md"                                                  # the pathspec of one file
HUNK = b"diff --git a/README.md b/README.md\n@@ -1,1 +1,2 @@\n-made-up old line\n+made-up new line\n+one more\n"


def test_after_a_pick_every_read_goes_to_the_picked_folder(tmp_path):
    # Catches: one read left on the session's own checkout under a pick (the tree of one worktree beside the Diff
    # tab of another), a watcher still on the old one, or a pick that re-roots nothing until another selection.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        rig.changed(SIDE, ordinary(b"README.md"), numstat=b"2\t1\tREADME.md\0")  # the side worktree has a change
        rig.git.answer_in(SIDE, *STATUS, "--", ONE, stdout=status(ordinary(b"README.md")))  # its own status
        rig.git.answer_in(SIDE, *DIFF, ONE, stdout=HUNK)                     # and its lines
        await rig.start()                                                    # A selected, its own shown
        await rig.settle()                                                   # its watcher started
        rig.git.calls.clear()                                                # from here on
        await rig.pick(SIDE)                                                 # no other selection
        files, diff = rig.files(), rig.hub.state()["panels"]["diff"]         # as pushed
        assert files["root"] == SIDE and [n["name"] for n in files["listings"][""]["nodes"]] == ["README.md"]
        assert (diff["first"], diff["second"]) == ([], [file_state("README.md", "modified", 2, 1)])  # its change
        assert set(rig.where(STATUS)) == set(rig.where(NUMSTAT)) == {SIDE}   # git ran there, and only there
        lines = await rig.call("file-diff", session=A, path="README.md")     # the file pane's diff
        text = await rig.call("file", session=A, path="README.md")           # and its text
        assert rig.where((*DIFF, ONE)) == [SIDE] and [line["text"] for line in lines["result"]["lines"]] == [
            "made-up old line", "made-up new line", "one more"]              # the picked worktree's lines
        assert text["result"]["lines"] == [[["", f"made-up readme of {SIDE}"]]]  # read from the picked folder
        await rig.settle()                                                   # the watcher's start
        assert [roots for roots, _hidden in rig.watch.watched] == [(MAIN, MAIN + "/.git"), (SIDE, SIDE + "/.git")]
        assert rig.watch.live == 1                                           # the old one stopped
    asyncio.run(body())


def test_another_session_reads_its_own_and_the_first_again_its_pick(tmp_path):
    # Catches: a pick that leaks to the next session selected, or one forgotten when its session comes back.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        await rig.pick(SIDE)                                                 # A shows the side worktree
        await rig.select(B)                                                  # B, a checkout of its own
        assert rig.files()["root"] == ELSEWHERE and rig.where(STATUS)[-1] == ELSEWHERE  # its own
        await rig.select(A)                                                  # A again
        assert rig.files()["root"] == SIDE and rig.where(STATUS)[-1] == SIDE  # its pick
    asyncio.run(body())


def test_an_open_file_is_closed_by_a_pick(tmp_path):
    # Catches: a file of the old worktree left open in the pane, its relative path then read in the new one.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        await rig.call("open-file", path="README.md")                        # open in the pane
        assert rig.hub.view.file == "README.md" and rig.hub.state()["panels"]["file"] is not None
        await rig.pick(SIDE)                                                 # another worktree
        assert rig.hub.view.file is None and rig.hub.state()["panels"]["file"] is None  # closed, both
    asyncio.run(body())


def test_a_pick_whose_folder_is_gone_falls_back_and_says_so_once(tmp_path):
    # Catches: a session whose picked worktree was removed left on a folder that is no longer there (every read a
    # failure), or a fallback in silence, or the note said at every selection after.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        await rig.pick(SIDE)                                                 # A shows the side worktree
        assert rig.files()["root"] == SIDE                                   # shown
        await rig.select(B)                                                  # meanwhile the side worktree goes
        rig.git.answer_in(MAIN, *LIST, stdout=porcelain(TREES[0], TREES[2]))  # git lists it no more
        await rig.select(A)                                                  # A again
        assert rig.hub.view.picks == () and rig.files()["root"] == MAIN      # its own shown
        assert rig.files()["notes"] == [{"kind": "worktree", "raw": None,
                                         "message": "~/repo-side is gone: the session's own worktree is shown"}]
        assert set(rig.where(STATUS)[-1:]) == {MAIN}                         # read in its own
        await rig.select(B)                                                  # and back once more
        await rig.select(A)                                                  # A again
        assert rig.files()["notes"] == []                                    # said once
    asyncio.run(body())


@pytest.mark.parametrize("git", ["lists it no more", "does not answer"])
def test_a_picked_worktree_taken_away_while_it_is_shown_gives_way_to_the_session_s_own(tmp_path, git):
    """At the next read of the list, Files and the Diff tab alike, with the open file closed; said once."""
    # Catches: «the session's folder is gone», which is not true, and «not a git repository» over a repository, until
    # another session was chosen and this one again; a list of worktrees git does not give, and Files rooted anew at
    # every read.
    async def body():
        rig = WorktreeRig(tmp_path)
        await rig.start()
        await rig.pick(SIDE)
        await rig.call("open-file", path="README.md")
        rig.take_away(SIDE)
        said = {"stdout": porcelain(TREES[0], TREES[2])} if git == "lists it no more" else {"stderr": "made-up", "code": 128}
        rig.git.answer_in(MAIN, *LIST, **said)
        await rig.tree.on_events(rig.row(A), ())                             # the watcher may be first
        reads = []
        for _ in range(3):
            await rig.sessions.poll_once()
            await rig.settle()
            reads.append((rig.files()["root"], [note["message"] for note in rig.files()["notes"]
                                                if "is gone" in note["message"]], len(rig.where(LIST))))
        diff = rig.hub.state()["panels"]["diff"]
        return reads, rig.hub.view.picks, rig.hub.view.file, [one["message"] for one in diff["notes"]], diff["label"]
    reads, picks, file, notes, label = asyncio.run(body())
    said = ["~/repo-side is gone: the session's own worktree is shown"]
    assert [one[:2] for one in reads] == [(MAIN, said)] * 3 and reads[0][2] == reads[2][2]  # read again once
    assert picks == () and file is None                                      # nothing of it is left
    assert label == "no changes yet on main" and not [one for one in notes if "repository" in one]  # the Diff tab is its own


def test_a_path_outside_the_picked_worktree_is_refused_as_outside_a_checkout(tmp_path):
    # Catches: a read under a pick confined to the session's own checkout, or to nothing: a path of the own
    # checkout, a climb out, a link out of the picked worktree read as if inside it (the same cases).
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        rig.fs.add_link(SIDE + "/out", MAIN)                                 # a link that leads out of it
        await rig.start()                                                    # A selected
        await rig.pick(SIDE)                                                 # the side worktree shown
        for path in (MAIN + "/README.md", "../repo/README.md", "out/README.md"):  # absolute, a climb, a link
            for name in ("file", "file-diff"):                               # the file pane's two reads
                answer = await rig.call(name, session=A, path=path)          # refused
                assert answer == {"ok": False, "error": "outside the checkout"}, (name, path)
    asyncio.run(body())


def test_a_pick_leaves_the_row_s_counts_as_they_were(tmp_path):
    # Catches: the row's `+n,-n` taking the other worktree's first group (`+0,-0`, or a subagent's), although the
    # session and its own checkout did not change.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        rig.changed(MAIN, ordinary(b"src/a.py"), numstat=b"3\t1\tsrc/a.py\0")  # the session's own change
        rig.wrote(f"{MAIN}/src/a.py")                                        # its transcript says so
        rig.changed(SIDE, ordinary(b"src/b.py"), numstat=b"5\t0\tsrc/b.py\0")  # a change in the other one
        await rig.start()                                                    # A selected
        assert rig.changes.counts(rig.row(A)) == Counts(3, 1)                # its own first group
        await rig.pick(SIDE)                                                 # the side worktree shown
        await rig.sessions.poll_once()                                       # a poll, the counts read again
        assert rig.changes.counts(rig.row(A)) == Counts(3, 1)                # as they were
        assert rig.hub.state()["panels"]["diff"]["counts"] == {"added": 0, "removed": 0}  # the tab's own first group
        await rig.pick(None)                                                 # its own again
        assert rig.changes.counts(rig.row(A)) == Counts(3, 1)                # read again there
    asyncio.run(body())


def test_touched_by_this_session_is_judged_in_the_worktree_shown(tmp_path):
    # Catches: the session's own edit (`<own>/src/a.py`) respelled onto the picked root and drawn as the session's
    # there; a subagent that works in the picked worktree not counted there; the «touched, no diff» list
    # holding the session's files of its own checkout.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        rig.changed(SIDE, ordinary(b"src/a.py"), ordinary(b"lib/b.py"), numstat=b"4\t0\tsrc/a.py\x001\t1\tlib/b.py\0")
        main = rig.wrote(f"{MAIN}/src/a.py", f"{MAIN}/docs/x.md")            # the session's edits, in its own
        rig.subagent(main, SIDE, f"{SIDE}/lib/b.py", f"{SIDE}/notes.md")     # a subagent's, in the side worktree
        await rig.start()                                                    # A selected
        await rig.pick(SIDE)                                                 # the side worktree shown
        diff = rig.hub.state()["panels"]["diff"]                             # as pushed
        assert diff["first"] == [file_state("lib/b.py", "modified", 1, 1)]   # the subagent's, there
        assert diff["second"] == [file_state("src/a.py", "modified", 4)]     # the same name, not the session's here
        assert diff["listed"] == ["notes.md"]                                # inside the worktree shown only
    asyncio.run(body())


def test_open_link_resolves_in_the_worktree_shown_and_its_refusal_names_it(tmp_path):
    # Catches: a clicked path confined to the picked root but resolved against the session's own folder, a file
    # of the other worktree opened in silence, or a refusal naming the session's checkout.
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        rig.fs.add_file(f"{SIDE}/only-side.txt", "made-up\n")                # a file of the side worktree only
        await rig.start()                                                    # A selected
        await rig.pick(SIDE)                                                 # the side worktree shown
        relative = await rig.call("open-link", text="only-side.txt")         # as the screen shows it
        absolute = await rig.call("open-link", text=f"{SIDE}/only-side.txt")  # written whole
        opened = {"opened": "file", "target": "only-side.txt", "problem": None}  # the pane shows it
        assert relative == absolute == {"ok": True, "result": opened}
        refused = await rig.call("open-link", text=f"{MAIN}/README.md")      # the own checkout's file
        assert refused == {"ok": False, "error": f"not opened: {MAIN}/README.md lies outside the worktree shown, {SIDE}"}
    asyncio.run(body())


def test_with_the_session_below_its_checkout_s_top_the_tree_under_a_pick_is_the_worktree_s_top(tmp_path):
    # Catches: the session's place under its own top looked for in the picked worktree, where it may not exist
    # there; the tree's top under a pick is the picked worktree's top.
    async def body():
        rig = WorktreeRig(tmp_path, cwd=MAIN + "/sub/deep")                  # the session below its top
        rig.fs.add_file(MAIN + "/sub/deep/here.txt", "made-up\n")            # its folder
        await rig.start()                                                    # A selected
        assert rig.files()["root"] == MAIN + "/sub/deep"                     # its own folder, as today
        await rig.pick(AGENT)                                                # the agent's worktree
        listed = [n["name"] for n in rig.files()["listings"][""]["nodes"]]   # its top's names
        assert (rig.files()["root"], listed) == (AGENT, ["README.md"])       # the worktree's top
        await rig.pick(None)                                                 # back
        assert rig.files()["root"] == MAIN + "/sub/deep"                     # the session's folder again
    asyncio.run(body())


def test_a_read_with_no_pick_makes_exactly_today_s_git_calls(tmp_path):
    # Catches: a Diff or tree read that lists the worktrees too (a git call per read, per batch).
    async def body():
        rig = WorktreeRig(tmp_path)                                          # three worktrees
        await rig.start()                                                    # A selected
        for _ in range(40):                                                  # read once more when its watcher runs
            await asyncio.sleep(0)
        rig.git.calls.clear()                                                # from here on
        await rig.call("diff", session=A)                                    # the Diff tab, read
        assert rig.git.calls == [(MAIN, REV_PARSE[0], REV_PARSE[1:]), (MAIN, STATUS[0], STATUS[1:]),
                                 (MAIN, NUMSTAT[0], NUMSTAT[1:])]            # three bounded calls, in the root
    asyncio.run(body())
