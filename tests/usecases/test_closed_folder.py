"""A folder in which git is not run, through the backend (`usecases._asked`, `usecases._checkout`): another folder than the
session's own is asked only as a worktree of the same repository, or when nothing it says is unknown to be harmless.
Otherwise its files are shown and its changes are not, with the reason. The real wiring over the fakes
(`tests/usecases/worked_rig.py`), whose git would answer everywhere: that it is not asked is seen, not believed. Every
value is made up."""
import asyncio                                                               # the use cases are async

import pytest                                                                # parametrised cases

from ade.adapters.git_place import GitPlaces                                 # what is where on a disk
from ade.model.conversation import Said                                      # what a conversation says, of any CLI
from ade.model.path_form import WINDOWS                                      # the third host's paths
from ade.usecases._asked import UNOPENED, Asked                              # the options that keep out of submodules
from tests.fakes.git_reader import FakeGitReader                             # what was run, and where
from tests.fakes.source import FakeConversations                             # the history of another one
from tests.usecases.changes_rig import DIFF, NUMSTAT, REV_PARSE, STATUS, file_state, ordinary, status  # git's lines
from tests.usecases.third_rig import ThirdFs                                 # that host's disk, in memory
from tests.usecases.two_rig import beside, its, there                        # a session of another CLI
from tests.usecases.worked_rig import CLONE, OWN_ROWS, WorkedRig, worked      # the rig, a clone beside it
from tests.usecases.worktree_rig import A, AGENT, MAIN, SIDE                 # the row; its repository's worktrees

FILTER = '[filter "x"]\n\tclean = made-up program\n'                        # a setting that names a program
SAID = "git is not run in this folder: its own settings could start a program"  # the one line for its changes
WHY = "filter.x.clean (config)"                                              # on hover: the setting and its file
ONE = ":(literal)src/a.py"                                                   # the pathspec of one file


def shown(tmp_path, settings: str) -> WorkedRig:
    """The rig with a clone that says `settings`, one file of it changed, and a session of `A` that read in it."""
    rig = WorkedRig(tmp_path)                                                # A in a repository of three worktrees
    rig.clone(CLONE, "src", settings=settings)                               # a checkout beside it
    rig.changed(CLONE, ordinary(b"src/a.py"), numstat=b"2\t1\tsrc/a.py\0")  # its change, if git is asked
    rig.git.answer_in(CLONE, *STATUS, "--", ONE, stdout=status(ordinary(b"src/a.py")))  # of the one file
    rig.git.answer_in(CLONE, *DIFF, ONE, stdout=b"@@ -1,1 +1,1 @@\n-made-up old\n+made-up new\n")  # and its lines
    rig.transcript(A, worked("t1", "Edit", f"{CLONE}/src/a.py"))             # what brings it into the list
    return rig                                                               # not started


async def used(rig: WorkedRig, folder: str, key: str = A) -> None:
    """Everything a page does with a folder it picked in Files, for the session `key`, which is the selected one."""
    assert (await rig.pick(folder))["ok"]                                    # accepted: it stays in the switch
    for name, args in (("diff", {}), ("file-diff", {"path": "src/a.py"}), ("file", {"path": "src/a.py"}),
                       ("ls", {"path": "src"}), ("open-file", {"path": "src/a.py"}), ("worktrees", {}),
                       ("open-link", {"text": "src/a.py"})):                 # its reads, a row of it, a click
        answer = await rig.call(name, **({} if name in ("open-file", "open-link") else {"session": key}), **args)
        assert answer["ok"], (name, answer)                                  # each answers
    await rig.sessions.poll_once()                                           # a poll, the counts read again
    await rig.settle()                                                       # and what it started


def ran_in(rig: WorkedRig, folder: str) -> list[tuple]:
    """The lines git ran in `folder`, or under it."""
    return [(sub, *args) for cwd, sub, args in rig.git.calls if cwd == folder or cwd.startswith(folder + "/")]


