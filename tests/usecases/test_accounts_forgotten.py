"""An account that a person forgets (`Accounts.forget`): what leaves the window, what is left alone, what is answered to
whoever still names it. On the rig: the real wiring over the fakes. Would catch: a session stopped, a login lost or a
record written over because its account left the list; a row, a problem or a program of it that stays; a call that fails
as a fault of the app where a word was owed.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a moment

from ade import launcher                                                     # the end
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.source import SourceRead                                      # an empty list
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.api.test_both_ways import ARGS                                    # valid arguments for each command
from tests.usecases.accounts_rig import (ID, KEPT, NAME, PLACE, add, denied, done, it, left, lists, logged, mine,
                                         rig_of, started)                    # the accounts here
from tests.usecases.two_rig import A, APPROVAL, B, WORKING, drawn, there     # two short ids; a page's rows


async def with_work(tmp_path, *rows, **more):
    """A running backend whose account `work` lists `rows`, beside Claude Code's `A`; a page shows the pane."""
    rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=lists(*rows), **more))
    rig.join()                                                               # its terminal
    return rig


async def opened(rig, key: str):
    """The row `key` clicked: its session in the pane; the pty."""
    await done(rig, "select", session=key, now=True)                         # as a click
    await rig.settle()
    assert rig.pty.opened is not None and rig.terminal.kind is PtyKind.ATTACH  # open
    return rig.pty


def test_a_forgotten_account_leaves_at_once_and_nothing_of_it_is_touched(tmp_path):
    """Its rows, its part of every count, its session in the pane and the selection: gone when the command answers. No
    session is stopped, nothing of it is run, and what is kept of it stays as it was."""
    async def case():
        rig = await with_work(tmp_path, there(A), there(B, **APPROVAL))
        pty, record = await opened(rig, mine(B)), rig.adapters.record.of(ID)
        before = rig.hub.state()["need_you"], record.record, len(record.writes), list(it(rig).lines)
        first = rig.hub.state()["sources"][0]                                # what a page knows of the default one
        left = await done(rig, "account-forget", source=NAME)
        state = rig.hub.state()                                              # nothing has run since the answer
        return rig, pty, before, left, (state, first), (record.record, len(record.writes), list(it(rig).lines))
    rig, pty, before, left, (state, first), after = asyncio.run(case())
    assert [one["name"] for one in left] == ["Claude Code"] and rig.adapters.added.sources == ()
    assert drawn(rig) == [A] and (before[0], state["need_you"]) == (1, 0) and state["rows_problem"] is None
    assert (rig.hub.view.selected, state["terminal"]["card"]["kind"], pty.closed) == (None, "none", True)
    assert state["sources"] == [first] and (first["id"], first["name"]) == ("", "Claude Code")  # as it was beside it
    assert it(rig).acts == [] and after == before[1:] and before[1].entries  # its record as it was
    assert logged(rig, "account.forgotten") == [{"name": NAME}]


def test_the_session_of_another_account_stays_open(tmp_path):
    """The selection and the pane are the default one's: untouched."""
    async def case():
        rig = await with_work(tmp_path, there(B))
        pty = await opened(rig, A)
        await done(rig, "account-forget", source=ID)                         # by its id
        return rig, pty
    rig, pty = asyncio.run(case())
    assert (rig.hub.view.selected, pty.closed, len(rig.ptys)) == (A, False, 1) and drawn(rig) == [A]


def test_a_row_picked_while_the_pane_lets_go_is_let_go_as_well(tmp_path):
    """Another session of the account selected in that instant: nothing of it stays open or selected."""
    async def case():
        rig = await with_work(tmp_path, there(A), there(B))
        await opened(rig, mine(B))
        attach, picked = rig.terminal.attach, []

        async def slow(row, explicit=False):
            rig.terminal.attach = attach                                     # the first one alone, which lets go
            picked.append((await done(rig, "select", session=mine(A)), rig.hub.view.selected))  # a press meanwhile
            await attach(row, explicit)
        rig.terminal.attach = slow
        await done(rig, "account-forget", source=NAME)
        await rig.clock.advance(1)                                           # the rest before an attach
        await rig.settle()
        return rig, picked
    rig, picked = asyncio.run(case())
    assert picked[0][1] == mine(A) and rig.hub.view.selected is None and drawn(rig) == [A]
    assert len(rig.ptys) == 1 and rig.pty.closed                             # the one it had; no other was opened


def test_every_command_that_still_names_its_session_is_answered_in_words(tmp_path):
    """A page or a script that held a key of it: a refusal a person can read, and no fault in the log."""
    async def case():
        rig = await with_work(tmp_path, there(B))
        key, talk = mine(B), mine(there(B).session_id)
        await done(rig, "account-forget", source=NAME)
        named = [spec["name"] for spec in rig.table.listing() if any(a["type"] == "session" for a in spec["args"])]
        said = {name: await denied(rig, name, **{**ARGS.get(name, {}), "session": key}) for name in named}
        said |= {name: await denied(rig, name, session_id=talk) for name in ("restore", "forget")}  # by conversation
        said["account-forget"] = await denied(rig, "account-forget", source=NAME)  # once more
        return rig, said
    rig, said = asyncio.run(case())
    assert len(said) > 20 and all(said.values()) and logged(rig, "command.error") == []
    assert said["account-forget"] == "no added account is called work: there is none"


