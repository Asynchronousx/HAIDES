"""What the Diff tab says when something cannot be read (never a silent empty panel): a folder that is not
a git repository, a git that fails, a record of another shape, a transcript that cannot be read or holds a line that
does not parse, a repository with no commit. Each is a `Problem` in the panel's notes, with what can still be shown.
"""
import asyncio                                                               # the use case is async

from ade.adapters.git_reader import GitResult                                # a scripted answer
from tests.usecases.changes_rig import (NUMSTAT, REV_PARSE, ROOT, STATUS, DiffRig, file_state, ordinary,  # the rig
                                        status, untracked)

NOT_REPO = "fatal: not a git repository (or any of the parent directories): .git\n"  # git's own words (the fake's)


def read(rig: DiffRig, row=None) -> tuple:
    """The row's panel and, after a refresh, its counts."""
    row = row or rig.session()                                               # the default session
    async def body():
        panel = await rig.changes.groups(row)                                # the Diff tab
        await rig.changes.refresh(row)                                       # the counts
        return panel, rig.changes.counts(row)                                # both
    return asyncio.run(body())                                               # one loop


def test_not_a_repository_lists_the_touched_paths_and_says_why():
    # Catches: a folder outside any repository drawn as an empty Diff tab, or given made-up counts.
    rig = DiffRig()                                                          # git: «not a git repository»
    row = rig.session()                                                      # the session
    rig.wrote(row, f"{ROOT}/notes.txt")                                      # it edited a file
    panel, counts = read(rig, row)                                           # the tab and the counts
    assert panel == {"label": "not a git repository: nothing to compare", "first": [], "second": [],
                     "listed": ["notes.txt"], "counts": {"added": 0, "removed": 0},
                     "notes": [], "version": 0, "shown": {"lines": 200, "filter_from": 12}}  # said once, by the
                                                                             # label; how files show
    assert counts is None                                                    # no `+n,-n` on its row


def test_failing_git_is_a_git_problem_with_its_words():
    # Catches: a status call that failed drawn as «no changes», or its stderr lost.
    rig = DiffRig()                                                          # a checkout
    rig.repository(ordinary(b"src/a.py"))                                    # rev-parse answers
    rig.git.answer(*STATUS, code=128, stderr="fatal: detected dubious ownership in repository\n")
    panel, counts = read(rig)                                                # the tab and the counts
    assert panel["label"] == "the changes could not be read: nothing to compare" and counts is None
    assert panel["notes"] == [{"kind": "git", "message": "git status exited 128: fatal: detected dubious "
                               "ownership in repository", "raw": "fatal: detected dubious ownership in repository\n"}]


def test_malformed_record_is_a_git_problem_with_the_raw_output():
    # Catches: a record of another shape (a newer git) skipped in silence, or the panel left out.
    rig = DiffRig()                                                          # a checkout
    rig.repository()                                                         # rev-parse, numstat
    raw = status(ordinary(b"src/a.py"), b"9 something new")                  # a record kind git does not document
    rig.git.answer(*STATUS, stdout=raw)                                      # printed by git
    panel, _counts = read(rig)                                               # the tab
    assert panel["notes"] == [{"kind": "git", "message": "git status: unknown record '9 something new'",
                               "raw": raw.decode()}]                         # with what git printed
    timed_out = DiffRig()                                                    # a git that does not answer in time
    timed_out.repository()                                                   # rev-parse answers
    timed_out.git.answer(*NUMSTAT, code=None)                                # numstat timed out
    assert read(timed_out)[0]["notes"][0]["message"] == "git diff --numstat timed out: nothing said"


def test_unreadable_transcript_and_bad_line_are_noted():
    # Catches: a transcript that cannot be read treated as «nothing touched» (every change in the other group, the
    # row's counts +0), or a line that does not parse dropped in silence.
    rig = DiffRig()                                                          # a checkout
    rig.repository(ordinary(b"src/a.py"), numstat=b"3\t1\tsrc/a.py\x00")     # one change
    row = rig.session()                                                      # the session
    path = rig.wrote(row, f"{ROOT}/src/a.py")                                # it edited it
    rig.reader.append(path, b"{not json\n")                                  # then a line that does not parse
    panel, counts = read(rig, row)                                           # the tab and the counts
    assert panel["first"] == [file_state("src/a.py", "modified", 3, 1)]      # what was read still counts
    assert [n["kind"] for n in panel["notes"]] == ["transcript"] and counts is not None  # the bad line, said

    async def gone(session_id):
        """A configuration folder that is not there (a wrong `CLAUDE_CONFIG_DIR`)."""
        raise FileNotFoundError(2, "No such file or directory", "/made-up-config")
    rig.reader.find_transcript = gone                                        # every read fails
    panel, counts = read(rig, row)                                           # the tab and the counts
    assert panel["second"] == [file_state("src/a.py", "modified", 3, 1)] and counts is None  # not known: no +0
    assert panel["notes"][0]["kind"] == "transcript" and "could not be read" in panel["notes"][0]["message"]