def test_a_closed_folder_shows_its_files_and_says_why_its_changes_are_not_shown(tmp_path):
    # Catches: git run once more somewhere on the way (the tree's marks, the counts, one file's lines); the folder taken
    # out of the switch, or empty; the reason missing, said twice, or given as a failure.
    async def body():
        rig = shown(tmp_path, FILTER)                                        # it names a program
        await rig.start()                                                    # A selected
        assert await rig.rows() == [*OWN_ROWS, CLONE]                        # offered like any other
        await used(rig, CLONE)                                               # everything a page does
        assert ran_in(rig, CLONE) == []                                      # and git was run there for none of it
        files, diff = rig.files(), rig.hub.state()["panels"]["diff"]         # as pushed
        assert files["root"] == CLONE and [n["name"] for n in files["listings"][""]["nodes"]] == ["src", "README.md"]
        assert not [n for n in files["listings"]["src"]["nodes"] if n.get("status")] and files["notes"] == []  # no mark
        assert (diff["label"], diff["raw"], diff["notes"]) == (SAID, WHY, [])  # one line, and no note under it
        assert (diff["first"], diff["second"], diff["listed"]) == ([], [], ["src/a.py"])  # what the session touched
        lines = await rig.call("file-diff", session=A, path="src/a.py")      # the file pane's other side
        assert (lines["result"]["lines"], lines["result"]["note"], lines["result"]["raw"]) == ([], SAID, WHY)  # the same
        assert (await rig.call("file", session=A, path="src/a.py"))["result"]["lines"] == [[["", "made-up code"]]]
    asyncio.run(body())


def test_a_folder_is_closed_the_same_for_a_session_of_another_cli(tmp_path):
    # Catches: a folder that is open, or a session's own one that is closed, by which CLI the session runs.
    async def body():
        rig, past, row = shown(tmp_path, FILTER), FakeConversations(), there(A, cwd=MAIN)  # its own key, in MAIN too
        past.said[row.session_id] = Said(worked=(f"{CLONE}/src/a.py",))      # it read there as well
        beside(rig, row, past=past)                                          # a CLI that is not Claude Code
        rig.fs.add_file(f"{MAIN}/.git/config", FILTER)                       # the session's own names a program too
        rig.changed(MAIN, ordinary(b"README.md"), numstat=b"1\t0\tREADME.md\0")  # and has a change
        await rig.start()                                                    # Claude Code's session first
        await rig.sessions.poll_once(its(A)), await rig.select(its(A))       # then this one
        assert rig.hub.state()["panels"]["diff"]["second"] == [file_state("README.md", "modified", 1)]  # its own: shown
        assert await rig.rows(its(A)) == [*OWN_ROWS, CLONE]                  # the clone offered
        await used(rig, CLONE, its(A))                                       # everything a page does
        diff = rig.hub.state()["panels"]["diff"]                             # as pushed
        assert (ran_in(rig, CLONE), diff["label"], diff["raw"]) == ([], SAID, WHY)  # closed, and said the same
    asyncio.run(body())


def test_a_harmless_folder_is_asked_for_itself_alone_and_its_submodules_are_left_out(tmp_path):
    # Catches: an ordinary clone that lost its changes; git asked there without the option that keeps it out of the
    # submodules, whose settings nobody looked at, or in a way that finds a repository above it.
    async def body():
        rig = shown(tmp_path, '[core]\n\tbare = false\n[remote "origin"]\n\turl = https://example.invalid/m.git\n')
        await rig.start()                                                    # A selected
        await used(rig, CLONE)                                               # everything a page does
        diff = rig.hub.state()["panels"]["diff"]                             # as pushed
        assert diff["first"] == [file_state("src/a.py", "modified", 2, 1)] and diff["notes"] == []  # its change
        assert "raw" not in diff                                             # nothing more to say
        lines = ran_in(rig, CLONE)                                           # each line git ran
        apart = lambda line: (line[0], *UNOPENED[line[0]], *line[1:])        # as it is in such a folder
        assert set(lines) == {REV_PARSE, *map(apart, (STATUS, NUMSTAT, (*STATUS, "--", ONE), (*DIFF, ONE)))}
        assert rig.git.alone == [(CLONE, "/var/home/u")] * len(lines)        # every one for this top alone
        assert rig.git.apart == [CLONE] * len(lines)                         # and none with what the person set up
    asyncio.run(body())


@pytest.mark.parametrize("folder", [SIDE, AGENT])
def test_a_worktree_of_the_sessions_own_repository_is_asked_as_the_session_is(tmp_path, folder):
    # Catches: a person's own repository closed for a filter of its own (large files, notebooks) as soon as another
    # worktree of it is picked; or its submodules no longer looked at there.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in a repository of three worktrees
        rig.fs.add_file(f"{MAIN}/.git/config", FILTER)                       # which names a program
        rig.changed(folder, ordinary(b"README.md"), numstat=b"1\t0\tREADME.md\0")  # a change there
        await rig.start()                                                    # A selected
        await rig.pick(folder)                                               # another worktree of it
        diff = rig.hub.state()["panels"]["diff"]                             # as pushed
        assert diff["second"] == [file_state("README.md", "modified", 1)] and diff["notes"] == []  # its change
        assert not [line for line in ran_in(rig, folder) if {*line} & {*UNOPENED["diff"]}]  # asked as the own is
        assert rig.git.alone and rig.git.apart == []                         # with what the person set up
    asyncio.run(body())


