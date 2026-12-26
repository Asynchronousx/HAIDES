"""The two diff groups: «this session's files» are the paths its conversations and its subagents
edited that git reports as changed; every other change of the checkout is «other changes in this folder»; a row's
`+n,-n` is the first group's sums and nothing else. Git's answers are scripted record by record and the expected
groups are written out.
"""
import asyncio                                                               # the use case is async

from ade.model.changes import Counts                                         # a row's `+n,-n`
from tests.usecases.changes_rig import (NUMSTAT, REV_PARSE, ROOT, STATUS, DiffRig, edit, file_state, jsonl,  # the rig
                                        located, ordinary, status, untracked)
from tests.usecases.rig import Rig, entry                                    # the real wiring, for the pushed rows

SID_A = "00000000-0000-4000-8000-00000000000a"                               # row A's first conversation (rig.entry)
SID_A2 = "00000000-0000-4000-8000-0000000000a2"                              # after `/clear` or `/branch`
NUMBERS = b"3\t1\tsrc/a.py\x002\t0\tREADME.md\x00"                           # numstat: a.py +3,-1; README.md +2


def test_touched_first_others_second():
    # Catches: groups not split by the transcript (every change in one group), a touched file that git does not
    # report silently dropped, an untracked file left without its lines counted, or the groups out of git's order.
    async def body():
        rig = DiffRig()                                                      # a checkout in memory
        rig.repository(ordinary(b"src/a.py"), ordinary(b"README.md"), untracked(b"notes.txt"), numstat=NUMBERS)
        rig.fs.add_file("notes.txt", "one\ntwo\nthree\nfour\n")              # four lines, untracked
        row = rig.session()                                                  # the session
        rig.wrote(row, f"{ROOT}/src/a.py", f"{ROOT}/notes.txt", f"{ROOT}/docs/clean.md", "/home/user/elsewhere/x.py")
        panel = await rig.changes.groups(row)                                # the Diff tab
        assert panel == {
            "label": "3 files · uncommitted, against HEAD on main",          # every changed file of the checkout
            "first": [file_state("src/a.py", "modified", 3, 1), file_state("notes.txt", "untracked", 4)],
            "listed": ["docs/clean.md", "/home/user/elsewhere/x.py"],        # touched, not reported: inside, outside
            "second": [file_state("README.md", "modified", 2)],              # another session's, a shell's, a person's
            "counts": {"added": 7, "removed": 1},                            # the first group's sums
            "notes": [],                                                     # nothing went wrong
            "version": 0,                                                    # no batch yet (the panel's stamp)
            "shown": {"lines": 200, "filter_from": 12},                      # 200 lines at a time; the filter
        }
        assert rig.git.calls == [(ROOT, *REV_PARSE[:1], REV_PARSE[1:]), (ROOT, STATUS[0], STATUS[1:]),
                                 (ROOT, NUMSTAT[0], NUMSTAT[1:])]            # three bounded calls, in the root
    asyncio.run(body())


def test_a_cli_that_names_no_file_has_every_change_in_one_group_told_so():
    """No change is called another's, and the row gets no sum: which of them are the session's is not known."""
    # Catches: the file that a session of another CLI has just written called «other changes», as if somebody else had
    # made it.
    async def body():
        rig = DiffRig()                                                      # a checkout in memory
        rig.repository(ordinary(b"src/a.py"), ordinary(b"README.md"), numstat=NUMBERS)
        row = rig.session(); rig.names_no_file()                             # its CLI says nothing of its files
        panel = await rig.changes.groups(row)                                # the Diff tab
        assert (panel["untold"], panel["first"], panel["listed"]) == (True, [], [])
        assert panel["second"] == [file_state("src/a.py", "modified", 3, 1), file_state("README.md", "modified", 2)]
        assert (await rig.changes._read(row))[1] is None                           # never `+0,-0`
    asyncio.run(body())


def test_subagent_paths_included():
    # Catches: a subagent that works in the checkout leaving its edits in «other changes» (its own transcript
    # never read), so the session's own work is missing from its first group and from its row's counts.
    async def body():
        rig = DiffRig()                                                      # a checkout in memory
        rig.repository(ordinary(b"lib/helper.py"), ordinary(b"README.md"),
                       numstat=b"5\t0\tlib/helper.py\x002\t0\tREADME.md\x00")
        row = rig.session()                                                  # the session
        main = rig.wrote(row)                                                # its own transcript edits nothing
        rig.reader.add_subagent(main, "a1b2c3", jsonl(edit(f"{ROOT}/lib/helper.py")), {"agentType": "general"})
        panel = await rig.changes.groups(row)                                # the Diff tab
        assert panel["first"] == [file_state("lib/helper.py", "modified", 5)]  # the subagent's edit is the session's
        assert panel["second"] == [file_state("README.md", "modified", 2)]   # the rest is not
        assert panel["counts"] == {"added": 5, "removed": 0}                 # and counts
    asyncio.run(body())


