"""The checkouts a session worked in, in the Files switch, through the backend (`usecases.worktree`,
`usecases.worked_folders`, `Transcripts.worked`, wired by `launcher.build`): which are listed, what a pick of one
shows, what the disk is asked and when, and that a failing read never ends a poll. Every value is made up.
"""
import asyncio                                                               # the tests' one event loop

import pytest                                                                # one case a system

from ade.model.path_form import LINUX, MACOS                                 # the systems' names
from tests.fakes.source import FakeConversations, FakeSource                 # an account that joins later
from tests.usecases.worked_rig import (C, CLONE, CONFIG, OWN_ROWS, PLAIN, WRITTEN, WorkedRig, call, lines,  # the rig
                                       result, worked)                       # and the lines
from tests.usecases.worktree_rig import A, B, MAIN                           # the switch's rows

REFUSED = "worktree: {} is not a worktree of this session's repository: nothing changed"  # the pinned words


def test_a_clone_beside_the_repository_is_listed_after_the_worktrees(tmp_path):
    # Catches: the observed case — a clone the session read in, beside the folder it started in, never offered in
    # the switch; or a folder looked up again that already had its answer; or git run in one to find its top.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in a repository of three worktrees
        rig.clone(CLONE, "src")                                              # a checkout beside it
        rig.transcript(A, worked("t1", "Read", f"{WRITTEN}/src/a.py"))      # read through the `/home` link
        await rig.start()                                                    # A selected
        assert await rig.rows() == [*OWN_ROWS, CLONE]                        # the own, SIDE, AGENT, the clone
        assert rig.pushed() == [*OWN_ROWS, CLONE]                            # and pushed
        assert rig.files()["worktrees"]["rows"][3] == {"folder": CLONE, "shown": "~/clone", "branch": "", "own": False,
                                                       "picked": False, "worked": True}
        await rig.sessions.poll_once()                                       # another poll, nothing new
        await rig.rows()                                                     # another opening
        assert rig.probes(f"{CLONE}/src") == 1                               # looked up once, kept
        assert {cwd for cwd, _sub, _args in rig.git.calls} == {MAIN}         # and git run in the session's own alone
    asyncio.run(body())


def test_its_pick_shows_the_clone_and_the_own_comes_back(tmp_path):
    # Catches: a pick of a folder worked in refused, Files left on the session's folder, the head not saying
    # «other folder», or no way back to the session's own.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.clone(CLONE, "src")                                              # a checkout beside it
        rig.transcript(A, worked("t1", "Write", f"{WRITTEN}/src/a.py"))     # written there
        await rig.start()                                                    # A selected
        assert await rig.pick(CLONE) == {"ok": True, "result": {"shown": CLONE}}  # accepted
        files = rig.files()                                                  # as pushed now
        assert files["root"] == CLONE                                        # the clone's tree
        assert sorted(n["name"] for n in files["listings"][""]["nodes"]) == ["README.md", "src"]  # its top
        assert (files["worktrees"]["head"], files["worktrees"]["other_word"]) == ("~/clone", "other folder")
        assert await rig.pick(None) == {"ok": True, "result": {"shown": MAIN}}  # back
        assert rig.files()["root"] == MAIN and rig.files()["worktrees"]["other_word"] is None  # the own again
    asyncio.run(body())


def test_outside_a_repository_the_own_and_the_clone(tmp_path):
    # Catches: no switch for a session started in a plain folder (the person's case: the clone made from there never
    # offered); BASE pushed None here.
    async def body():
        rig = WorkedRig(tmp_path)                                            # C in a plain folder
        rig.clone(CLONE, "src")                                              # a checkout elsewhere
        rig.transcript(C, worked("t1", "Edit", f"{CLONE}/src/a.py"))        # edited there
        await rig.sessions.poll_once()                                       # the rows
        await rig.select(C)                                                  # C selected
        assert await rig.rows(C) == [PLAIN, CLONE]                           # the own, made; the clone
        assert rig.files()["worktrees"]["rows"][0] == {"folder": PLAIN, "shown": "~/plain", "branch": "", "own": True,
                                                       "picked": True}
    asyncio.run(body())


