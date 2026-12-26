"""A session in a Git worktree of its own (`usecases/own_tree`, the command `start … worktree`): refused where there can
be none, asked for in the CLI's own way, remembered until it is taken up again, and found where the CLI makes the
worktree before it says a word. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a refusal

from ade.adapters.git_place import GitPlaces                                 # which repository a folder is in
from ade.model.command_line import CliResult, CommandLine                    # a start, and how it ended
from ade.model.source import DEFAULT, HELD, REPORTED, Capabilities, Source   # what a CLI can do
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a page; a script
from ade.usecases.own_tree import OwnTrees                                   # under test
from tests.fakes.fs_reader import FakeFsReader                               # a disk without files
from tests.fakes.log import FakeLog                                          # what is said of it
from tests.usecases.rig import FOLDERS, Rig, entry                           # the real wiring over the fakes

OWN = '{"worktree":{"bgIsolation":"worktree"},"theme":"dark-ansi"}'          # what a start is given for one
HERE, PLACE = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}', FOLDERS[0]  # else; where the sessions run
SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # another session
TREES = ("/work", "/trees/1a2b/work", "/trees/3c4d/work")                    # a repository, and two worktrees of it


def started(rig, args: dict, listed: "dict | None", caller=PAGE_CALLER):
    """`start` in `PLACE` through the table; the launch lists `listed` (None: nothing) and ends well."""
    async def body():
        asks = asyncio.ensure_future(rig.table.call("start", {"folder": PLACE, **args}, caller))
        await rig.settle()
        if listed is not None:
            rig.cli.entries = [*rig.cli.entries, listed]
        if caller is PAGE_CALLER and rig.pty is not None:
            rig.pty.end(0)
        for _ in range(6):                                                   # the reads, one second apart
            await rig.settle()
            await rig.clock.advance(1.0)
        return await asks
    return body()


def settings_of(line) -> str:
    """What a line gives Claude Code as its settings."""
    return line[line.index("--settings") + 1]


@pytest.mark.parametrize("caller", [PAGE_CALLER, SCRIPT], ids=["a person", "a script"])
@pytest.mark.parametrize("args, given", [({}, HERE), ({"worktree": False}, HERE), ({"worktree": True}, OWN)])
def test_only_a_start_that_asks_for_one_is_told_to_make_one(tmp_path, caller, args, given):
    # Catches: a worktree nobody asked for (what people complain of most), or edits in the folder all the same.
    async def body():
        rig = Rig(tmp_path)
        rig.fs.add_checkout(PLACE)
        rig.join()
        await started(rig, args, entry("000000b1"), caller)
        return [p.opened.argv for p in rig.ptys if p.opened and "--bg" in p.opened.argv] + \
            [line.argv for line in rig.cli.lines if "--bg" in line.argv]
    lines = asyncio.run(body())
    assert [settings_of(line) for line in lines] == [given]


def test_it_is_refused_where_there_can_be_none_and_nothing_runs(tmp_path):
    # Catches: a session that was asked to keep out of a folder and edits in it.
    async def body():
        rig = Rig(tmp_path)                                                  # `PLACE` is a plain folder
        rig.join()
        for caller in (PAGE_CALLER, SCRIPT):
            said = await rig.table.call("start", {"folder": PLACE, "worktree": True}, caller)
            assert not said["ok"] and f"{PLACE} is in no Git repository" in said["error"]
        assert not [p for p in rig.ptys if p.opened] and not [n for n in rig.cli.lines if "--bg" in n.argv]
    asyncio.run(body())


def test_the_wish_is_given_again_when_the_session_is_taken_up_again(tmp_path):
    """It may not have edited yet. Another session of the folder is told what it always was."""
    # Catches: a plan made today in a worktree's session and built tomorrow in the person's own folder.
    async def body():
        rig = Rig(tmp_path)
        rig.fs.add_checkout(PLACE)
        rig.join()
        for id, wish in (("000000b1", True), ("000000b2", False)):
            await started(rig, {"worktree": wish}, entry(id))
        for one in rig.cli.entries:                                          # both rest: one that runs is not resumed
            one.pop("pid"), one.pop("status", None), one.update(state="done")
        await rig.sessions.poll_once()
        for id in ("000000b1", "000000b2"):
            conversation = next(one["sessionId"] for one in rig.cli.entries if one["id"] == id)
            await rig.lifecycle.resume(conversation, PLACE)
        return [settings_of(line.argv) for line in rig.cli.lines if "--resume" in line.argv]
    assert asyncio.run(body()) == [OWN, HERE]


def test_a_launch_that_listed_nothing_yet_keeps_the_wish_for_its_session(tmp_path):
    # Catches: a slow list, after which the session is the app's own and its worktree is forgotten.
    async def body():
        rig = Rig(tmp_path)
        rig.fs.add_checkout(PLACE)
        rig.join()
        assert not (await started(rig, {"worktree": True}, None))["ok"]      # none is listed in the reads there are
        rig.cli.entries = [entry("000000b1")]                                # a moment later
        await rig.sessions.poll_once()
        return rig.sessions.record_of(DEFAULT).wants_tree(rig.cli.entries[0]["sessionId"])
    assert asyncio.run(body())


class Maker:
    """A CLI that makes the worktree before its first word: `new` are those there are after a start."""

    def __init__(self, new: tuple[str, ...], code: int = 0, worktree: bool = True):
        can = Capabilities(open=HELD, live=REPORTED, worktree=worktree)
        self.source, self.new, self.code = Source("made-up", "made-up", "Made up", None, can), new, code
        self.trees, self.stands = {"/work"}, []

    async def run(self, line) -> CliResult:
        self.trees |= set(self.new)
        return CliResult(line, self.code, "k1", "")

    def stands_in(self, key, folder) -> None:
        self.stands.append((key, folder))


@pytest.mark.parametrize("folder, maker, stands", [
    ("/work", Maker(TREES[1:2]), [("k1", TREES[1])]),
    ("/work/api", Maker(TREES[1:2]), [("k1", f"{TREES[1]}/api")]),           # as deep as it was started
    ("/work", Maker(()), []), ("/work", Maker(TREES[1:]), []),               # none; which of two?
    ("/work", Maker(TREES[1:2], code=1), []),                                # it did not start
], ids=["its top", "a folder below", "none", "two at once", "a failed start"])
def test_the_worktree_that_is_new_after_a_start_is_the_session_s(folder, maker, stands):
    # Catches: a session shown, and taken up again, in a folder where it does not work; one that is given another's.
    async def body():
        fs, log = FakeFsReader("/home"), FakeLog()
        fs.add_checkout("/work"), fs.add_dir("/work/api")

        async def listed(where):
            assert where == folder
            return frozenset(maker.trees)
        trees = OwnTrees(GitPlaces(fs), listed, lambda: "linux", log)
        assert (await trees.run(maker, CommandLine(("made-up",), folder))).code == maker.code
        return [name for name, _ in log.events]
    said = asyncio.run(body())
    assert maker.stands == stands
    assert ("worktree.unknown" in said) == (not stands and maker.code == 0)


def test_a_cli_that_cannot_is_refused_by_its_name():
    # Catches: a session of a CLI without worktrees started in the folder though it was asked to keep out of it.
    trees = OwnTrees(GitPlaces(FakeFsReader("/home")), None, lambda: "linux", FakeLog())
    with pytest.raises(ValueError, match="^Made up starts no session in a worktree of its own$"):
        asyncio.run(trees.checked(Maker((), worktree=False).source, "/work"))
