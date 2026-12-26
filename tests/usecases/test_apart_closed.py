"""What becomes of a session whose own window goes (`usecases/apart`), in the real wiring over the fakes: closed by its
person it is in the history, as Hide puts it there, and starts again from it with its conversation; gone in any other
way it is in the list, running."""
import asyncio                                                               # the app is one loop

from ade import serving                                                      # the backend's end
from ade.model.command_line import CliError, CliResult, CommandLine          # a program that cannot run
from ade.usecases.apart import GONE_S, OPENS_S                               # how long a page may be gone, or come
from tests.usecases.apart_rig import A, B, ApartRig, Window, card, do, entry_of  # the rig
from tests.usecases.held_app_rig import HeldApp                              # a CLI whose terminals the app keeps
from tests.usecases.rig import entry                                         # a listed session
from tests.usecases.test_hide import drawn, sid, stops                       # the list; a conversation; each stop

SID = sid(A)                                                                 # A's conversation
WORKS = entry(A, state="working", status="busy")              # A at work


def held_stop(rig) -> asyncio.Event:
    """Every stop waits until the event is set."""
    gate, stop = asyncio.Event(), rig.cli.stop                               # the fake's own

    async def held(session, cwd):
        """As ever, once let go."""
        await gate.wait()
        return await stop(session, cwd)
    rig.cli.stop = held                                                      # this rig's `claude` only
    return gate


async def out(rig) -> Window:
    """A in its own window, its page there."""
    await do(rig, "out", session=A)
    window = Window(rig, A)
    await rig.clock.advance(1)
    return window


def test_a_window_its_person_closes_puts_its_session_in_the_history_and_it_starts_again_from_there(tmp_path):
    # Catches: a session given back to the list, or left running with nobody to see it; a restore that starts another
    # conversation, or opens in a window of its own.
    async def test():
        rig = await ApartRig(tmp_path, [WORKS, entry(B)]).begin()
        window = await out(rig)
        rig.parent.put_away(A), rig.parent.put_away(A), rig.parent.put_away("nobody")  # said twice, and a stray word
        await window.shut()
        await rig.settle()
        await rig.clock.advance(1)
        assert len(stops(rig)) == 1 and drawn(rig) == [B]                      # stopped once, as Hide stops it
        assert entry_of(rig, A) is None and rig.parent.apart == [] and rig.hub.view.selected == B
        past, = await do(rig, "history")
        assert past["session_id"] == SID                                     # its conversation
        await do(rig, "restore", session_id=SID)
        await rig.settle()
        assert A in drawn(rig) and rig.hub.view.selected == A               # in the list, in the main window
        assert rig.parent.apart == [] and card(rig) != "apart" and await do(rig, "history") == []
    asyncio.run(test())


def test_while_it_is_being_stopped_no_window_is_asked_for_and_no_wait_gives_it_back(tmp_path):
    # Catches: a new window opened for a session that ends (another one renamed meanwhile); ten seconds without a page
    # that attach it in the main window in the middle of its stop.
    async def test():
        rig = await ApartRig(tmp_path, [WORKS, entry(B)]).begin()
        window = await out(rig)
        gate = held_stop(rig)
        rig.parent.put_away(A)
        await rig.settle()
        await window.shut()
        assert rig.parent.apart == [] and entry_of(rig, A)                   # no window for it, and still out
        await do(rig, "out", session=B)
        assert [one["id"] for one in rig.parent.apart] == [B]                # another one goes out: that one alone
        Window(rig, B)
        await rig.clock.advance(1)
        opened = len(rig.ptys)
        await rig.clock.advance(GONE_S * 2)
        await rig.settle()
        assert entry_of(rig, A) and len(rig.ptys) == opened                  # attached nowhere
        gate.set()
        for _ in range(3):                                                   # the stop, its reads, what they lead to
            await rig.settle()
            await rig.clock.advance(1)
        assert drawn(rig) == [B] and entry_of(rig, A) is None
        assert [one["id"] for one in rig.parent.apart] == [B]                # the other one stays out
    asyncio.run(test())


