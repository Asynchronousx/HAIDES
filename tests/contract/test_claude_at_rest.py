"""Contract of `adapters.claude.at_rest`, over real folders: a background session with no process stands in the worktree
its job file names, where Claude Code's list gives the folder it was started in; every other row is as listed. And the
line that removes such a session stands above its worktree."""
import asyncio                                                               # the source's own calls
from pathlib import Path                                                     # made-up folders on the disk

from ade.adapters.claude.at_rest import AtRest                               # under test
from ade.model.claude.entry import row_from_entry                            # a row as the list gives it
from ade.model.path_form import LINUX                                        # whose paths these are
from ade.model.row import Row                                                # what is placed
from ade.model.source import DELETE, STOP                                    # two acts
from tests.fakes.fork_source import FakeForkSource                           # the job files
from tests.usecases.history_rig import claude                                # Claude Code as a source

SHORT = "0000a0f1"                                                           # a made-up short id


def listed(cwd: "str | Path", short: str = SHORT, pid: "int | None" = None, kind: str = "background") -> Row:
    """One entry of the list, parsed: at rest unless it has a process."""
    entry = {"kind": kind, "cwd": str(cwd), "startedAt": 1, "sessionId": f"{short}-0000-4000-8000-0000000000aa"}
    return row_from_entry(entry | {"id": short, "state": "done"} | ({} if pid is None else {"pid": pid}))  # as written


def moved(tmp_path: Path) -> "tuple[Path, Path, FakeForkSource]":
    """A repository's folder, the worktree a session made in it, and the job files, one of which names it."""
    tree = tmp_path / "books" / ".claude" / "worktrees" / "note"             # where Claude Code makes one
    tree.mkdir(parents=True)                                                 # it is there
    jobs = FakeForkSource()                                                  # none names a parent
    jobs.trees[SHORT] = str(tree)                                            # the session's own file
    return tmp_path / "books", tree, jobs


def test_one_at_rest_stands_in_the_worktree_it_moved_into(tmp_path):
    # Catches: a session's work gone from its row, its Files and its Diff once its process has ended; a running one
    # moved from where the list says it is; another kind of row, or one that names none, touched.
    books, tree, jobs = moved(tmp_path)                                      # on the disk
    rest = AtRest(jobs)                                                      # nothing is read yet
    rows = [listed(books), listed(books, "0000a0f2"), listed(books, "0000a0f4", pid=7),  # moved; never moved; it runs
            listed(books, "0000a0f5", kind="interactive")]                   # and one of another terminal
    placed = rest.placed(rows, LINUX)                                        # one read of the list
    assert [row.cwd for row in placed] == [str(tree)] + [str(books)] * 3     # the first one alone
    assert placed[1:] == rows[1:] and placed[0].session_id == rows[0].session_id  # nothing else of any row changed
    assert jobs.looked == [SHORT, "0000a0f2"]                                # and only those at rest were asked


def test_a_job_file_is_read_once_while_its_session_rests(tmp_path):
    # Catches: every job file read again at each poll, or the disk asked where no session ever moved; a session that
    # moved on after a restart shown where it was.
    books, tree, jobs = moved(tmp_path)                                      # on the disk
    rest, still, never = AtRest(jobs), listed(books), listed(books, "0000a0f2")  # two at rest; one has a worktree
    assert rest.wanted([still, never]) and rest.placed([still, never], LINUX)[0].cwd == str(tree)  # read
    assert rest.wanted([still, never]) and rest.placed([still, never], LINUX)[0].cwd == str(tree)  # is it still there?
    assert jobs.looked == [SHORT, "0000a0f2"]                                # each file read once
    assert not rest.wanted([never]) and not rest.wanted([])                  # nothing to look at
    assert not rest.wanted([listed(tree, pid=7)])                            # it runs again, and goes on elsewhere
    jobs.trees[SHORT] = str(books)                                           # as its file says then
    assert rest.wanted([still]) and rest.placed([still], LINUX)[0].cwd == str(books)  # at rest again: read again


def test_a_worktree_that_is_gone_leaves_the_listed_folder(tmp_path):
    # Catches: a row that stands in a folder somebody removed; a path of another kind taken for one here.
    books, tree, jobs = moved(tmp_path)                                      # on the disk
    rest, still = AtRest(jobs), listed(books)                                # one at rest
    assert rest.placed([still], LINUX)[0].cwd == str(tree)                   # there
    tree.rmdir()                                                             # removed by hand
    assert rest.placed([still], LINUX) == [still]                            # as listed
    tree.write_text("a file")                                                # no folder either
    assert rest.placed([still], LINUX) == [still]                            # as listed
    jobs.trees["0000a0f7"] = "."                                             # not a whole path
    assert rest.placed([listed(books, "0000a0f7")], LINUX)[0].cwd == str(books)  # never the app's own folder


def test_the_source_s_list_and_its_acts_know_the_worktree(tmp_path):
    # Catches: the rule not asked by the list the app reads, or the line that removes a session's worktree standing in
    # the very folder it removes (Windows lets no such folder go).
    books, tree, jobs = moved(tmp_path)                                      # on the disk
    source = claude(None, jobs)                                              # Claude Code, with those job files
    source._cli.entries = [listed(books).raw]                                # one session at rest

    async def go() -> Row:
        """The list, then two acts on its one row."""
        (row,) = (await source.read_rows()).rows                             # as the app reads it
        await source.act(STOP, row)                                          # in the session's own folder
        await source.act(DELETE, row)                                        # above its worktree
        return row

    row = asyncio.run(go())                                                  # one loop
    assert row.cwd == str(tree)                                              # where its work is
    where = dict(source._cli.calls)                                          # what was run, and where
    assert (where["stop"], where["remove"]) == (str(tree), str(books))       # each in its place


def test_one_at_rest_is_of_the_conversation_it_goes_on_in(tmp_path):
    # Catches: after a `/clear` and a stop, the row given back to the conversation that its person left.
    jobs, later = FakeForkSource(), "0000000b-0000-4000-8000-000000000002"   # it never moved; `/clear` was typed in it
    jobs.later[SHORT] = later
    rest, still = AtRest(jobs), listed(tmp_path)
    assert rest.wanted([still]) and rest.placed([still], LINUX)[0].session_id == later
    assert rest.wanted([still])                                              # at each read, from what is known
    assert rest.placed([listed(tmp_path, pid=7)], LINUX)[0].session_id == still.session_id  # one that runs: as listed
