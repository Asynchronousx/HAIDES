"""What the app keeps of each row, with two lists: a whole read of one drops what that one no longer lists and nothing
of the other's, nor of one that was not read whole. Would catch: a question asked again because another CLI was read, a
«ready» lost, a shell with a job in it hung up, a notification given twice.
"""
import asyncio                                                               # the use cases are async
import itertools                                                             # sums that change

from ade import launcher                                                     # the start
from ade.model.changes import Counts                                         # a row's `+n,-n`
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.usecases.tab_shell_rig import TabShellRig                         # both kinds of shells
from tests.usecases.two_rig import A, APPROVAL, B, WORKING, YOUR_TURN, beside, both, entry, its, read, there

FAILED = CliError("made-up failure", CliResult(CommandLine(("made-up",), "/"), 1, "", ""))


async def looked(rig, key: str) -> None:
    """The Diff tab of the row `key` looked at by the person, then left."""
    await rig.table.call("select", {"session": key}, PAGE_CALLER)            # the row
    await rig.table.call("tab", {"tab": "diff"}, PAGE_CALLER)                # its sums in view
    await rig.settle()                                                       # read, and drawn
    await rig.table.call("tab", {"tab": "session"}, PAGE_CALLER)             # and no more: kept
    await rig.settle()                                                       # written


async def kept(rig) -> "tuple[list, list, list]":
    """The keys of the waits, of the rows ready and of the Diff sums seen, as the disk holds them."""
    await rig.backend.ready.flush()                                          # what is not written yet
    held = rig.adapters                                                      # the three files
    return sorted(held.seen.waits), sorted(held.ready.ready), sorted(held.diff_seen.marks)


def test_a_whole_read_of_one_drops_nothing_of_the_other(tmp_path):
    """A waits and B's turn ends in both; the Diff tab of each A was looked at. Then only one list is read, then the
    other one fails, then it is read whole with nothing in it. Each step ends with a write of the three files."""
    async def case():
        rig, other = both(tmp_path, [entry(A, **APPROVAL), entry(B, **WORKING)],
                          there(A, **APPROVAL), there(B, **WORKING))
        ticks = itertools.count(1)                                           # sums that never stay the same: each
        rig.backend.changes.counts = lambda row: Counts(next(ticks), 1)      # look is a new mark, so a write
        rig.join()                                                           # a visible page
        for load in (rig.backend.ready.load, rig.backend.seen.load, rig.backend.diff_seen.load):
            await load()                                                     # as a start does
        await read(rig)
        rig.cli.entries = [entry(A, **APPROVAL), entry(B, **YOUR_TURN)]      # each B's turn ended
        other.rows = (there(A, **APPROVAL), there(B, **YOUR_TURN))
        await read(rig)
        await looked(rig, A); await looked(rig, its(A))
        first = await kept(rig)
        rig.cli.entries = [entry(B, **APPROVAL)]                             # A deleted; B asks
        await rig.sessions.poll_once()                                       # only Claude Code's list
        await looked(rig, B)
        alone = await kept(rig)
        other.error = FAILED                                                 # it proves nothing
        await rig.sessions.poll_once(its(A))
        rig.cli.entries = [entry(B, **YOUR_TURN)]                            # answered
        await rig.sessions.poll_once()
        await looked(rig, B)
        failed = await kept(rig)
        other.error, other.rows = None, ()                                   # both its sessions deleted there
        await rig.sessions.poll_once(its(A))
        rig.cli.entries = [entry(B, **APPROVAL)]
        await rig.sessions.poll_once()
        await looked(rig, B)
        return first, alone, failed, await kept(rig)
    first, alone, failed, gone = asyncio.run(case())
    assert first == ([A, its(A)], [B, its(B)], [A, its(A)])                  # both of each
    assert alone == ([B, its(A)], [its(B)], [B, its(A)])                     # Claude Code's alone changed
    assert failed == ([its(A)], [its(B)], [B, its(A)])                       # a failed read drops nothing
    assert gone == ([B], [], [B])                                            # the other's went with its own read


def test_a_notification_is_of_one_list_and_given_once(tmp_path):
    """A source's first read notifies nothing, whichever other was read before; what changes later is said once."""
    async def case():
        rig, other = both(tmp_path, [entry(A, **WORKING)], there(A, **APPROVAL), there(B, **WORKING))
        said = []                                                            # after each read, the rows named so far
        async def step(key=""):
            """One read, and what it left."""
            await rig.sessions.poll_once(key)
            said.append([event["key"] for event in rig.hub.state()["events"]])
        await step(); await step(its(A))                                     # the first read of each: nothing
        other.rows = (there(A, **APPROVAL), there(B, **APPROVAL))            # its B needs the person
        await step(); await step(its(A)); await step(); await step(its(A))   # read in turn
        rig.cli.entries = [entry(A, **APPROVAL)]                             # Claude Code's A does too
        await step(its(A)); await step()
        return said
    assert asyncio.run(case()) == [[], [], [], [its(B)], [its(B)], [its(B)], [its(B)], [its(B), A]]