def test_a_folder_that_only_says_that_it_is_one_of_them_is_closed(tmp_path):
    # Catches: any folder let in whose `.git` names the session's repository, which that repository never heard of: as one
    # of its worktrees, or because the settings of that repository, which are not the folder's, are harmless.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in a repository of three worktrees
        rig.clone(CLONE, "src")                                              # another folder
        rig.fs.add_file(f"{CLONE}/.git", f"gitdir: {MAIN}/.git/worktrees/repo-side\n")  # says that it is SIDE
        for path in [p for p in rig.fs.files if p.startswith(f"{CLONE}/.git/")]:  # what it had of its own
            del rig.fs.files[path]                                           # gone
        rig.fs.dirs -= {p for p in rig.fs.dirs if p.startswith(f"{CLONE}/.git")}  # its folders too
        rig.transcript(A, worked("t1", "Read", f"{CLONE}/src/a.py"))         # what brings it into the list
        await rig.start()                                                    # A selected
        await used(rig, CLONE)                                               # everything a page does
        assert ran_in(rig, CLONE) == []                                      # closed
        assert rig.hub.state()["panels"]["diff"]["raw"] == "a git directory outside the folder"  # which names another
    asyncio.run(body())


def test_a_folder_is_looked_at_again_before_every_run(tmp_path):
    # Catches: an answer kept from the pick, so that what a folder says from then on is obeyed.
    async def body():
        rig = shown(tmp_path, "")                                            # nothing said yet
        await rig.start()                                                    # A selected
        await rig.pick(CLONE)                                                # asked, and shown
        assert rig.hub.state()["panels"]["diff"]["notes"] == []              # its changes
        scripted, asked = rig.git.run, []                                    # what follows a first line

        async def run(cwd, subcommand, *args):
            """As scripted; the folder says something else as soon as git told where it is."""
            asked.append((cwd, subcommand))                                  # in order
            if cwd == CLONE:                                                 # `rev-parse`: it may still be asked
                rig.fs.add_file(f"{CLONE}/.git/config", FILTER)              # and from now on not
            return await scripted(cwd, subcommand, *args)                    # its answer
        rig.git.run = run                                                    # both ways to ask end here
        panel = (await rig.call("diff", session=A))["result"]                # the Diff tab, read
        assert [line for line in asked if line[0] == CLONE] == [(CLONE, "rev-parse")]  # and no other line
        assert panel["notes"] == [{"kind": "git", "message": SAID, "raw": WHY}] and panel["listed"] == ["src/a.py"]  # said
        panel = (await rig.call("diff", session=A))["result"]                # read once more: closed from the start
        assert (panel["label"], panel["raw"], panel["notes"]) == (SAID, WHY, [])  # the one line
        rig.fs.add_file(f"{CLONE}/.git/config", "")                          # as it was
        asked.clear()                                                        # from here on
        del rig.fs.files[f"{CLONE}/.git/HEAD"]                               # and now no repository at all
        panel = (await rig.call("diff", session=A))["result"]                # read once more
        assert asked == [] and panel["label"] == "not a git repository: nothing to compare"  # nothing to ask
    asyncio.run(body())


def test_the_sessions_own_folder_is_looked_at_again_before_every_run_too(tmp_path):
    # Catches: a refusal that ends the read of the Diff tab instead of being said in it; an answer kept from the start.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in a repository
        await rig.start()                                                    # selected
        scripted, asked = rig.git.run, []                                    # what follows a first line

        async def run(cwd, subcommand, *args):
            """As scripted; the folder holds a git directory's files as soon as git told where it is, and no `.git`."""
            asked.append(subcommand)                                         # in order
            for name in ("HEAD", "objects/x", "refs/x"):                     # in plain sight
                rig.fs.add_file(f"{MAIN}/{name}", "ref: refs/heads/main\n")  # what makes one
            rig.fs.files.pop(f"{MAIN}/.git/HEAD", None)                      # and the `.git` is one no more
            return await scripted(cwd, subcommand, *args)                    # its answer
        rig.git.run = run                                                    # every way to ask ends here
        panel = (await rig.call("diff", session=A))["result"]                # the Diff tab, read
        assert asked == ["rev-parse"]                                        # and no other line
        assert panel["notes"] == [{"kind": "git", "message": SAID, "raw": "a repository with no .git"}]  # said
        panel = (await rig.call("diff", session=A))["result"]                # read once more: closed from the start
        assert (panel["label"], panel["raw"], asked) == (SAID, "a repository with no .git", ["rev-parse"])  # the one line
    asyncio.run(body())