def test_no_commit_every_file_added():
    # Catches: a repository with no commit shown as a failure (numstat against a HEAD that does not exist) instead
    # of every file as added.
    rig = DiffRig()                                                          # a new repository
    rig.repository(ordinary(b"a.py", b"A."), untracked(b"b.txt"), oid=b"(initial)")  # one added, one untracked
    rig.git.answer(*NUMSTAT, code=128, stderr="fatal: bad revision 'HEAD'\n")  # what numstat would say
    rig.fs.add_file("a.py", "1\n2\n"), rig.fs.add_file("b.txt", "1\n")       # their lines
    row = rig.session()                                                      # the session
    rig.wrote(row, f"{ROOT}/a.py")                                           # it wrote a.py
    panel, counts = read(rig, row)                                           # the tab and the counts
    assert panel["label"] == "2 files · no commit yet on main: every file as added"
    assert panel["first"] == [file_state("a.py", "added", 2)] and panel["second"] == [file_state("b.txt", "untracked", 1)]
    assert panel["notes"] == [{"kind": "git", "message": "the repository has no commit yet: every file is shown "
                               "as added", "raw": None}] and counts.added == 2
    assert all(call[1] != "diff" for call in rig.git.calls)                  # numstat never asked


def test_binary_and_unreadable_files_are_named_not_counted():
    # Catches: a binary file counted as text (its bytes split into made-up lines), or a file that cannot be read
    # given numbers.
    rig = DiffRig()                                                          # a checkout
    rig.repository(ordinary(b"logo.png"), untracked(b"blob.bin"), untracked(b"gone.txt"),
                   numstat=b"-\t-\tlogo.png\x00")                            # git: binary
    rig.fs.add_file("blob.bin", b"\x00\x01\x02")                             # not text; `gone.txt` is not on disk
    panel, counts = read(rig)                                                # the tab
    assert panel["second"] == [file_state("logo.png", "binary", drawable=False),
                               file_state("blob.bin", "binary", drawable=False), file_state("gone.txt", "untracked")]
    assert panel["label"] == "3 files · uncommitted, against HEAD on main" and counts.added == 0


def test_a_file_whose_text_is_elsewhere_is_listed_and_not_fetched_for_its_numbers():
    # Catches: each file a cloud service keeps for the person fetched by itself, one after the other, because the
    # checkout it lies in has changed somewhere.
    rig = DiffRig()                                                          # a checkout
    rig.repository(untracked(b"later.txt"), untracked(b"here.txt"))          # two files git does not track
    rig.fs.elsewhere.add(rig.fs.add_file("later.txt", "1\n2\n")), rig.fs.add_file("here.txt", "1\n")  # one is away
    panel, _counts = read(rig)                                               # the tab, then a refresh of it
    assert panel["second"] == [file_state("later.txt", "untracked"), file_state("here.txt", "untracked", 1)]  # both
    assert rig.fs.fetched == []                                              # nobody asked for it
    rig.git.answer(*STATUS, "--", ":(literal)later.txt", stdout=status(untracked(b"later.txt")))  # asked of that one
    shown = asyncio.run(rig.changes.file_diff(rig.session(), "later.txt"))   # its lines, once somebody does
    assert [line["text"] for line in shown["lines"]] == ["1", "2"] and rig.fs.fetched == [f"{ROOT}/later.txt"]  # fetched once
    panel, _counts = read(rig)                                               # the next refresh
    assert panel["second"][0] == file_state("later.txt", "untracked", 2)     # counted: it is here now


def test_untracked_line_counts_stop_at_the_tab_cap(monkeypatch):
    # Catches: untracked files read whole however many and however large (the tab's total cap not kept).
    monkeypatch.setattr("ade.usecases.changes.DIFF_TAB_MAX_BYTES", 10)       # a tiny cap for the test
    rig = DiffRig()                                                          # a checkout
    rig.repository(untracked(b"a.txt"), untracked(b"b.txt"))                 # two untracked files
    rig.fs.add_file("a.txt", "123456789\n"), rig.fs.add_file("b.txt", "1\n")  # the whole cap, then 2 bytes
    panel, _counts = read(rig)                                               # the tab
    assert panel["second"] == [file_state("a.txt", "untracked", 1), file_state("b.txt", "untracked")]  # cap spent
