"""`usecases/notify.Notices` through `Sessions`, over the real wiring of `launcher.build`
with the fake list and the fake clock: each event pushed once in the state's part `events` and kept there until the
bound drops it; nothing at the first poll; a read that failed or was misshapen is not compared; the setting is read
at each poll and a poll under `off` still counts as the last one; an event's number begins with the instant of the
use case's first call. Every expected value is written out here, never produced by the code under test.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a list read that fails
from ade.model.settings import EVENTS_KEPT                                   # the bound, checked below
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two background rows
WORKING = {"state": "working", "status": "busy"}                             # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
FIRST = "1800000000000"                                                      # the fake clock's wall at its start, ms
NEEDS_A = {"kind": "needs", "key": A, "name": "made-up text 0000000a", "title": "made-up text 0000000a needs you",
           "body": "project-1, needs approval"}
NEEDS_B = {"kind": "needs", "key": B, "name": "made-up text 0000000b", "title": "made-up text 0000000b needs you",
           "body": "project-1, needs approval"}


async def poll(rig: Rig, *entries: dict) -> list[dict]:
    """The list as given, one poll through `Sessions`; the part `events` as pushed after it."""
    rig.cli.entries = list(entries)                                          # what `claude agents` lists now
    await rig.sessions.poll_once()                                           # one read, published
    return rig.hub.state()["events"]                                         # as every page receives it


def numbered(events: list[dict]) -> list[str]:
    """The numbers of the events, in order."""
    return [event["number"] for event in events]                             # the tags a page shows them under


def test_nothing_at_the_first_poll_then_each_event_once_kept_until_the_bound_drops_it(tmp_path):
    # Catches: a bubble for every orange row at the start, an event given again at every poll while its row stays
    # orange (one bubble a poll), an event dropped before the bound or a part that grows for the backend's life.
    async def body():
        rig = Rig(tmp_path)                                                  # the fixture's list is replaced below
        pushed: list[list[str]] = []                                         # the part as each push carried it
        rig.hub.subscribe(lambda state: pushed.append(numbered(state["events"])))  # a page
        assert await poll(rig, entry(A, **APPROVAL), entry(B, **WORKING)) == []  # the first poll: nothing
        assert await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL)) == [{"number": f"{FIRST}-1", **NEEDS_B}]
        assert numbered(await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL))) == [f"{FIRST}-1"]  # once
        assert [p for i, p in enumerate(pushed) if i == 0 or p != pushed[i - 1]] == [[], [f"{FIRST}-1"]]
        for _ in range(EVENTS_KEPT + 1):                                     # B calms and turns orange again, each
            await poll(rig, entry(A, **APPROVAL), entry(B, **WORKING))       # working
            await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL))      # one more «needs you»
        assert EVENTS_KEPT == 10                                             # the bound this test was written for
        assert numbered(rig.hub.state()["events"]) == [f"{FIRST}-{n}" for n in range(3, 13)]  # the last ten
    asyncio.run(body())


def test_what_ended_while_the_app_was_closed_waits_for_the_first_page(tmp_path):
    # Catches: an event that is pushed before there is a page, which takes what it finds for shown; or a start that
    # tells of every session that waits, as it did before the app was closed.
    async def body():
        rig = Rig(tmp_path)
        rig.backend.notices.use_before(lambda: [A])                          # it worked; B waited then already
        rig.backend.notices.wait_for_page()                                  # a served start
        early = await poll(rig, entry(A, **YOUR_TURN), entry(B, **APPROVAL))
        rig.backend.notices.page_joined()
        await rig.clock.advance(0.5)                                         # its first state is being drawn
        at_once = rig.hub.state()["events"]
        await rig.clock.advance(1.0)
        first = [(event["kind"], event["key"]) for event in rig.hub.state()["events"]]
        await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL))          # from here on without any wait
        return early, at_once, first, len(rig.hub.state()["events"])
    assert asyncio.run(body()) == ([], [], [("finished", A)], 2)


def test_a_read_that_failed_or_was_misshapen_is_not_compared(tmp_path):
    # Catches: an orange row taken as new after a failed read (its rows are none) or a misshapen one (a row missing),
    # which would bubble every waiting session again, or a row that turned orange meanwhile never told.
    async def body():
        rig = Rig(tmp_path)                                                  # the real wiring
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        await poll(rig, entry(A, **APPROVAL), entry(B, **WORKING))           # the first poll
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the list fails
        assert await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL)) == []  # not compared
        rig.cli.list_error = None                                            # it reads again
        assert await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL)) == [{"number": f"{FIRST}-1", **NEEDS_B}]
        broken = {"kind": "background", "cwd": "/home/user/project-1"}       # no id, no start: misshapen
        assert numbered(await poll(rig, entry(A, **WORKING), broken)) == [f"{FIRST}-1"]  # B missing: not compared
        assert numbered(await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL))) == [f"{FIRST}-1"]  # A, B orange
        await poll(rig, entry(A, **WORKING), entry(B, **APPROVAL))           # A works again (a whole read)
        await poll(rig, entry(A, **APPROVAL), broken)                        # A turns orange in a misshapen read
        assert rig.hub.state()["rows_problem"] is not None                   # said as misshapen
        assert numbered(rig.hub.state()["events"]) == [f"{FIRST}-1"]         # not told yet
        events = await poll(rig, entry(A, **APPROVAL), entry(B, **APPROVAL))  # the next whole read
        assert events == [{"number": f"{FIRST}-1", **NEEDS_B}, {"number": f"{FIRST}-2", **NEEDS_A}]
    asyncio.run(body())


def test_the_setting_is_read_at_each_poll_and_off_then_all_gives_nothing_old(tmp_path):
    # Catches: a setting read once at start (a change ignored until a restart), or a poll under `off` not kept as
    # the last one, so that switching back to `all` bubbles what happened while it was off.
    async def body():
        rig = Rig(tmp_path)                                                  # the real wiring
        await poll(rig, entry(A, **WORKING), entry(B, **WORKING))            # the first poll
        rig.settings.set_person_only("notify", "off")                        # the person's line, as the page sends it
        assert await poll(rig, entry(A, **APPROVAL), entry(B, **YOUR_TURN)) == []  # off: none
        rig.settings.set_person_only("notify", "all")                        # back
        assert await poll(rig, entry(A, **APPROVAL), entry(B, **YOUR_TURN)) == []  # nothing old
        rig.settings.set_person_only("notify", "needs")                      # «needs you» only
        await poll(rig, entry(A, **WORKING), entry(B, **WORKING))            # both work again
        events = await poll(rig, entry(A, **APPROVAL), entry(B, **YOUR_TURN))  # one of each kind
        assert events == [{"number": f"{FIRST}-1", **NEEDS_A}]               # «finished» held back
        rig.settings.set_person_only("notify", "all")                        # both
        await poll(rig, entry(A, **WORKING), entry(B, **WORKING))            # both work again
        events = await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))  # B finishes
        assert events[-1] == {"number": f"{FIRST}-2", "kind": "finished", "key": B, "name": "made-up text 0000000b",
                              "title": "made-up text 0000000b finished", "body": "project-1, your turn"}
    asyncio.run(body())


def test_the_numbers_of_two_use_cases_first_called_a_second_apart_differ(tmp_path):
    # Catches: a number that restarts the same after a restart of the app (a page still open would take the new
    # event as shown), or an instant read when the backend is built rather than at the first poll.
    async def body():
        for name in ("first", "second"):                                     # a folder for each app
            (tmp_path / name).mkdir()                                        # as pytest gives one
        first, second = Rig(tmp_path / "first"), Rig(tmp_path / "second")   # two starts of the app
        await second.clock.advance(1.0)                                      # the second polls a second later
        for rig in (first, second):                                          # the same two polls in each
            await poll(rig, entry(A, **WORKING))                             # its first poll
            await poll(rig, entry(A, **APPROVAL))                            # one event
        assert numbered(first.hub.state()["events"]) == [f"{FIRST}-1"]
        assert numbered(second.hub.state()["events"]) == ["1800000001000-1"]
    asyncio.run(body())
