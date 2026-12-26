"""The Files tree of a session started below its checkout's top, and the branch beside it.
The tree is the folder the session was started in, its `cwd`; every path the
commands take (`open-file`, `file`, `file-diff`) is relative to the checkout, so each node carries that path too.
The branch and its ahead count come from the same status call as the marks. Over the real `Changes`.
"""
import pytest                                                                # the refusals

from ade.model.changes import Counts, FileEntry, Status                      # what git reported
from ade.model.paths import OutsideRoot                                      # a path above the session's folder
from tests.usecases.changes_rig import HASH                                  # the commit of its git
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # the rig

SUB = f"{ROOT}/sub"                                                          # where the session was started


def below(rig: TreeRig):
    """A checkout with a file at its top and a folder `sub` with its own; a row started in `sub`."""
    rig.fs.add_file("top.py", "t\n"), rig.fs.add_file("sub/a.py", "a = 1\n"), rig.fs.add_file("sub/lib/b.py", "b\n")
    rig.git.roots[SUB] = ROOT                                                # git's top level is the checkout
    rig.git.entries = [FileEntry("sub/a.py", Status.MODIFIED, Counts(1, 1)), FileEntry("top.py", Status.MODIFIED),
                       FileEntry("sub/lib/gone.py", Status.DELETED, Counts(0, 2))]  # two in sub, one above it
    row = make_row(cwd=SUB)                                                  # started inside it
    rig.select(row)
    return row


def nodes(listing) -> list:
    """`[name, path, checkout_path, mark]` of each node."""
    return [[n["name"], n["path"], n["checkout_path"], n["mark"]] for n in listing["nodes"]]


def test_a_session_below_the_top_lists_its_own_folder():
    # Catches: a session in a subfolder listed as nothing (or as the whole checkout), a node whose click opens
    # another file, or the marks of other files than those listed.
    rig = TreeRig()
    row = below(rig)

    async def body():
        await rig.tree.follow(row)                                           # the session's folder, listed
        return await rig.tree.listing(row, "lib")                            # one level down
    lib = run(body())
    files = rig.pushes.files()                                               # as pushed
    assert files["root"] == SUB and files["notes"] == []                     # its folder, nothing to say
    assert [files["top"], files["base"]] == ["/home/user/project-1", "sub"]  # its checkout, its place in it
    assert nodes(files["listings"][""]) == [["lib", "lib", "sub/lib", "modified"],
                                            ["a.py", "a.py", "sub/a.py", "modified"]]  # sub's, nothing above it
    assert nodes(lib) == [["b.py", "lib/b.py", "sub/lib/b.py", None], ["gone.py", "lib/gone.py", "sub/lib/gone.py",
                                                                       "deleted"]]  # the deleted one put back
    text = run(rig.tree.file_text(row, files["listings"][""]["nodes"][1]["checkout_path"]))  # what a click sends
    assert text["lines"] == [[["", "a = 1"]]]                                # the right file


def test_nothing_above_the_sessions_folder_is_listed():
    # Catches: `ls ..` from a subfolder listing its checkout's top.
    rig = TreeRig()
    row = below(rig)
    for path in ("..", "../top.py", "/home/user/project-1", "lib/../.."):     # four ways above it
        with pytest.raises(OutsideRoot):
            run(rig.tree.listing(row, path))


def test_the_branch_and_its_ahead_count_are_pushed():
    # Catches: a Files head with no branch where git says it, or an ahead count where there is no upstream.
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("a.py", "a\n")
    rig.select(row)
    run(rig.tree.follow(row))
    assert (rig.pushes.files()["branch"], rig.pushes.files()["ahead"]) == ("main", None)  # no upstream: no count
    rig.git.ahead = 2                                                        # two commits ahead of its upstream
    run(rig.tree.follow(row))
    assert (rig.pushes.files()["branch"], rig.pushes.files()["ahead"]) == ("main", 2)
    rig.git.head, rig.git.ahead = b"(detached)", None                        # a commit checked out: it is named
    run(rig.tree.follow(row))
    assert rig.pushes.files()["branch"] == HASH.decode()[:7]
