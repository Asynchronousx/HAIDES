"""`model/changes`: git's bytes → file entries, the two groups and their counts.

Every literal below is what git 2.54.0 printed in a throwaway repository (made-up files) for
`git status --porcelain=v2 --branch -z --untracked-files=all` and `git diff --numstat -z HEAD`; the tests run no git.
"""
import dataclasses                                                           # counts joined, as the use case does

import pytest                                                                # tables of cases

from ade.model import changes                                                # under test
from ade.model.changes import Counts, FileEntry, Groups, Status, StatusReport  # the records

# Changes against HEAD: a binary file, a deleted file, two modified files, a rename (with a space), an untracked file.
STATUS = (b"# branch.oid 2183497c7866b2f6d743cf67aad96830102eaae4\x00# branch.head main\x00"
          b"1 .M N... 100644 100644 100644 677273046bce3115f56c248238f3b83f77cfc239 "
          b"677273046bce3115f56c248238f3b83f77cfc239 blob.bin\x00"
          b"1 .D N... 100644 100644 000000 a85183acc587065f14e843f254ad4336890f4c46 "
          b"a85183acc587065f14e843f254ad4336890f4c46 gone.txt\x00"
          b"1 .M N... 100644 100644 100644 4cb29ea38f70d7c61b2a3a25b02e3bdf44905402 "
          b"4cb29ea38f70d7c61b2a3a25b02e3bdf44905402 keep.txt\x00"
          b"1 MM N... 100644 100644 100644 587be6b4c3f93f93c489c0111bba5596147a26cb "
          b"b77b4eb1d946f923f61785536da9ca5af6909f06 mod.txt\x00"
          b"2 R. N... 100644 100644 100644 940532533944dd159bfd11136fac2ee35872de38 "
          b"940532533944dd159bfd11136fac2ee35872de38 R100 new name.txt\x00old name.txt\x00"
          b"? untracked file.txt\x00")
NUMSTAT = (b"-\t-\tblob.bin\x000\t2\tgone.txt\x002\t1\tkeep.txt\x002\t0\tmod.txt\x00"
           b"0\t0\t\x00old name.txt\x00new name.txt\x00")                     # a rename: empty path, then old, new
NO_COMMIT = (b"# branch.oid (initial)\x00# branch.head main\x00"
             b"1 A. N... 000000 100644 100644 0000000000000000000000000000000000000000 "
             b"61780798228d17af2d34fce4cfbdf35556832472 b.txt\x00? a.txt\x00")  # `git init`, one file added
AHEAD = (b"# branch.oid e1a9c9943b86de7bb9a5ae57ebe907e113d8f7c6\x00# branch.head main\x00"
         b"# branch.upstream origin/main\x00# branch.ab +2 -0\x00")           # two commits ahead, nothing changed
DETACHED = b"# branch.oid e1a9c9943b86de7bb9a5ae57ebe907e113d8f7c6\x00# branch.head (detached)\x00"
MIXED = (b"# branch.oid 43a692959d9bd299897a08409d1a61236c6045e2\x00# branch.head main\x00"
         b"1 A. N... 000000 100644 100644 0000000000000000000000000000000000000000 "
         b"565bef27706cdc5e3fff180c47d893eb8750e94c .gitmodules\x00"
         b"1 A. N... 000000 100644 100644 0000000000000000000000000000000000000000 "
         b"3dab7f78129f1549751bb839e60bf03319d60ef0 nonl.txt\x00"
         b"1 AM S.M. 000000 160000 160000 0000000000000000000000000000000000000000 "
         b"aa82c2f94cd726480aee8798e4d2bade0d0abc51 sub\x00"
         b"u UU N... 100644 100644 100644 100644 df967b96a579e45a18b8251732d16804b2e56a55 "
         b"351be5bf6e17c59ea560546d69654115ecb2fd8d e45c9c2666d44e0327c1f9c239a74c508336053e x.txt\x00")  # a merge
