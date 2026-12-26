"""What a person or a script does to a session, with two lists: the list read before and after is the session's own.
Would catch: a session said to be deleted, or not to be, on another CLI's word; a start that takes another CLI's new
session for its own; a session of another terminal ended because a copy of its conversation is listed elsewhere.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # one ability more

import pytest                                                                # one case an act

from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.usecases.resume_rig import line, listing, sid                     # a past conversation, and the panel's list
from tests.usecases.two_rig import (A, ALL, APPROVAL, B, HERE, OTHER, THERE, Listed, both, drawn, elsewhere, entry,
                                    interactive, its, read, there)           # the two lists
from tests.usecases.wake_rig import bring, card, until_done                  # a bring, as the card's press sends it

FAILED = CliError("made-up failure", CliResult(CommandLine(("made-up",), "/"), 1, "", ""))
S = "00000000-0000-4000-8000-0000000000b1"                                   # the conversation of `elsewhere`
ANY = {"model": "auto", "effort": "auto"}                                    # no choice of one


def reads(rig, other) -> "list[str]":
    """Which list each read from now on is of, in order."""
    seen, ours, theirs = [], rig.cli.list_raw, other.read_rows               # both, as they are
    async def here(cwd):
        """Claude Code's list."""
        seen.append("")
        return await ours(cwd)
    async def beside():
        """The other's."""
        seen.append(OTHER)
        return await theirs()
    rig.cli.list_raw, other.read_rows = here, beside                         # counted
    return seen                                                              # grows with each read


@pytest.mark.parametrize("command", ["stop", "restart", "delete"])
def test_an_act_reads_the_list_of_its_session_and_no_other(tmp_path, command):
    """The same id in both: the act is judged by the list it was asked of, whatever the other one says."""
    async def case(key):
        rig, other = both(tmp_path / (key or "x").replace("/", "-"), [entry(A)], there(A))
        await read(rig)
        seen = reads(rig, other)
        if key == A:                                                         # deleted there, or ended
            rig.cli.entries = []
        else:
            other.rows = ()
        answer = await rig.table.call(command, {"session": key}, PAGE_CALLER)
        return answer["ok"], seen, drawn(rig)
    assert asyncio.run(case(its(A))) == (True, [OTHER], [A])                 # its own list, once; its own row gone
    assert asyncio.run(case(A)) == (True, [""], [its(A)])                    # and the other way


def test_a_delete_that_left_the_session_listed_is_said_so(tmp_path):
    """The row is still in its own list: not deleted, though another list never had it."""
    async def case():
        rig, _other = both(tmp_path, [entry(B)], there(A))
        await read(rig)
        return await rig.table.call("delete", {"session": its(A)}, PAGE_CALLER), drawn(rig)
    answer, rows = asyncio.run(case())
    assert answer["ok"] is False and rows == [B, its(A)]                     # refused in words, nothing gone


def test_a_start_finds_its_own_session_whatever_another_cli_lists(tmp_path):
    """A session of the other CLI shows up in the same folder while Claude Code starts one: the one started is known."""
    async def case():
        rig, other = both(tmp_path, [entry(A)])
        await rig.backend.sessions.load_record()
        await read(rig)
        started = rig.cli.run_launch                                         # Claude Code's own start
        async def meanwhile(launch):
            """One session here, one there."""
            rig.cli.entries = [entry(A), entry(B, cwd=THERE)]
            other.rows = (there(B),)
            await rig.sessions.poll_once(its(B))                             # read before the start ends
            return await started(launch)
        rig.cli.run_launch = meanwhile
        return await rig.lifecycle.start_for_caller(THERE, None, False, "made-up caller", **ANY)
    result = asyncio.run(case())
    assert (result.row and result.row.key, result.several, result.error) == (B, (), None)


def test_a_past_conversation_is_offered_though_another_account_holds_one_of_its_id(tmp_path):
    """A copied folder: the conversation that runs in the other account is not the one of this history."""
    async def case(rows, here):
        rig, _other = both(tmp_path / str(len(here)), here, *rows)
        rig.transcripts_reader.write(sid("00000a09"), line(HERE, "made-up question"), "-p")  # not running here
        await read(rig)
        answer = await listing(rig, HERE)
        return [row["session_id"] for row in answer["result"]["rows"]]
    assert asyncio.run(case([there(B, sessionId=sid("00000a09"))], [])) == [sid("00000a09")]  # held there only
    assert asyncio.run(case([], [entry(B, sessionId=sid("00000a09"))])) == []  # held here: a copy would start


def test_a_session_of_another_terminal_is_brought_by_its_own_cli(tmp_path):
    """The conversation is open in a terminal of each account, and in the background of the first. The other's is ended
    and resumed there; Claude Code's two are never touched, nor taken for it. A list that cannot be read keeps it for ↵,
    which reads that list again."""
    async def case():
        can = replace(ALL, bring=True)                                       # it continues a conversation here
        rig, other = both(tmp_path, [interactive(pid=5151), entry(A, sessionId=S)], elsewhere(pid=6161), can=can)
        rig.adapters.process_end.cli = Listed(other)                         # a hang-up ends one of its sessions
        rig.join()
        await read(rig)
        key = its(f"sid:{S}")                                                # its row, open elsewhere
        await rig.table.call("select", {"session": key}, PAGE_CALLER)
        await rig.settle()
        whole = other.read_rows                                              # its list, as it is
        async def broken():
            """Read once with the session gone, then not at all."""
            other.read_rows = failing if not other.rows else broken
            return await whole()
        async def failing():
            """A list that cannot be read."""
            raise FAILED
        other.read_rows = broken
        first = await until_done(rig, bring(rig, key=key))                   # ended there, then the list fails
        between = card(rig), [line.argv for line in other.lines], list(rig.adapters.process_end.asked)
        other.read_rows = whole                                              # it reads again
        listed = there("000000b1", sessionId=S, **APPROVAL)                  # what the resume gives
        ran = other.run
        async def resumed(line):
            """The resume, then its entry."""
            other.rows = (listed,)
            return await ran(line)
        other.run = resumed
        await rig.table.call("select", {"session": key, "open": True}, PAGE_CALLER)  # ↵ on the card
        for _ in range(4):                                                   # its task, the reads, the follow
            await rig.settle(); await rig.clock.advance(0.5)
        return first, between, [line.argv for line in other.lines], rig
    first, between, ran, rig = asyncio.run(case())
    assert first["ok"] is False and between == ("not_brought", [], [(6161, its(f"sid:{S}"))])  # its process, once
    assert ran == [(OTHER, "resume", S)] and not [n for n, _ in rig.cli.calls if n != "list_raw"]  # and its own line
    assert rig.hub.view.selected == its("000000b1") and f"sid:{S}" in drawn(rig)  # followed there; the first one stays
