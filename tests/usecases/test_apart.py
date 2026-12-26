"""A session shown in a window of its own and back (`usecases/apart`), in the real wiring over the fakes: one place at a
time, nothing lost, nothing that reaches another session, and never one stranded when its window is gone."""
import asyncio                                                               # the app is one loop

from ade import serving                                                      # the backend's end
from ade.usecases.apart import GONE_S, NO_WINDOW, NOT_OUT, OPENS_S           # how long a page may be gone; the words
from ade.usecases.commands.table import PAGE_CALLER                          # the person at the window
from tests.usecases.apart_rig import A, B, ApartRig, Window, card, do, entry_of, one_page_each, refused  # the rig
from tests.usecases.held_app_rig import HeldApp, got                         # a CLI whose terminals the app keeps
from tests.usecases.rig import Rig, entry, interactive              # the real wiring over the fakes

WAITS = {"status": "waiting", "waitingFor": "permission prompt"}             # an approval is open


def test_ten_times_out_and_back_a_session_at_work_is_in_one_place_and_keeps_every_key(tmp_path):
    # Catches: a second attach opened before the first closed; a key typed in one window written to the other's pane.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        for turn in range(10):
            await do(rig, "out", session=A)
            assert card(rig) == "apart" and rig.parent.apart == [{"id": A, "title": rig.row(A).name}]
            window = Window(rig, A)
            await rig.clock.advance(1)
            pty = rig.pty                                                    # its own window's
            assert pty.opened.argv[-1] == A and (pty.opened.cols, pty.opened.rows) == (90, 30)
            pty.emit(f"there {turn} ".encode())
            window.types(f"own{turn} ".encode())
            rig.terminal.send_input(rig.page, b"NEVER")                      # the main window's page: nothing there
            assert window.got().endswith(f"there {turn} ".encode()) and f"there {turn} ".encode() not in rig.sink.out
            await do(rig, "back", session=A)
            assert rig.parent.apart == [] and pty.closed and entry_of(rig, A) is None
            window.types(b"NEVER")                                           # its page is still there for a moment
            await rig.clock.advance(1)
            rig.terminal.report(rig.page, "input", True)
            rig.terminal.send_input(rig.page, f"main{turn} ".encode())
            assert card(rig) in (None, "attaching") and rig.pty is not pty and rig.pty.opened.argv[-1] == A
            await window.shut()
        assert b"".join(rig.fed()) == b"".join(f"own{n} main{n} ".encode() for n in range(10))
    asyncio.run(test())


def test_ten_times_out_and_back_a_terminal_that_the_app_keeps_runs_on(tmp_path, monkeypatch):
    # Catches: a held program closed or shown in two panes when it changes window; a key or a byte lost on the way.
    one_page_each(monkeypatch)
    async def test():
        app = await HeldApp(tmp_path).begin()
        page, sink = app.join()
        key = await app.started()
        program = app.terminals[-1]
        app.terminal.report(page, "input", True)
        for turn in range(10):
            await app.do("out", session=key)
            assert app.pane()["card"]["kind"] == "apart"
            window = Window(app, key)
            await app.passes(15)                                             # it draws nothing: nor is it asked any more
            seen = len(got(sink))
            program.emit(f"there {turn} ".encode())
            window.types(f"own{turn} ".encode())
            app.terminal.send_input(page, b"NEVER")
            assert window.got().endswith(f"there {turn} ".encode()) and len(got(sink)) == seen
            assert program.sizes[-1] == (90, 30)                             # it has that window's size
            await app.do("back", session=key)
            await app.passes(1.5)
            app.terminal.send_input(page, f"main{turn} ".encode())
            program.emit(b"here ")
            assert got(sink).endswith(b"here ") and not window.got().endswith(b"here ")
            await window.shut()
        typed = b"".join(data for data in program.fed if data.startswith((b"own", b"main", b"NEVER")))
        assert typed == b"".join(f"own{n} main{n} ".encode() for n in range(10)) and not program.closed
        await app.end()
    asyncio.run(test())


def test_the_main_window_goes_on_with_the_others_and_never_takes_it_back_by_itself(tmp_path):
    # Catches: a click, ↵ or a read of the list that attaches a session in the main window while it is out; a `back`
    # that moves what the person looks at.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        Window(rig, A)
        await rig.clock.advance(1)
        opened = len(rig.ptys)
        for more in ({"open": True}, {"now": True}, {}):                     # ↵, a click, an arrow
            await do(rig, "select", session=A, **more)
            await rig.clock.advance(1)
            await rig.sessions.poll_once()
            assert card(rig) == "apart" and len(rig.ptys) == opened
        await do(rig, "select", session=B, open=True)
        assert rig.pty.opened.argv[-1] == B and not rig.ptys[-2].closed      # both run on
        await do(rig, "back", session=A)
        assert rig.hub.view.selected == B and rig.ptys[-2].closed and not rig.pty.closed  # B stays where it was
        await do(rig, "select", session=A, open=True)
        assert rig.pty.opened.argv[-1] == A                                  # attached as any other
    asyncio.run(test())


