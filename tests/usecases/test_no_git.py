"""A machine without git: a session's folder is shown without its git parts, and one plain sentence stands where its changes
would be, in the Diff tab and in a file's lines. Nothing of it is an error: Files lists the folder, the marks and the branch
are left out, the row has no `+n,-n`, and nothing is asked of the person."""
from dataclasses import replace                                              # another CLI's own word on what it can say

import pytest                                                                # one case per CLI

from ade.adapters.git_reader import GitMissing                               # how the reader says it
from tests.usecases.changes_rig import ROOT, DiffRig                         # the Diff tab over fakes
from tests.usecases.tree_rig import TreeRig, make_row, names, run            # Files, and one loop a check

SENTENCE = "git is not installed: nothing to compare"                        # the whole of what is said


async def none(_cwd, _subcommand, *_args):
    """Every question to git, on a machine that has none."""
    raise GitMissing(2, "no such program", "git")                            # nothing is run


@pytest.mark.parametrize("told", [True, False], ids=["Claude Code", "a CLI that names no file it touched"])
def test_the_diff_tab_says_it_once_and_lists_what_is_known(told):
    # Catches: «the changes could not be read» with the system's words under it, the same said twice, a made-up `+0,-0`, or
    # the files the session wrote left out.
    rig = DiffRig()                                                          # its folder
    rig.git.run = none                                                       # no git
    row = rig.session()                                                      # a session in it
    rig.wrote(row, f"{ROOT}/notes.txt")                                      # its transcript names a file
    whose = rig.transcripts._sources.of(row.key)                             # the CLI it runs on
    whose.source = replace(whose.source, can=replace(whose.source.can, touched=told))  # which says so, or does not

    async def body():
        """The tab, then the row's own numbers."""
        panel = await rig.changes.groups(row)                                # as the tab asks
        await rig.changes.refresh(row)                                       # as the slower tick asks
        return panel, rig.changes.counts(row)                                # both
    panel, counts = run(body())                                              # one loop
    assert (panel["label"], panel["notes"], counts) == (SENTENCE, [], None) and "raw" not in panel  # said once
    assert panel["listed"] == (["notes.txt"] if told else []) and panel["first"] == panel["second"] == []


def test_a_files_lines_are_named_not_drawn():
    # Catches: a file of the folder that opens as an error, or as an empty one.
    rig = DiffRig()                                                          # its folder
    rig.git.run = none                                                       # no git
    rig.fs.add_file("notes.txt", "made up\n")                                # a file in it
    said = run(rig.changes.file_diff(rig.session(), "notes.txt"))            # pressed in the list
    assert (said["note"], said["lines"]) == (SENTENCE, []) and "raw" not in said  # the same sentence


def test_files_lists_the_folder_and_says_nothing_of_git():
    # Catches: a tree that is empty, or one that stands under «the marks could not be read».
    rig = TreeRig()                                                          # a folder on the fake disk
    rig.fs.add_file("src/app.py", "made up\n"), rig.fs.add_file("notes.txt", "made up\n")  # with two files
    rig.git.run = none                                                       # no git
    row = make_row()                                                         # a session in it
    rig.select(row)                                                          # the person's selection
    run(rig.tree.follow(row))                                                # its section
    files = rig.pushes.files()                                               # as the page draws it
    assert names(files["listings"][""]) == [["src", "dir", None], ["notes.txt", "file", None]]  # no mark on any
    assert files["notes"] == [] and files["branch"] is None                  # nothing said, no branch
