"""A session started or resumed from Claude Code's agent view opened in the app is the app's own (the view's claim:
`model.own.view_claimed`, applied by `Recorder.merge`), in the real wiring over the fakes with the real claim policy
(`model.own.claimed`), under which every listed row is a stranger until the app makes it its own. While the view is
open, and for `CLAIM_S` after its end, a whole read claims a background row with no entry that the last whole read
before the view did not list (dispatched), or listed stopped and lists running now (resumed); a session already
running when the view opened stays elsewhere. The claimed row is drawn at its place, the selection does not move, the
view stays in the pane, and the state the row has at that read raises no notification. Every expected value is
written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model import own as rules                                           # the real claim policy
from ade.model.command_line import CliError, CliResult, CommandLine          # a read of the list that fails
from ade.model.driving import PtyKind                                        # the pane's kinds
from ade.model.view import select                                            # a selection moved with no attach
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import entry                                         # a made-up background entry
from tests.usecases.test_agents_pane import ViewRig, pane, shown             # the view's rig; the pane; the view opened

A, B, C, D, E, S = "0000000a", "0000000b", "0000000c", "0000000d", "0000000e", "00000005"  # background sessions
WORKING = {"state": "working", "status": "busy"}                             # a running row at work
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # orange: needs the person


def drawn(rig) -> list:
    """The keys of the pushed rows."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the person sees


def events(rig) -> list:
    """The kinds and keys of the notification events pushed so far."""
    return [(e["kind"], e["key"]) for e in rig.hub.state()["events"]]        # what a page would notify


def failing(rig) -> CliError:
    """A read of the list that fails, as the real adapter raises it."""
    line = CommandLine(("claude", "agents", "--json", "--all"), "/home/user")  # the list's line
    return CliError("made-up list failure", CliResult(line, 1, "", ""))       # its failure


async def listed(rig, *entries) -> list:
    """The list now holds `entries`; one whole read; the keys drawn after it."""
    rig.cli.entries = list(entries)                                          # what Claude Code lists now
    await rig.sessions.poll_once()                                           # one whole read
    return drawn(rig)                                                        # what the person sees


async def viewed(tmp_path, entries=None, own: "str | None" = None) -> ViewRig:
    """`entries` listed (A and B by default: strangers to the real rule), `own` made the app's own and selected (None:
    nothing selected), one page that owns the size, then Claude Code's agent view opened in the pane."""
    rig = ViewRig(tmp_path, entries or [entry(A), entry(B)], claim=rules.claimed)  # nobody's session is own
    await rig.sessions.poll_once()                                           # the last whole read before the view
    if own is not None:                                                      # one session of the app's
        await rig.sessions.record.mark([rig.row(own)])                       # made own, as a launch marks it
        await rig.sessions.poll_once()                                       # drawn
        rig.hub.apply(lambda v: select(v, own))                              # selected, with no attach asked
    page, _sink = rig.join()                                                 # one page, acknowledging
    rig.terminal.report(page, "input", True)                                 # it owns the size
    await shown(rig)                                                         # the view open in the pane
    return rig                                                               # for the case


def test_a_session_dispatched_from_the_open_agent_view_is_own_and_drawn(tmp_path):
    # Catches: a session the person dispatched from the agent view opened in the app listed only under «elsewhere».
    async def body():
        rig = await viewed(tmp_path)                                         # the view open, A and B strangers
        rig.cli.entries = [entry(A), entry(B), entry(C, **WORKING)]          # C dispatched from the view
        await rig.sessions.poll_once()                                       # the read that lists it
        return drawn(rig), rig.sessions.record.entry(f"00000000-0000-4000-8000-{0xC:012x}") is not None
    assert asyncio.run(body()) == ([C], True)                                # own, recorded, drawn alone


def test_a_session_listed_stopped_before_the_view_and_resumed_from_it_is_own(tmp_path):
    # Catches: a stopped session the person resumed from the agent view listed only under «elsewhere».
    async def body():
        rig = await viewed(tmp_path, [entry(A), entry(B, pid=None)])         # B stopped before the view
        return await listed(rig, entry(A), entry(B, pid=4343, **WORKING))    # B resumed from it
    assert asyncio.run(body()) == [B]                                        # B own; A, running before, is not


def test_a_session_already_running_when_the_view_opened_stays_elsewhere(tmp_path):
    # Catches: every session of the machine made the app's own by opening the view (the list cannot see an attach).
    async def body():
        rig = await viewed(tmp_path)                                         # A and B running
        one = await listed(rig, entry(A, **WAITS), entry(B, **WORKING))      # both still running, their state moved
        two = await listed(rig, entry(A, pid=4545, **WORKING), entry(B))     # A with another process
        return one, two, events(rig)
    assert asyncio.run(body()) == ([], [], [])                               # elsewhere, never notified


