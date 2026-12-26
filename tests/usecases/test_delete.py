"""A refused delete leaves the session in place and the app runs nothing further."""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a failing list, as the adapter raises it
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

REFUSAL = ("made-up refusal: the session has uncommitted changes in /home/user/project-1\n"
           "To delete it anyway, run: claude rm --force 0000000a")           # the shape of a refusal with its override


def test_refused_delete_runs_nothing_further(tmp_path):
    # Catches: a delete that, refused, retries with the printed override, stops the session, runs any second
    # command, or reports «deleted» while Claude Code still lists the session.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b")])          # two sessions
        await rig.sessions.poll_once()                                       # listed
        rig.cli.outcomes["remove"] = (1, "", REFUSAL)                        # `claude rm` refuses
        before = len(rig.cli.calls)                                          # what ran so far
        done = await rig.lifecycle.delete(rig.row("0000000a"))               # the delete
        assert (done.deleted, done.message) == (False, REFUSAL)              # refused, its message as written
        assert rig.cli.calls[before:] == [("remove", "/home/user/project-1"),  # the one command, in its folder
                                          ("list_raw", str(tmp_path / "home"))]  # then one read of the list
        assert [line.argv for line in rig.cli.lines[-2:]] == [("claude", "rm", "0000000a"),
                                                              ("claude", "agents", "--json", "--all")]
        assert not any("--force" in line.argv for line in rig.cli.lines)     # the override is never run
        assert [r.key for r in rig.sessions.rows()] == ["0000000b", "0000000a"]  # still listed, in place
        assert rig.ptys == []                                                # no pty: nothing was attached or typed
    asyncio.run(body())


def test_accepted_delete_and_a_list_that_cannot_be_read_afterwards(tmp_path):
    """Gone from the list: deleted, and its entry of the app's record hidden (it never comes back asleep).
    A list that fails afterwards proves nothing: «not known to be deleted», and nothing is hidden."""
    async def body():
        a, b = entry("0000000a"), entry("0000000b")                          # two sessions
        rig = Rig(tmp_path, [a, b])                                          # listed
        await rig.sessions.load_record()                                     # the start's record
        await rig.sessions.poll_once()                                       # read
        row_a, row_b = rig.row("0000000a"), rig.row("0000000b")              # as the page names them
        rig.cli.outcomes["remove"] = (0, "made-up: removed\n", "")           # accepted
        rig.cli.entries = [b]                                                # and gone from the list
        done = await rig.lifecycle.delete(row_a)                             # the delete
        assert (done.deleted, done.message) == (True, "made-up: removed")    # its words, as written
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the next read fails
        done = await rig.lifecycle.delete(row_b)                             # its absence would prove nothing
        assert done.deleted is False                                         # not reported as deleted
        assert done.message == "made-up: removed\n(the list could not be read afterwards: made-up list failure)"
        return {e.id: e.state for e in rig.adapters.record.record.entries.values()}  # the record as written
    assert asyncio.run(body()) == {"0000000a": "hidden", "0000000b": "open"}  # A hidden; B not known deleted