@pytest.mark.parametrize("command", ["stop", "restart", "delete", "hide"])
def test_an_act_under_way_when_its_account_goes_ends_in_words(tmp_path, command):
    """The CLI had been asked already: it is not asked twice, and the answer is no fault of the app."""
    async def case():
        rig = await with_work(tmp_path, there(B))
        source, go = it(rig), asyncio.Event()
        act = source.act

        async def slow(verb, row):
            await go.wait()                                                  # the CLI takes its time
            return await act(verb, row)
        source.act = slow
        asked = asyncio.ensure_future(rig.table.call(command, {"session": mine(B)}, PAGE_CALLER))
        await rig.settle()
        await done(rig, "account-forget", source=NAME)
        go.set()
        for _ in range(8):                                                   # the reads that follow an act
            await rig.settle(), await rig.clock.advance(1)
        return rig, await asked, source.acts
    rig, answer, acts = asyncio.run(case())
    assert len(acts) == 1 and logged(rig, "command.error") == [] and drawn(rig) == [A]
    assert answer["ok"] or "is not there any more" in answer["error"]        # done, or said


def test_a_read_under_way_when_its_account_goes_brings_nothing_back(tmp_path):
    """Its list answers late: no row, no problem, no pane, no notification, and the pane is told nothing of it. It is
    not asked again, by the clock or at a word of its own."""
    async def case():
        rig = await with_work(tmp_path, there(B, **WORKING))
        await opened(rig, mine(B))
        source, told, again = it(rig), [], []

        async def hears(row):
            told.append(None if row is None else row.key)
        rig.sessions.on_selected(hears)
        source.held = asyncio.Event()                                        # slow from now on
        late = asyncio.ensure_future(rig.sessions.poll_once(mine(B)))
        await rig.settle()
        await done(rig, "account-forget", source=NAME)
        source.rows = (there(B, **APPROVAL),)                                # it needs the person now
        source.held.set()
        await late

        async def read():
            again.append(1)
            return SourceRead(())
        source.read_rows = read                                              # whoever asks it from now on
        source.push([there(A), there(B)])                                    # and a word of its own
        await rig.clock.advance(60)
        await rig.settle()
        return rig, told, again
    rig, told, again = asyncio.run(case())
    assert drawn(rig) == [A] and mine(B) not in told and rig.hub.view.selected is None and again == []
    assert len(rig.ptys) == 1 and rig.pty.closed and rig.hub.state()["rows_problem"] is None
    assert [event for event in rig.hub.state()["events"] if event["key"] == mine(B)] == []


def test_a_row_is_told_to_nobody_once_its_account_is_gone(tmp_path):
    """The account goes while a poll reads what the selected session said last: the pane is not given that row again."""
    async def case():
        rig = await with_work(tmp_path, there(B))
        await opened(rig, mine(B))
        refresh, told = rig.transcripts.refresh, []

        async def forgets(row):
            await done(rig, "account-forget", source=NAME)                   # in the middle of the poll
            return await refresh(row)

        async def hears(row):
            told.append(row)
        rig.transcripts.refresh = forgets
        rig.sessions.on_selected(hears)
        await rig.sessions.poll_once(mine(B))
        return rig, told
    rig, told = asyncio.run(case())
    assert told == [] and rig.pty.closed and len(rig.ptys) == 1


def test_what_was_wrong_with_it_is_asked_no_more(tmp_path):
    """Its check ends with it: the bar says nothing, and no program of it runs at the next half minute."""
    failed = CliError("made-up failure", CliResult(CommandLine(("made-up",), "/"), 1, "", ""))

    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=left))  # nobody is signed in
        source, checks = it(rig), []
        source.error = failed                                                # and its list fails
        check = source.check

        async def counted():
            checks.append(1)
            return await check()
        source.check = counted
        await rig.clock.advance(30)                                          # it is asked again while it is there
        await rig.settle()
        during, said = len(checks), rig.hub.state()["rows_problem"]
        await done(rig, "account-forget", source=NAME)
        now = rig.hub.state()["rows_problem"]
        for _ in range(3):
            await rig.clock.advance(30)
            await rig.settle()
        await launcher.stop(rig.backend)
        return during, len(checks), said, now, rig.hub.state()["rows_problem"]
    during, after, said, now, later = asyncio.run(case())
    assert during == after == 1 and said is not None and now is later is None


def test_the_same_account_added_again_finds_what_was_known_of_it(tmp_path):
    """The same folder under the same name: the same id, and with it what the person had put away. Another folder under
    that name is another account, and finds nothing of the first."""
    async def case():
        rig = await with_work(tmp_path, there(A), there(B))
        await done(rig, "hide", session=mine(B))
        await done(rig, "account-forget", source=NAME)
        gone = drawn(rig), await done(rig, "history")
        again = await add(rig)
        back = drawn(rig), [row["session_id"] for row in await done(rig, "history")]
        await done(rig, "account-forget", source=NAME)
        other = await add(rig, NAME, "/home/user/.claude-other")
        return gone, again, back, other, drawn(rig)
    gone, again, back, other, fresh = asyncio.run(case())
    assert gone == ([A], []) and (again["source"], again["folder"], again["made"]) == (ID, PLACE, False)
    assert back == ([A, mine(A)], [mine(there(B).session_id)])               # what was put away stays so
    assert (other["source"], other["made"]) == (f"{ID}-2", True) and sorted(fresh) == sorted([A, f"{ID}-2/{A}", f"{ID}-2/{B}"])