REMOVED_FROM_INDEX = (b"# branch.oid 6ed7a753e82da4a4bfc7d61d6ba79e8343785cf5\x00# branch.head main\x00"
                      b"1 D. N... 100644 000000 000000 4286f428e3b19fe84de503916ce0e7dc8deefea1 "
                      b"0000000000000000000000000000000000000000 rm.txt\x00")  # after `git rm rm.txt`
ROOT = "/home/user/project-1"                                                # the checkout, made up


def test_parse_status_of_each_change():
    """Modified, deleted, binary (as git's status names it: modified), renamed with its source, untracked."""
    assert changes.parse_status(STATUS) == StatusReport("main", None, False, (
        FileEntry("blob.bin", Status.MODIFIED), FileEntry("gone.txt", Status.DELETED),
        FileEntry("keep.txt", Status.MODIFIED), FileEntry("mod.txt", Status.MODIFIED),
        FileEntry("new name.txt", Status.RENAMED, old_path="old name.txt"),
        FileEntry("untracked file.txt", Status.UNTRACKED)))                  # written out, git's order


def test_parse_status_branch_headers():
    """No commit yet; an upstream with an ahead count; a detached HEAD; no upstream gives no count."""
    assert changes.parse_status(NO_COMMIT) == StatusReport("main", None, True, (
        FileEntry("b.txt", Status.ADDED), FileEntry("a.txt", Status.UNTRACKED)))  # every file as added
    assert changes.parse_status(AHEAD) == StatusReport("main", 2, False, ())  # two ahead
    assert changes.parse_status(DETACHED) == StatusReport(None, None, False, (), "e1a9c99")  # no branch: its commit
    assert changes.parse_status(b"") == StatusReport(None, None, False, ())  # nothing at all


def test_parse_status_submodule_and_conflict_not_drawable():
    """A gitlink and an unmerged file are named with their status, not drawn; files added to the index are added."""
    assert changes.parse_status(MIXED).entries == (
        FileEntry(".gitmodules", Status.ADDED), FileEntry("nonl.txt", Status.ADDED),
        FileEntry("sub", Status.SUBMODULE, drawable=False), FileEntry("x.txt", Status.CONFLICT, drawable=False))


def test_parse_status_other_shapes():
    """A copy is added; a whole untracked folder keeps its slash; ignored records and other headers are skipped."""
    copy = (b"2 C. N... 100644 100644 100644 940532533944dd159bfd11136fac2ee35872de38 "
            b"940532533944dd159bfd11136fac2ee35872de38 C100 copy.txt\x00src.txt\x00")  # the shape of a copy
    extra = b"# stash 3\x00! build/out.o\x00? newdir/\x00"                   # a stash header, ignored, a folder
    assert changes.parse_status(copy + extra).entries == (
        FileEntry("copy.txt", Status.ADDED), FileEntry("newdir/", Status.UNTRACKED))
    assert changes.parse_status(b"? caf\xc3\xa9 \xff.txt\x00").entries[0].path == "café \udcff.txt"  # bytes kept
    assert changes.parse_status(REMOVED_FROM_INDEX).entries == (FileEntry("rm.txt", Status.DELETED),)  # `D.`


@pytest.mark.parametrize("raw", [
    b"1 .M N... 100644 keep.txt\x00",                                        # too few fields
    b"2 R. N... 100644 100644 100644 9405 9405 R100 new.txt\x00",            # a rename without its source
    b"x something new\x00",                                                  # a record type git never wrote
    b"# branch.ab two -0\x00",                                               # a malformed ahead count
    b"? \x00",                                                               # an untracked record with no path
])
def test_parse_status_refuses_malformed_records(raw):
    """A record of another shape raises `ValueError` naming it, never skipped."""
    # Catches: a changed git output read as «no changes» (a silent empty Diff tab).
    with pytest.raises(ValueError):                                          # said
        changes.parse_status(raw)                                            # parsed