def test_a_drop_on_a_window_whose_session_waits_is_refused_whatever_is_selected(tmp_path):
    # Catches: the rule «not while it waits» asked of the selected session, and a path typed as an answer.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        window = Window(rig, A)
        await rig.clock.advance(1)
        rig.pty.emit(b"its screen")                                          # attached, and drawn
        await do(rig, "select", session=B, open=True)
        rig.pty.emit(b"its screen")
        view, fed = rig.hub.view, rig.fed()
        assert await do(rig, "dropped", paths=["/tmp/x y"], session=A) == {"texts": ["'/tmp/x y' "]}
        rig.cli.entries = [entry(A, state="blocked", **WAITS), entry(B)]
        why = await refused(rig, "dropped", paths=["/tmp/x"], session=A)
        assert "answer it first" in why and rig.fed() == fed and rig.hub.view == view   # nothing typed, nothing moved
        assert (await do(rig, "dropped", paths=["/tmp/x"]))["texts"] == ["'/tmp/x' "]  # the selected one does not wait
        rig.cli.entries = [entry(A), entry(B, state="blocked", **WAITS)]
        assert await do(rig, "dropped", paths=["/tmp/x"], session=A) == {"texts": ["'/tmp/x' "]}  # and the other way
        assert NOT_OUT in await refused(rig, "dropped", paths=["/tmp/x"], session=B)  # it is in the main window
    asyncio.run(test())


def test_a_page_that_is_gone_for_a_moment_finds_its_session_and_one_that_stays_away_gives_it_back(tmp_path):
    # Catches: a reload that loses the window; a window that died and holds its session for ever.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        window = Window(rig, A)
        await rig.clock.advance(1)
        await window.shut()
        await rig.clock.advance(GONE_S / 2)
        assert entry_of(rig, A) and rig.parent.apart                         # five seconds: still out
        window = Window(rig, A)
        await rig.clock.advance(1)
        await rig.clock.advance(GONE_S * 2)
        assert entry_of(rig, A)["terminal"]["alive"]                         # attached there; no old wait ends it
        await window.shut()
        await rig.clock.advance(GONE_S * 1.5)
        await rig.settle()
        await rig.clock.advance(1)
        assert entry_of(rig, A) is None and rig.parent.apart == [] and rig.pty.opened.argv[-1] == A
        assert not rig.pty.closed and card(rig) in (None, "attaching")       # in the main window
    asyncio.run(test())


def test_a_window_that_closed_or_never_came_gives_its_session_back(tmp_path):
    # Catches: a window killed, or whose page never loads, with its session nowhere.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        window = Window(rig, A)
        await rig.clock.advance(1)
        rig.parent.shut(A), rig.parent.shut(A), rig.parent.shut("nobody")    # said twice, and a stray word
        await rig.settle()
        await rig.clock.advance(1)
        assert entry_of(rig, A) is None and rig.pty.opened.argv[-1] == A and not rig.pty.closed
        await window.shut()
        await do(rig, "out", session=A)                                      # out again: the old window is not this one
        await rig.clock.advance(OPENS_S - 1)
        assert entry_of(rig, A)
        await rig.clock.advance(2)
        await rig.settle()
        await rig.clock.advance(1)
        assert entry_of(rig, A) is None and rig.pty.opened.argv[-1] == A and rig.parent.apart == []
    asyncio.run(test())


def test_one_that_is_stopped_hidden_or_forgotten_while_out_is_out_no_longer(tmp_path):
    # Catches: a window left open over a session that is not there; the main pane still saying that it is out.
    async def test():
        for left in ([entry(A, pid=None), entry(B)], [entry(B)]):            # stopped; gone from the list
            rig = await ApartRig(tmp_path).begin()
            await do(rig, "out", session=A)
            Window(rig, A)
            await rig.clock.advance(1)
            rig.cli.entries = left
            await rig.sessions.poll_once()
            await rig.sessions.poll_once()
            assert entry_of(rig, A) is None and rig.parent.apart == [] and card(rig) != "apart"
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        Window(rig, A)
        await rig.clock.advance(1)
        await do(rig, "hide", session=A)
        await rig.sessions.poll_once()
        assert rig.parent.apart == [] and rig.hub.view.selected == B         # as any hidden row
    asyncio.run(test())


def test_a_list_that_cannot_be_read_and_a_restart_leave_it_out(tmp_path):
    # Catches: every window closed by one failed read; a restart that throws a session back into the main window.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        Window(rig, A)
        await rig.clock.advance(1)
        listed, rig.cli.entries = rig.cli.entries, [{"made-up": 1}]          # misshapen
        await rig.sessions.poll_once()
        assert entry_of(rig, A)
        rig.cli.entries = [entry(A, pid=None), entry(B)]                     # its old process is gone
        await rig.sessions.poll_once()
        rig.cli.entries = [entry(A, pid=4343), entry(B)]                     # its new one
        await rig.sessions.poll_once()
        await rig.clock.advance(1)
        assert entry_of(rig, A)["terminal"]["alive"] and rig.pty.opened.argv[-1] == A and listed
    asyncio.run(test())


