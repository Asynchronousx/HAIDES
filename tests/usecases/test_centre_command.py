"""`centre [shown]` through the table: it hides the session beside an open file or brings it back,
kept for the next start and pushed to every page; with no file it is refused in words and nothing moves; an outside
caller is refused inside the quiet period, like every command that changes the shared view.
"""
import asyncio                                                               # the table is async

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page, and an outside caller
from tests.usecases.test_layout_kept import restarted                        # a second start over the same store
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

NO_FILE = "no file is open: the session is hidden only beside an open file"  # the refusal's words
QUIET = "the person is at the keys of HAIDES now: try again in a few seconds"                      # `model.driving.Refusal.QUIET`
CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000ff", "made-up caller")  # an outside session


def test_centre_hides_the_session_beside_a_file_kept_and_pushed(tmp_path):
    # Catches: a centre that is not kept for the next start, not pushed to the pages, or refused with a file open.
    async def body():
        rig = Rig(tmp_path)                                                  # a first start
        pushed = []                                                          # what a page receives
        rig.hub.subscribe(pushed.append)                                     # one page
        await rig.table.call("open-file", {"path": "src/a.py"}, PAGE_CALLER)  # a file open
        hidden = await rig.table.call("centre", {}, PAGE_CALLER)             # the other way: hidden
        kept = rig.store.layout["centre"]                                    # what the next start reads
        shown = await rig.table.call("centre", {"shown": True}, PAGE_CALLER)  # said outright: back
        again = await rig.table.call("centre", {"shown": False}, PAGE_CALLER)  # hidden again
        return rig, pushed, hidden, kept, shown, again
    rig, pushed, hidden, kept, shown, again = asyncio.run(body())            # one run
    assert hidden["ok"] and hidden["result"]["centre"] is False and hidden["result"]["file"] == "src/a.py"
    assert kept is False and pushed[-1]["view"]["centre"] is False           # kept, and the page drew it
    assert shown["ok"] and shown["result"]["centre"] is True                 # back
    assert again["ok"] and restarted(rig).state()["view"]["centre"] is False  # a start shows the file alone


def test_centre_with_no_file_is_refused_and_changes_nothing(tmp_path):
    # Catches: an empty window (no session, no file), or a refusal that still saved or pushed a view.
    async def body():
        rig = Rig(tmp_path)                                                  # nothing open
        before, layout = rig.hub.view, rig.store.layout                      # the view; what is kept
        answers = [await rig.table.call("centre", args, PAGE_CALLER) for args in ({}, {"shown": False})]
        return rig, before, layout, answers
    rig, before, layout, answers = asyncio.run(body())                       # one run
    assert answers == [{"ok": False, "error": NO_FILE}] * 2                  # refused, said
    assert rig.hub.view == before and rig.store.layout == layout             # nothing moved, nothing written


def test_an_outside_caller_is_refused_in_the_quiet_period(tmp_path):
    # Catches: another session hiding the session under the person's hands.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        page = rig.terminal.join(Sink())                                     # one page
        await rig.table.call("open-file", {"path": "src/a.py"}, PAGE_CALLER)  # a file open
        rig.terminal.report(page, "input", False)                            # the person pressed a key just now
        inside = await rig.table.call("centre", {}, CALLER)                  # from outside, at once
        await rig.clock.advance(6.0)                                         # past the quiet period (5 s)
        after = await rig.table.call("centre", {}, CALLER)                   # from outside, later
        return inside, after
    inside, after = asyncio.run(body())                                      # one run
    assert inside == {"ok": False, "error": QUIET}                           # refused, with the reason
    assert after["ok"] and after["result"]["centre"] is False                # accepted after it