def test_worktree_subagent_paths_excluded():
    # Catches: a subagent with a worktree of its own (under <checkout>/.claude/worktrees/) counted as the
    # session's: its untracked worktree, reported whole by the main checkout's status, would join the first group.
    async def body():
        rig = DiffRig()                                                      # a checkout in memory
        rig.repository(ordinary(b"src/a.py"), untracked(b".claude/worktrees/w1/"), numstat=b"3\t1\tsrc/a.py\x00")
        row = rig.session()                                                  # the session
        main = rig.wrote(row, f"{ROOT}/src/a.py")                            # the session's own edit
        worktree = f"{ROOT}/.claude/worktrees/w1"                            # the subagent's checkout
        rig.reader.add_subagent(main, "d4e5f6", jsonl(edit(f"{worktree}/lib/w.py", cwd=worktree)), {})
        panel = await rig.changes.groups(row)                                # the Diff tab
        assert panel["first"] == [file_state("src/a.py", "modified", 3, 1)]  # the session's own file only
        assert panel["second"] == [file_state(".claude/worktrees/w1/", "untracked")]  # the worktree: not the session's
        assert panel["listed"] == []                                         # its path is not listed either
    asyncio.run(body())


def test_union_over_the_row_s_conversations():
    # Catches: touched paths read from the row's current conversation only, so that after `/clear` or `/branch`
    # the files the earlier conversation edited fall out of the session's group.
    async def body():
        rig = DiffRig()                                                      # a checkout in memory
        rig.repository(ordinary(b"src/a.py"), ordinary(b"src/b.py"), ordinary(b"README.md"),
                       numstat=b"3\t1\tsrc/a.py\x001\t1\tsrc/b.py\x002\t0\tREADME.md\x00")
        first = rig.session()                                                # the row with its first conversation
        rig.wrote(first, f"{ROOT}/src/a.py")                                 # edited there
        rig.transcripts.carry([first])                                       # a poll saw it
        later = rig.session(sessionId=SID_A2)                                # the same row after `/clear`
        rig.wrote(later, f"{ROOT}/src/b.py")                                 # edited in the new conversation
        panel = await rig.changes.groups(later)                              # the Diff tab now
        assert [f["path"] for f in panel["first"]] == ["src/a.py", "src/b.py"]  # both conversations, git's order
        assert panel["second"] == [file_state("README.md", "modified", 2)]   # the rest
        assert panel["counts"] == {"added": 4, "removed": 2}                 # the union's sums
    asyncio.run(body())


def test_row_counts_are_first_group_sums(tmp_path):
    # Catches: a row's `+n,-n` taken from the whole checkout (two sessions in one folder showing the same
    # numbers), or counts never reaching the pushed row.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b"), entry("0000000c")])  # three in one folder
        git = rig.adapters.git                                               # the fake git of the real wiring
        git.answer(*REV_PARSE, stdout=located(ROOT))                         # one checkout
        git.answer(*STATUS, stdout=status(ordinary(b"src/a.py"), ordinary(b"README.md")))
        git.answer(*NUMSTAT, stdout=NUMBERS)                                 # a.py +3,-1; README.md +2
        await rig.sessions.poll_once()                                       # the rows
        a, b, c = (rig.row(key) for key in ("0000000a", "0000000b", "0000000c"))
        rig.transcripts_reader.write(a.session_id, jsonl(edit(f"{ROOT}/src/a.py")))  # A edited a.py
        rig.transcripts_reader.write(b.session_id, jsonl(edit(f"{ROOT}/README.md")))  # B edited README.md
        changes = rig.backend.changes                                        # the use case of the real wiring
        assert changes.counts(a) is None                                     # not computed yet
        for row in (a, b, c):                                                # the counts tick
            await changes.refresh(row)                                       # one status call each
        assert (changes.counts(a), changes.counts(b), changes.counts(c)) == (Counts(3, 1), Counts(2, 0), Counts(0, 0))
        await rig.sessions.poll_once()                                       # the rows again
        pushed = {r["key"]: r["counts"] for r in rig.hub.state()["rows"]}    # what the page draws
        assert pushed == {"0000000a": {"added": 3, "removed": 1}, "0000000b": {"added": 2, "removed": 0},
                          "0000000c": {"added": 0, "removed": 0}}            # each row its own first group
    asyncio.run(body())