def test_a_removed_clone_leaves_and_its_pick_is_dropped(tmp_path):
    # Catches: a folder deleted from the disk still offered at the next opening, picked, or kept as the shown folder
    # after its next selection (a tree of nothing), or dropped without a word.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.clone(CLONE, "src")                                              # a checkout beside it
        rig.transcript(A, worked("t1", "Read", f"{CLONE}/src/a.py"))        # read there, as git spells it: its
        await rig.start()                                                    # top is kept, only the disk says gone
        assert await rig.rows() == [*OWN_ROWS, CLONE]                        # listed
        rig.remove(CLONE)                                                    # deleted
        assert await rig.rows() == OWN_ROWS                                  # gone at the next opening
        assert await rig.call("worktree", path=CLONE) == {"ok": False, "error": REFUSED.format(CLONE)}  # refused
        rig.clone(CLONE, "src")                                              # made again
        assert await rig.pick(CLONE) == {"ok": True, "result": {"shown": CLONE}}  # picked
        rig.remove(CLONE)                                                    # deleted while shown
        await rig.select(B)                                                  # another row …
        await rig.select(A)                                                  # … and back: the next selection
        await rig.until(lambda: rig.pushed() == OWN_ROWS)                    # gone from the list too
        assert rig.hub.view.picks == () and rig.files()["root"] == MAIN      # dropped: the own shown
        assert [n["message"] for n in rig.files()["notes"]] == ["~/clone is gone: the session's own worktree is shown"]
    asyncio.run(body())


def test_five_checkouts_at_most_and_forty_folders_asked_in_one_read(tmp_path):
    # Catches: a list longer than the page shows, or a read that looks up every new folder at once (a session that
    # touched hundreds of folders holding up the list).
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        clones = [f"/var/home/u/clone-{n}" for n in range(1, 7)]             # six checkouts
        for top in clones:                                                   # each on disk, with git
            rig.clone(top, "src")
        rig.transcript(A, *(worked(f"t{n}", "Read", f"{top}/src/a.py") for n, top in enumerate(clones)))
        await rig.start()                                                    # A selected
        assert await rig.rows() == [*OWN_ROWS, *clones[:5]]                  # the first five
        rig = WorkedRig(tmp_path / "fifty")                                  # a session with no checkout yet
        path = rig.transcript(A, worked("t0", "Read", f"{MAIN}/README.md"))  # its own file only
        await rig.start()                                                    # A selected
        await rig.rows()                                                     # read: nothing else
        plain = [f"/var/home/u/plain-{n}" for n in range(50)]                # fifty folders, no repository
        for folder in plain:                                                 # each with a file
            rig.fs.add_file(f"{folder}/a.py", "made-up\n")
        rig.reader.append(path, lines(*(worked(f"p{n}", "Read", f"{folder}/a.py") for n, folder in enumerate(plain))))
        await rig.rows()                                                     # one read
        assert sum(rig.probes(f) for f in plain) == 40                       # forty asked
        await rig.rows()                                                     # the next read
        assert sum(rig.probes(f) for f in plain) == 50                       # the rest
    asyncio.run(body())


def test_a_clone_worked_in_while_selected_is_listed_after_a_poll(tmp_path):
    # Catches: the switch read only at the selection, so a clone the session works in while it is watched never
    # appears until it is selected again.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.clone(CLONE, "src")                                              # a checkout beside it
        path = rig.transcript(A, worked("t1", "Read", f"{MAIN}/README.md"))  # its own file only
        await rig.start()                                                    # A selected
        assert await rig.rows() == OWN_ROWS                                  # nothing else
        rig.reader.append(path, lines(worked("t2", "Read", f"{CLONE}/src/a.py")))  # read there now
        await rig.sessions.poll_once()                                       # the next poll schedules the read
        await rig.until(lambda: rig.pushed() == [*OWN_ROWS, CLONE])          # pushed by the task
    asyncio.run(body())


def test_the_config_folder_holds_repositories_but_transcripts_and_temp_are_never_asked(tmp_path):
    # Catches: a repository kept in Claude Code's config folder hidden with its transcripts, or a checkout looked for in
    # the transcripts' folder or in `/tmp` (a scratch file making its folder a row).
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        repo = "/var/home/u/.claude-config/repo-1"                           # a repository under the config folder
        rig.clone(repo, "src")                                               # on disk, with git
        rig.fs.add_file("/var/home/u/.claude-config/projects/-home-u-repo/memory/m.md", "made-up\n")
        rig.fs.add_file("/tmp/claude-1000/made-up/plan.md", "made-up\n")    # the scratch folder
        rig.transcript(A, worked("t1", "Write", f"{CONFIG}/projects/-home-u-repo/memory/m.md"),
                       worked("t2", "Write", "/var/home/u/.claude-config/projects/-home-u-repo/memory/m.md"),
                       worked("t3", "Write", "/tmp/claude-1000/made-up/plan.md"),
                       worked("t4", "Edit", f"{CONFIG}/repo-1/src/a.py"))   # through the link
        await rig.start()                                                    # A selected
        assert await rig.rows() == [*OWN_ROWS, repo]                         # the repository listed
        asked = rig.looked()                                                 # every folder looked up
        assert asked and not [c for c in asked if "/projects" in c or c.startswith("/tmp")]  # never there
    asyncio.run(body())