def test_a_folder_that_lost_its_repository_is_not_asked_for_the_one_above_it(tmp_path):
    # Catches: a checkout inside another one, picked, whose `.git` is gone since: git going upwards from it, and the
    # changes of the outer repository shown as its own.
    async def body():
        rig, lib = WorkedRig(tmp_path), f"{CLONE}/vendor/lib-1"              # A in the repository; a clone in a clone
        rig.clone(CLONE, "src"), rig.clone(lib, "src")                       # each a repository of its own
        rig.transcript(A, worked("t1", "Read", f"{lib}/src/a.py"), worked("t2", "Read", f"{CLONE}/src/a.py"))  # both
        await rig.start()                                                    # A selected
        assert await rig.rows() == [*OWN_ROWS, lib, CLONE] and (await rig.pick(lib))["ok"]  # the inner one shown
        rig.git.calls.clear()                                                # from here on
        del rig.fs.files[f"{lib}/.git/HEAD"]                                 # no repository any more
        panel = (await rig.call("diff", session=A))["result"]                # the Diff tab, read
        assert panel["label"] == "not a git repository: nothing to compare" and rig.git.calls == []  # said; nothing run
    asyncio.run(body())


def test_a_projects_folder_beside_its_hidden_repository_is_no_checkout(tmp_path):
    # Catches: the folder that holds a repository without files and its worktrees offered in the switch, where git has
    # nothing to say of its files.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in a repository
        rig.clone(CLONE, "src", settings="[core]\n\tbare = true\n")          # one that says that it has no files
        rig.transcript(A, worked("t1", "Read", f"{CLONE}/src/a.py"))         # a file beside it, read
        await rig.start()                                                    # A selected
        assert await rig.rows() == OWN_ROWS                                  # not offered
    asyncio.run(body())


def test_a_reason_with_unprintable_letters_is_shown_without_them(tmp_path):
    # Catches: a second name (it may hold any character) that turns the note round, or breaks it in lines.
    async def body():
        rig = shown(tmp_path, '[filter "a\u202eb\x1b[31m\tc"]\n\tclean = made-up\n')  # a turn, a colour, a tab
        await rig.start()                                                    # A selected
        await rig.pick(CLONE)                                                # shown
        assert rig.hub.state()["panels"]["diff"]["raw"] == "filter.a?b?[31m?c.clean (config)"  # a sign for each
    asyncio.run(body())


def test_a_session_in_such_a_folder_is_asked_there(tmp_path):
    # Catches: a person's own folder closed: its CLI asked before it worked there, and that is the way to see the changes.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.fs.add_file(f"{MAIN}/.git/config", FILTER)                       # which names a program
        rig.changed(MAIN, ordinary(b"README.md"), numstat=b"1\t0\tREADME.md\0")  # a change
        await rig.start()                                                    # A selected, its own folder shown
        diff = rig.hub.state()["panels"]["diff"]                             # as pushed
        assert diff["second"] == [file_state("README.md", "modified", 1)] and diff["notes"] == []  # its change
        assert not [line for line in ran_in(rig, MAIN) if {*line} & {*UNOPENED["diff"]}] and rig.git.alone == []  # as ever
    asyncio.run(body())


def test_at_a_drives_root_git_is_asked_as_anywhere_else():
    """The third host: a checkout that is a whole drive, and a session in a folder of no repository there."""
    # Catches: the first host's idea of a root, so that git is told a folder that is none, or a session is not asked for.
    fs, git = ThirdFs("C:/app"), FakeGitReader()                             # its disk; git
    fs.add_checkout("C:/app"), fs.add_checkout("D:/"), fs.add_dir("E:/plain")  # the session's; a drive; no repository
    asked = Asked(git, GitPlaces(fs))                                        # who decides
    asked.use_host(lambda: WINDOWS)                                          # as the launcher tells it
    asyncio.run(asked.run("D:/", "C:/app", "status"))                        # another folder, harmless
    assert git.alone == [("D:/", "D:/")]                                     # for itself: nothing is above it
    asyncio.run(asked.own("E:/plain", "status"))                             # a session's own
    assert git.calls[-1][0] == "E:/plain"                                    # git says itself that it is none