def test_one_that_is_woken_under_another_id_keeps_its_window(tmp_path):
    # Catches: a window that closes, or stays over a dead id, when its conversation goes on under another one.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        Window(rig, A)
        await rig.clock.advance(1)
        rig.cli.entries = [entry("0000000c", sessionId=rig.row(A).session_id), entry(B)]
        await rig.sessions.poll_once()
        await rig.clock.advance(1)
        assert entry_of(rig, A) is None and entry_of(rig, "0000000c")["id"] == A  # the same window
        assert rig.pty.opened.argv[-1] == "0000000c" and rig.apart.is_out("0000000c") and not rig.apart.is_out(A)
        assert rig.parent.apart[0]["id"] == A                                # the shell keeps it open
        await do(rig, "back", session="0000000c")
        assert rig.parent.apart == []
    asyncio.run(test())


def test_two_out_have_two_sizes_and_each_its_own_keys(tmp_path):
    # Catches: a second window that takes the first one's size, its output or its keys.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A), await do(rig, "out", session=B)
        first, second = Window(rig, A, (90, 30)), Window(rig, B, (150, 50), front=False)
        await rig.clock.advance(1)
        by = {pty.opened.argv[-1]: pty for pty in rig.ptys if not pty.closed}
        assert {key: (pty.opened.cols, pty.opened.rows) for key, pty in by.items()} == {A: (90, 30), B: (150, 50)}
        first.types(b"one"), second.types(b"two"), by[A].emit(b"ONE"), by[B].emit(b"TWO")
        assert (by[A].fed, by[B].fed, first.got(), second.got()) == ([b"one"], [b"two"], b"ONE", b"TWO")
        assert [(one["key"], one["front"]) for one in rig.hub.state()["apart"]] == [(A, True), (B, False)]
        await serving.stop(rig.backend)                                      # the backend ends with two out
        assert all(pty.closed for pty in rig.ptys)
    asyncio.run(test())


def test_presses_that_cross_leave_every_session_in_one_place(tmp_path):
    # Catches: two presses at once, or a press and a window that dies, that attach twice or lose a session.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        for _ in range(5):
            await asyncio.gather(*(rig.table.call(name, {"session": key}, PAGE_CALLER) for key in (A, B)
                                   for name in ("out", "out", "back", "select", "out")), rig.sessions.poll_once())
            rig.parent.shut(B)
            await rig.settle()
            await rig.clock.advance(1)
            assert rig.apart.is_out(A) and not rig.apart.is_out(B)
            assert [one["id"] for one in rig.parent.apart] == [A]
            await do(rig, "back", session=A)
    asyncio.run(test())


def test_what_cannot_go_out_says_why_and_one_that_is_out_is_raised(tmp_path):
    # Catches: a window over a session that another terminal has; a second window for the same one.
    async def test():
        rig = ApartRig(tmp_path / "one", [entry(A), interactive()])
        elsewhere = "sid:00000000-0000-4000-8000-0000000000b1"               # that one's row
        await rig.begin()
        assert "apart" not in rig.hub.state()                                # nothing is said before the first
        assert "is open in another terminal" in await refused(rig, "out", session=elsewhere)
        assert NOT_OUT in await refused(rig, "back", session=A)
        await do(rig, "out", session=A), await do(rig, "out", session=A)
        assert rig.parent.raised == [A] and len(rig.parent.apart) == 1
        browser = Rig(tmp_path / "two", [entry(A)])                          # no shell made this
        await browser.sessions.poll_once()
        assert await refused(browser, "out", session=A) == NO_WINDOW
    asyncio.run(test())


def test_an_attach_that_ended_there_is_opened_there_again(tmp_path):
    # Catches: ↵ in the window, after the attach ended, that opens the session in the main one.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        Window(rig, A)
        await rig.clock.advance(1)
        rig.pty.end(1)
        assert entry_of(rig, A)["terminal"]["note_click"] == "open"
        await do(rig, "out", session=A, open=True)
        assert entry_of(rig, A)["terminal"]["alive"] and card(rig) == "apart" and rig.parent.raised == []
        assert (await do(rig, "redraw", session=A)) == {"redrawn": A} and rig.pty.sizes
    asyncio.run(test())


def test_a_name_that_changes_is_told_to_the_window(tmp_path):
    # Catches: a window that keeps the title its session had when it went out.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A)
        rig.cli.entries = [entry(A, name="another name"), entry(B)]
        await rig.sessions.poll_once()
        assert rig.parent.apart == [{"id": A, "title": "another name"}]
    asyncio.run(test())


def test_a_new_window_is_asked_for_at_the_size_given_and_one_half_of_a_size_is_none(tmp_path):
    # Catches: a window that opens at the usual size whatever the terminal's was, and a height with no width.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        await do(rig, "out", session=A, width=900, height=600)
        await do(rig, "out", session=B, width=900)
        first, second = rig.parent.apart
        assert (first["width"], first["height"]) == (900, 600) and "width" not in second and "height" not in second
    asyncio.run(test())