def test_an_account_that_joins_later_keeps_its_own_transcripts_out_as_well(tmp_path):
    # Catches: the transcripts of an account added while the app runs looked into, because the folders never offered were
    # asked for once, before it was there; or the folder of an account that left kept out for ever.
    async def body():
        rig, theirs = WorkedRig(tmp_path), "/var/home/u/.claude-second/history"  # where the second one keeps them
        rig.clone(theirs, "notes")                                           # on disk, with git
        rig.transcript(A, worked("t1", "Edit", "/home/u/.claude-second/history/notes/a.py"))  # through the link
        await rig.start()                                                    # A selected
        await rig.rows()                                                     # read with one account
        rig.backend.sources.add(FakeSource("made-up", conversations=FakeConversations("/home/u/.claude-second")))
        assert await rig.rows() == OWN_ROWS                                  # kept out from now on
        asked = rig.probes(f"{theirs}/notes")                                # looked up, in its transcripts
        assert asked == 1                                                    # before it was known whose they are
        await rig.rows()
        assert rig.probes(f"{theirs}/notes") == asked                        # never again
        rig.backend.sources.remove("made-up")                                # its account forgotten
        assert await rig.rows() == [*OWN_ROWS, theirs]                       # a folder as any other
    asyncio.run(body())


@pytest.mark.parametrize("host", [LINUX, MACOS])
def test_a_scratch_folder_behind_a_link_is_never_asked_where_the_system_has_it_so(tmp_path, host):
    # Catches: on a system that reaches its scratch folders through links (`/tmp` is `/private/tmp`), a checkout in one
    # offered because the disk's spelling is not the list's, or looked for there; and on the first system a question to
    # the disk about its scratch folders, which are compared there as written.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.hub.use_host(host)                                               # named before anything is read
        for link in ("/tmp", "/var/tmp", "/var/folders"):                    # as the second system's disk has them
            rig.fs.add_link(link, f"/private{link}")                         # each a link
        scratch = [f"/private{link}/made-up/clone" for link in ("/tmp", "/var/folders")]  # as the disk gives them
        for top in (*scratch, CLONE):                                        # two scratch checkouts, a real one
            rig.clone(top, "src")                                            # on disk, with git
        rig.transcript(A, worked("t1", "Edit", f"{scratch[0]}/src/a.py"),    # the disk's spelling
                       worked("t2", "Edit", "/var/folders/made-up/clone/src/a.py"),  # through the link
                       worked("t3", "Edit", f"{CLONE}/src/a.py"))            # a checkout to offer
        await rig.start()                                                    # A selected
        there = [folder for folder in rig.looked() if folder.startswith("/private")]  # looked up in a scratch folder
        if host == MACOS:                                                    # they are its scratch folders
            assert await rig.rows() == [*OWN_ROWS, CLONE] and not there      # neither offered, neither looked up
        else:                                                                # they are folders like any other
            assert await rig.rows() == [*OWN_ROWS, *scratch, CLONE] and there  # as it always was
            assert not {"/tmp", "/var/tmp", "/dev/shm"} & set(rig.fs.asked)  # not one more question to the disk
    asyncio.run(body())


def test_a_folder_that_leads_into_a_scratch_folder_is_never_asked(tmp_path):
    # Catches: a folder compared as written only: a link of the person's own into `/tmp` offering the scratch checkout
    # behind it.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.clone("/tmp/made-up/clone", "src")                               # a scratch checkout
        rig.fs.add_link("/var/home/u/scratch", "/tmp/made-up/clone")         # reached from the home
        rig.transcript(A, worked("t1", "Edit", "/var/home/u/scratch/src/a.py"))  # as the session spells it
        await rig.start()                                                    # A selected
        assert await rig.rows() == OWN_ROWS                                  # not offered
        assert not [folder for folder in rig.looked() if folder.startswith("/tmp")]  # nor looked up
    asyncio.run(body())