def test_a_shell_ends_with_its_own_session_only(tmp_path):
    """The same conversation in both. Claude Code's session deleted ends its two shells and moves none to the other's
    row; a failed list ends nothing of its own; its session gone from a whole read ends the other two."""
    async def case():
        rig = TabShellRig(tmp_path, entries=[entry(A)])                      # Claude Code's
        other = beside(rig, there(A))                                        # the same id, the same conversation
        await read(rig)
        sink, _ = await rig.joined()                                         # a page
        await rig.tab_joined()                                               # with the Shell tab's socket too
        for key in (A, its(A)):                                              # a shell in the drawer, one in the tab
            await rig.shown(key, sink)
            await rig.tab("shell")
            await rig.tab("session")
        shells = rig.shell_ptys()                                            # A's two, then its two
        async def after(key="") -> "list[bool]":
            """One read, and which ended."""
            await rig.sessions.poll_once(key)
            return [pty.closed for pty in shells]
        steps = [await after(), await after(its(A))]                         # listed in both
        rig.cli.entries, other.error = [], FAILED                            # one deleted; the other cannot be read
        steps += [await after(), await after(its(A)), await after()]
        other.error, other.rows = None, ()                                   # deleted there too
        return [*steps, await after(), await after(its(A))]
    none, first, every = [False] * 4, [True, True, False, False], [True] * 4
    assert asyncio.run(case()) == [none, none, first, first, first, first, every]


def test_a_shell_is_not_handed_to_a_copy_of_its_conversation(tmp_path):
    """Claude Code's session deleted while the other account lists the same conversation: its shells end with it."""
    async def case():
        rig = TabShellRig(tmp_path, entries=[entry(A)])                      # Claude Code's
        beside(rig, there(A))                                                # the copy, with no shell
        await read(rig)
        sink, _ = await rig.joined()                                         # a page
        await rig.tab_joined()                                               # with the Shell tab's socket too
        await rig.shown(A, sink)                                             # the drawer's
        await rig.tab("shell")                                               # the tab's
        rig.cli.entries = []
        await rig.sessions.poll_once()                                       # gone from a whole read
        return [pty.closed for pty in rig.shell_ptys()]
    assert asyncio.run(case()) == [True, True]                               # neither runs on under another session


def test_what_the_last_run_kept_stays_until_its_own_list_is_read(tmp_path):
    """A start whose second list cannot be read: a wait, a question seen, a «ready» and the Diff sums of its sessions
    are still on the disk after the first list was read and every file written again."""
    async def case():
        rig, other = both(tmp_path, [entry(B, **APPROVAL)])
        held = rig.adapters                                                  # the three files, as they were left
        held.seen.waits, held.seen.marks = {its(A): (1.0, 2)}, {its(B): 4}
        held.ready.ready, held.ready.working = [its(A)], [its(B)]
        held.diff_seen.marks = {its(A): (3, 1)}
        other.error = FAILED                                                 # no list
        rig.backend.changes.counts = lambda row: Counts(7, 7)                # Claude Code's sums
        await launcher.start(rig.backend)
        rig.join()                                                           # a visible page
        await rig.settle()                                                   # both lists read
        rig.cli.entries = [entry(B, **WORKING)]                              # each file written: a wait ends,
        await rig.sessions.poll_once()
        await looked(rig, B)                                                 # the sums are seen, a row works
        waits, ready, sums = await kept(rig)
        return waits, sorted(held.seen.marks), ready, held.ready.working, sums, len(held.seen.writes)
    waits, marks, ready, working, sums, writes = asyncio.run(case())
    assert (waits, marks, sums) == ([its(A)], [its(B)], [B, its(A)])         # and Claude Code's own beside them
    assert (ready, working, writes) == ([its(A)], [B, its(B)], 2)            # the wait of B: begun, ended


def test_a_folder_stays_chosen_until_each_list_was_read_whole(tmp_path):
    """The filter's folder holds only sessions of the source that cannot be read: it is not taken for empty."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(B))
        await read(rig)
        await rig.table.call("filter", {"text": ""}, PAGE_CALLER)            # the line open
        await rig.table.call("filter-folder", {"folder": "/home/user/project-2"}, PAGE_CALLER)  # its folder
        steps = [rig.hub.view.only_folder]
        other.error = FAILED                                                 # none of its rows are there
        await read(rig); await rig.sessions.poll_once()
        steps.append(rig.hub.view.only_folder)
        other.error, other.rows = None, ()                                   # and now there is none
        await read(rig)
        return [*steps, rig.hub.view.only_folder]
    assert asyncio.run(case()) == ["/home/user/project-2", "/home/user/project-2", None]