def test_one_closed_before_its_page_came_is_hidden_too_and_not_given_back_meanwhile(tmp_path):
    # Catches: the wait for a new window's page that ends in the middle of the stop.
    async def test():
        rig = await ApartRig(tmp_path, [WORKS, entry(B)]).begin()
        await do(rig, "out", session=A)
        gate = held_stop(rig)
        rig.parent.put_away(A)
        await rig.settle()
        await rig.clock.advance(OPENS_S * 2)
        await rig.settle()
        assert entry_of(rig, A)                                              # its wait is over: nothing came of it
        gate.set()
        for _ in range(3):                                                   # the stop, its reads, what they lead to
            await rig.settle()
            await rig.clock.advance(1)
        assert drawn(rig) == [B] and entry_of(rig, A) is None
    asyncio.run(test())


def test_one_that_cannot_be_stopped_is_in_the_list_again_running(tmp_path):
    # Catches: a session that runs on hidden, or that is out with no window, when its CLI refuses the stop.
    async def test():
        for outcome in ((1, "", "no such job"), CliError("no program", CliResult(CommandLine(("claude",), "/"), 127, "", "none"))):
            rig = await ApartRig(tmp_path, [WORKS, entry(B)]).begin()
            window = await out(rig)
            rig.cli.outcomes["stop"], gate = outcome, held_stop(rig)
            rig.parent.put_away(A)
            await window.shut()
            await rig.settle()
            if isinstance(outcome, CliError):                                # and once with the list read meanwhile
                await rig.sessions.poll_once()
            gate.set()
            for _ in range(3):                                               # the stop, its reads, what they lead to
                await rig.settle()
                await rig.clock.advance(1)
            assert A in drawn(rig) and entry_of(rig, A) is None and rig.parent.apart == []
            assert rig.pty.opened.argv[-1] == A and not rig.pty.closed       # selected: in the main window
            assert await do(rig, "history") == []
    asyncio.run(test())


def test_one_that_hide_refuses_is_in_the_list_again_at_once(tmp_path):
    # Catches: a session out with no window for ever, because nothing was marked and no read of the list says so.
    async def test():
        rig = await ApartRig(tmp_path, [entry(A, sessionId=None), entry(B)]).begin()  # no conversation to keep
        window = await out(rig)
        rig.parent.put_away(A)
        await window.shut()
        await rig.settle()
        await rig.clock.advance(1)
        assert entry_of(rig, A) is None and rig.parent.apart == [] and stops(rig) == []
        assert rig.pty.opened.argv[-1] == A and not rig.pty.closed           # in the main window
    asyncio.run(test())


def test_a_terminal_that_the_app_keeps_goes_to_the_history_and_starts_again_with_its_conversation(tmp_path):
    # Catches: a program of another CLI that runs on for a window that is gone, or one that starts a new conversation.
    async def test():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key = await app.started()
        own, first = app.its(key).raw["id"], app.terminals[-1]
        await app.do("out", session=key)
        window = Window(app, key)
        await app.passes(1.5)
        app.parent.put_away(key)
        await window.shut()
        await app.until(lambda: first.hung_up and not app.rows(), 0.05)
        assert first.hung_up and app.rows() == [] and app.parent.apart == []                      # ended, as Hide ends it
        past, = await app.do("history")
        await app.do("restore", session_id=past["session_id"])
        await app.until(lambda: app.pane()["kind"] == "attach", step=0.1)
        assert app.terminals[-1].opened.argv[1:] == ("--session", own)       # its own conversation
        assert app.pane()["session"] == key and app.parent.apart == []       # in the main window
        await app.end()
    asyncio.run(test())


def test_with_two_out_the_app_that_ends_hides_none(tmp_path):
    # Catches: a session put in the history because the whole app closed.
    async def test():
        rig = await ApartRig(tmp_path, [WORKS, entry(B)]).begin()
        for key in (A, B):
            await do(rig, "out", session=key)
            Window(rig, key)
        await rig.clock.advance(1)
        await serving.stop(rig.backend)
        assert stops(rig) == []
        after = await ApartRig(tmp_path, [WORKS, entry(B)], record=rig.adapters.record).begin()  # the next start
        await after.sessions.load_record()
        await after.sessions.poll_once()
        assert sorted(drawn(after)) == [A, B] and await do(after, "history") == [] and after.parent.apart == []
    asyncio.run(test())