def test_parse_numstat():
    """Path → counts, None for a binary file, a rename keyed by its new path."""
    assert changes.parse_numstat(NUMSTAT) == {
        "blob.bin": None, "gone.txt": Counts(0, 2), "keep.txt": Counts(2, 1), "mod.txt": Counts(2, 0),
        "new name.txt": Counts(0, 0)}                                        # written out
    assert changes.parse_numstat(b"") == {}                                  # nothing changed
    for raw in (b"2\t1\x00", b"x\t1\tkeep.txt\x00", b"2\t-\tkeep.txt\x00", b"0\t0\t\x00only-old.txt\x00"):
        with pytest.raises(ValueError):                                      # a malformed record, said
            changes.parse_numstat(raw)                                       # parsed


def with_counts(report):
    """The entries with their numstat counts joined, as the use case does."""
    counts = changes.parse_numstat(NUMSTAT)                                  # path → counts
    return [dataclasses.replace(e, counts=counts.get(e.path)) for e in report.entries]  # joined


def test_split_groups_touched_untouched_subagent_outside():
    """Touched and changed files first, the others second, touched paths git does not
    report listed by name (inside: relative; outside the root: as written)."""
    # Catches: a file the session edited shown among «other changes» (or the reverse), a subagent's path lost,
    # or a path outside the checkout given a diff.
    touched = {ROOT + "/keep.txt",                                           # the session's own edit
               ROOT + "/new name.txt",                                       # a subagent's edit (unioned in)
               ROOT + "/ignored.log",                                        # touched, git says nothing
               "/home/user/elsewhere/x.py"}                                  # outside the checkout
    groups = changes.split_groups(with_counts(changes.parse_status(STATUS)), touched, ROOT)  # sorted
    assert [e.path for e in groups.first] == ["keep.txt", "new name.txt"]    # git's order
    assert [e.path for e in groups.second] == ["blob.bin", "gone.txt", "mod.txt", "untracked file.txt"]
    assert groups.listed == ("ignored.log", "/home/user/elsewhere/x.py")     # inside first, then outside
    assert changes.sum_counts(groups.first) == Counts(2, 1)                  # the row's `+2,-1`
    assert changes.sum_counts(groups.second) == Counts(2, 2)                 # binary and untracked add nothing


def test_split_groups_by_a_rename_source_and_a_whole_folder():
    """A touched old name claims its rename; a touched file inside an untracked folder claims the folder."""
    entries = changes.parse_status(STATUS).entries + (FileEntry("newdir/", Status.UNTRACKED),)
    groups = changes.split_groups(entries, {ROOT + "/old name.txt", ROOT + "/newdir/a.py"}, ROOT)
    assert [e.path for e in groups.first] == ["new name.txt", "newdir/"] and groups.listed == ()


def test_split_groups_with_no_transcript_and_a_slash_root():
    """No touched path: every change in the second group; a root given with a trailing slash."""
    entries = changes.parse_status(STATUS).entries                           # six changes
    assert changes.split_groups(entries, frozenset(), ROOT) == Groups((), (), entries)  # nothing is the session's
    assert [e.path for e in changes.split_groups(entries, {ROOT + "/gone.txt"}, ROOT + "/").first] == ["gone.txt"]
    assert changes.split_groups((), {ROOT, ROOT + "/x"}, ROOT).listed == ("x",)  # the root itself is no file


def test_sum_counts():
    """Sums of added and removed lines; files without numbers add nothing; an empty group is +0,-0."""
    assert changes.sum_counts([FileEntry("a", Status.MODIFIED, Counts(3, 1)), FileEntry("b", Status.BINARY),
                               FileEntry("c", Status.ADDED, Counts(10, 0))]) == Counts(13, 1)
    assert changes.sum_counts([]) == Counts(0, 0)                            # nothing changed
