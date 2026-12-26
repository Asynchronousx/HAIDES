"""A session's folder that is gone for a while (another disk, a `mv` and back), or cannot be read at first: Files lists it
again at the next batch, the watcher's or the slow poll's, and says nothing any more. While it stays away no batch asks
twice at once."""
import errno                                                                 # what the system says of a folder gone

import pytest                                                                # gone later, or from the start on

from tests.usecases.tree_rig import TreeRig, make_row, run                   # Files over a checkout in memory


@pytest.mark.parametrize("seen_before, fault, words", [
    (True, FileNotFoundError(errno.ENOENT, "No such file or directory"), "the session's folder is gone"),
    (False, FileNotFoundError(errno.ENOENT, "No such file or directory"), "the session's folder is gone"),
    (False, PermissionError(errno.EACCES, "Permission denied"), "the session's folder could not be listed"),
], ids=["gone while it is shown", "gone at the start", "not readable at the start"])
def test_files_lists_the_folder_again_once_it_is_back(seen_before, fault, words):
    """The watcher's next batch, or the slow poll's, finds it."""
    # Catches: «the session's folder is gone» for good, beside a head and a Diff that are right.
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("a.txt", "one\n"), rig.fs.add_file("lib/b.txt", "two\n")
    rig.select(row)
    there = rig.fs.list_dir                                                  # the disk with the folder on it

    async def gone(path: str, root: str):
        raise fault

    async def body():
        if seen_before:
            await rig.tree.follow(row)                                       # listed, then taken away
        rig.fs.list_dir = gone
        await (rig.tree.on_events(row, ()) if seen_before else rig.tree.follow(row))
        away = [note["message"] for note in rig.pushes.files()["notes"]]
        rig.fs.list_dir = there                                              # put back
        await rig.tree.on_events(row, ())
        return away, rig.pushes.files()
    away, files = run(body())
    assert away == [words]                                                   # said while it is
    assert files["notes"] == [] and [n["name"] for n in files["listings"][""]["nodes"]] == ["lib", "a.txt"]


def test_a_folder_that_is_being_looked_for_is_not_looked_for_twice():
    """The watcher's first batch comes while the tree still asks git where the session's folder stands."""
    # Catches: every choice of a session with two reads of git and of the disk.
    rig, row, asked = TreeRig(), make_row(), []
    rig.fs.add_file("a.txt", "one\n"), rig.select(row)
    locate = rig.tree._located

    async def slow(one):
        asked.append(one.key)
        await rig.tree.on_events(row, ())                                    # meanwhile
        return await locate(one)
    rig.tree._located = slow
    run(rig.tree.follow(row))
    assert asked == [row.key] and list(rig.pushes.files()["listings"]) == [""]