def test_a_checkout_never_worked_in_or_only_refused_is_neither_listed_nor_picked(tmp_path):
    # Catches: a pick of any folder accepted (a path typed by another session shows any folder), or a refused write
    # offering its folder.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        other, secret = "/var/home/u/other-1", "/var/home/u/secret-1"        # two checkouts
        rig.clone(other, "src")
        rig.clone(secret, "src")
        rig.transcript(A, worked("t1", "Write", f"{secret}/src/k.txt", error=True))  # refused only
        await rig.start()                                                    # A selected
        assert await rig.rows() == OWN_ROWS                                  # neither listed
        for folder in (other, secret):                                       # neither picked
            assert await rig.call("worktree", path=folder) == {"ok": False, "error": REFUSED.format(folder)}
    asyncio.run(body())


def test_a_subagents_write_in_a_clone_is_listed(tmp_path):
    # Catches: «clone it and implement» done by a subagent, whose writes are in its own transcript, never offered.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.clone(CLONE, "src")                                              # a checkout beside it
        path = rig.transcript(A, worked("t1", "Read", f"{MAIN}/README.md"))  # the conversation's own
        rig.reader.add_subagent(path, "a1b2c3", lines(worked("s1", "Write", f"{CLONE}/src/a.py")),
                                {"agentType": "general-purpose"})            # the subagent's write there
        await rig.start()                                                    # A selected
        assert await rig.rows() == [*OWN_ROWS, CLONE]                        # listed
    asyncio.run(body())


def test_a_clone_nested_in_the_start_folder_is_listed_a_plain_subfolder_not(tmp_path):
    # Catches: a clone made inside the plain folder the session started in dropped as «the session's own folder», or
    # a plain subfolder of it offered as if it were a checkout.
    async def body():
        rig = WorkedRig(tmp_path)                                            # C in a plain folder
        lib = f"{PLAIN}/vendor/lib-1"                                        # a clone inside it
        rig.clone(lib, "src")
        rig.fs.add_file(f"{PLAIN}/docs/a.md", "made-up\n")                   # a plain subfolder
        rig.transcript(C, worked("t1", "Read", f"{PLAIN}/docs/a.md"), worked("t2", "Read", f"{lib}/src/a.py"))
        await rig.sessions.poll_once()                                       # the rows
        await rig.select(C)                                                  # C selected
        assert await rig.rows(C) == [PLAIN, lib]                             # the own, the nested clone
    asyncio.run(body())


def test_a_clone_only_cloned_and_built_by_commands_is_not_listed(tmp_path):
    # Catches: a broken promise in the documents — they say a checkout only run in by commands is not listed.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        built = "/var/home/u/built-1"                                        # cloned and built by Bash
        rig.clone(built, "src")
        rig.transcript(A, [call("b1", "Bash", command=f"git clone https://example.invalid/m.git {built} && cd {built} "
                                                      "&& make"), result("b1")])
        await rig.start()                                                    # A selected
        assert await rig.rows() == OWN_ROWS                                  # not listed
    asyncio.run(body())


def test_a_failing_worked_read_at_a_poll_is_logged_and_the_poll_goes_on(tmp_path):
    # Catches: a transcript that cannot be found (a wrong config folder) ending the poll from the switch's listener,
    # so the listeners after it (the first-run check's among them) never run.
    async def body():
        rig = WorkedRig(tmp_path)                                            # A in the repository
        rig.transcript(A, worked("t1", "Read", f"{MAIN}/README.md"))        # a conversation
        await rig.start()                                                    # A selected
        await rig.rows()                                                     # read once
        heard = []                                                           # the listeners after it
        rig.sessions.on_selected(lambda row: asyncio.sleep(0, heard.append(row.key)))  # one more, last
        async def missing(session_id):                                       # a wrong config folder
            raise FileNotFoundError(2, "No such file or directory", "/made-up-config/projects")
        rig.reader.find_transcript = missing                                 # every transcript lookup fails
        await rig.sessions.poll_once()                                       # ends
        assert heard == [A]                                                  # the next listeners ran
        assert any(kind == "worktree.worked.failed" for kind, _fields in rig.log.events)  # said in the log
    asyncio.run(body())