def test_the_view_ended_by_a_selection_claims_for_sixty_seconds_more_then_nothing(tmp_path):
    # Catches: a claim that never ends after the commonest end of the view (a press on a row, which closes the view
    # without its child ever exiting on its own), or one that ends at once with the view.
    async def body():
        rig = await viewed(tmp_path, [entry(A), entry(D)], own=D)            # D own and selected, A a stranger
        await rig.table.call("select", {"session": D, "open": True}, PAGE_CALLER)  # ↵ on D: the view closes
        kind = rig.terminal.kind                                             # what the pane runs now
        await rig.sessions.poll_once()                                       # the read that hears the end
        await rig.clock.advance(30)                                          # half a minute later
        mid = await listed(rig, entry(A), entry(D), entry(C, **WORKING))     # C dispatched just before the end
        await rig.clock.advance(31)                                          # past the sixty seconds
        late = await listed(rig, entry(A), entry(D), entry(C, **WORKING), entry(E, **WORKING))  # E from elsewhere
        return kind, mid, late
    assert asyncio.run(body()) == (PtyKind.ATTACH, [D, C], [D, C])           # C own, E elsewhere


def test_the_views_own_end_claims_for_sixty_seconds_more_then_nothing(tmp_path):
    # Catches: a claim that never ends when the person leaves the view (its child exits), or the end missed while the
    # pane still shows the ended view's screen.
    async def body():
        rig = await viewed(tmp_path)                                         # nothing selected
        rig.pty.end(0)                                                       # the person left the view
        kinds = [rig.terminal.kind]                                          # the ended view's screen
        await rig.clock.advance(0)                                           # the scheduled attach rule
        kinds.append(rig.terminal.kind)                                      # given back: nothing selected
        await rig.sessions.poll_once()                                       # the read that hears the end
        await rig.clock.advance(61)                                          # past the sixty seconds
        return kinds, await listed(rig, entry(A), entry(B), entry(C, **WORKING))  # C from elsewhere
    assert asyncio.run(body()) == ([PtyKind.AGENTS, None], [])               # C elsewhere


def test_a_view_opened_after_a_failed_read_claims_no_stranger(tmp_path):
    # Catches: every session of the machine claimed when the view opens after a failed read (no rows known then),
    # with no whole read since the start, or after a whole read that listed the stranger.
    async def body():
        rig = ViewRig(tmp_path, [entry(A)], claim=rules.claimed)             # A a stranger
        rig.cli.list_error = failing(rig)                                    # the first read fails
        await rig.sessions.poll_once()                                       # no whole read since the start
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # it owns the size
        await shown(rig)                                                     # the view open
        rig.cli.list_error = None                                            # the list reads again
        first = await listed(rig, entry(A), entry(S, **WORKING))             # the claim's first whole read
        then = await listed(rig, entry(A), entry(S, **WORKING), entry(C))    # C dispatched after it
        rig.cli.list_error = failing(rig)                                    # a read fails again
        await rig.sessions.poll_once()                                       # with a view no longer asked for
        await shown(rig)                                                     # a second view, after a failed read
        rig.cli.list_error = None                                            # the list reads again
        last = await listed(rig, entry(A), entry(S, **WORKING), entry(C))    # the same sessions
        return first, then, last
    assert asyncio.run(body()) == ([], [C], [C])                             # A and S stay elsewhere


def test_a_second_view_replaces_the_claim(tmp_path):
    # Catches: a second press of the view while the first claim's sixty seconds run, its sessions left elsewhere once
    # the first claim's time is up.
    async def body():
        rig = await viewed(tmp_path)                                         # the first view
        rig.pty.end(0)                                                       # the person left it
        await rig.clock.advance(0)                                           # given back
        await rig.sessions.poll_once()                                       # its end heard: sixty seconds
        await rig.clock.advance(50)                                          # within them
        await shown(rig)                                                     # the second view
        await rig.clock.advance(20)                                          # past the first claim's time
        return await listed(rig, entry(A), entry(B), entry(C, **WORKING))    # C dispatched from the second
    assert asyncio.run(body()) == [C]                                        # own: the claim is the second view's


def test_the_claimed_row_is_drawn_the_selection_stays_the_view_stays_and_nothing_is_notified(tmp_path):
    # Catches: «<name> needs you» notified for a session the person just dispatched from the view, the selection
    # moved onto it, or the view closed by the read that draws it.
    async def body():
        rig = await viewed(tmp_path, [entry(A), entry(D)], own=D)            # D own and selected, the view over it
        view = rig.pty                                                       # the view's pty
        keys = await listed(rig, entry(A), entry(D), entry(C, **WAITS))      # C dispatched, needs the person
        orange = rig.hub.state()["need_you"]                                 # counted
        await rig.clock.advance(2)                                           # one more read, still orange
        await listed(rig, entry(A), entry(D), entry(C, **WAITS))             # nothing new
        return keys, orange, events(rig), rig.hub.view.selected, pane(rig)["kind"], view.closed
    assert asyncio.run(body()) == ([D, C], 1, [], D, "agents", False)
