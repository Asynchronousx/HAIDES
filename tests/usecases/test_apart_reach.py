"""What reaches a session shown in a window of its own, and what is known of it there: a look counts as anywhere, an
outside caller's keys go to its own pane, a link is read from its own folder, and an account that leaves takes
it back."""
import asyncio                                                               # the app is one loop

from ade.model.settings import SEEN_AFTER_S                                  # how long a look lasts
from tests.usecases.apart_rig import A, B, ApartRig, Window, do, entry_of, one_page_each, refused  # the rig
from tests.usecases.held_app_rig import HeldApp                              # a CLI whose terminals the app keeps
from tests.usecases.rig import entry                                         # a session in the list
from tests.usecases.test_seen import asks, shown, talk                       # a question at a turn's end; its row


async def out(rig, key: str = A, **more) -> Window:
    """`key` in a window of its own, whose page is there, its terminal drawn."""
    await do(rig, "out", session=key)
    window = Window(rig, key, **more)
    await rig.clock.advance(1)
    rig.pty.emit(b"its screen")
    return window


def test_a_question_looked_at_in_its_own_window_is_seen_and_one_behind_is_not(tmp_path):
    # Catches: a session that goes on calling for the person who is reading it in another window.
    async def test():
        rig = await ApartRig(tmp_path, [asks(A), asks(B)]).begin()
        talk(rig, A), talk(rig, B)
        window = await out(rig)
        await do(rig, "select", session=B, open=True)
        rig.terminal.report(rig.page, "on_screen", False)                    # something covers the main one
        for _ in range(3):
            await rig.sessions.poll_once()
            await rig.clock.advance(SEEN_AFTER_S + 0.1)
        assert not shown(rig, A)[1] and shown(rig, B)[1]                     # calm; still orange
        assert rig.backend.apart.looked() == {A}
        window.pane.report(window.page, "visible", False)                    # put away
        assert rig.backend.apart.looked() == frozenset()
    asyncio.run(test())


def test_a_turn_that_ends_in_front_there_is_not_called_ready_and_one_behind_is_until_it_is_looked_at(tmp_path):
    # Catches: a «ready» that nobody can clear while its session is out; one set under the person's eyes; none for a
    # window that stands behind, whose end of a turn the main window tells with a notice that says «ready».
    async def test():
        busy = dict(state="working", status="busy")
        rig = await ApartRig(tmp_path, [entry(A, **busy), entry(B)]).begin()
        window = await out(rig)
        words = lambda: next(row["words"] for row in rig.hub.state()["rows"] if row["key"] == A)
        window.pane.report(window.page, "front", True)                       # the person types there
        await rig.sessions.poll_once()
        rig.cli.entries = [entry(A), entry(B)]
        await rig.sessions.poll_once()
        assert words() != "ready"
        for gone in (("front",), ("front", "visible")):                      # behind another window; put away
            for what in gone:
                window.pane.report(window.page, what, False)
            for now in ([entry(A, **busy), entry(B)], [entry(A), entry(B)]):
                rig.cli.entries = now
                await rig.sessions.poll_once()
            assert words() == "ready", gone
            window.pane.report(window.page, "visible", True)
            window.pane.report(window.page, "front", True)                   # looked at: not at the next read
            assert words() != "ready", gone
    asyncio.run(test())


def test_the_list_is_read_at_the_quick_pace_while_any_window_is_visible(tmp_path):
    # Catches: a session's own window whose state lags because the main one is put away.
    async def test():
        rig = await ApartRig(tmp_path).begin()
        window, told = await out(rig), []
        rig.sessions.set_visible = told.append
        rig.terminal.report(rig.page, "visible", False)
        window.pane.report(window.page, "visible", False)
        window.pane.report(window.page, "visible", True)
        assert told == [True, False, True]
    asyncio.run(test())


def test_a_link_clicked_there_is_of_its_own_folder_and_its_file_opens_in_the_main_window(tmp_path):
    # Catches: a path read in the selected session's checkout; a file that opens where nobody looks; a click that is
    # refused and moves the main window all the same.
    async def test():
        rig = ApartRig(tmp_path, [entry(A, cwd="/home/user/project-1"), entry(B, cwd="/home/user/project-2")])
        rig.fs.add_file("/home/user/project-1/its.py", "a\n"), rig.fs.add_file("/home/user/project-2/other.py", "b\n")
        await rig.begin()
        await out(rig)
        await do(rig, "select", session=B, open=True)
        assert (await do(rig, "link", text="its.py", session=A))["target"] == "its.py"
        assert await do(rig, "link", text="its.py") is None                  # the selected one has no such file
        assert "other.py" in await refused(rig, "open-link", text="other.py", session=A)
        assert (await do(rig, "open-link", text="http://127.0.0.1/x", session=A))["opened"] == "browser"
        assert rig.hub.view.selected == B and rig.parent.raised == []        # nothing moved so far
        assert (await do(rig, "open-link", text="its.py:1", session=A))["opened"] == "file"
        assert (rig.hub.view.selected, rig.hub.view.file) == (A, "its.py") and rig.parent.raised == [""]
        assert entry_of(rig, A)["terminal"]["alive"]                         # and it is still out
    asyncio.run(test())


def test_a_terminal_that_the_app_keeps_waits_at_a_question_there_and_takes_no_drop(tmp_path, monkeypatch):
    # Catches: a dropped path typed as an answer, in a CLI whose program says itself that it waits.
    one_page_each(monkeypatch)
    async def test():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key, other = await app.started(), await app.started(prompt="another one")
        first = app.terminals[0]
        await app.do("out", session=key)
        window = Window(app, key)
        await app.passes(2)
        first.emit(b"its screen")
        assert app.hub.view.selected == other
        first.emit(b"\x1b]7501;state=blocked:kind=permission\x07")
        await app.passes(4)
        fed = [list(one.fed) for one in app.terminals]
        assert "answer it first" in await refused(app, "dropped", paths=["/tmp/x"], session=key)
        assert [one.fed for one in app.terminals] == fed and app.hub.view.selected == other
        window.types(b"y")                                                   # the person answers it there
        assert first.fed[-1] == b"y" and b"y" not in app.terminals[1].fed
        first.emit(b"\x1b]7501;state=idle\x07")                              # it takes the answer, and is done
        await app.passes(4)
        await app.ends("stop", session=key)                                  # and stops it
        await app.passes(4)
        assert app.parent.apart == [] and entry_of(app, key) is None
        await app.end()
    asyncio.run(test())


def test_an_account_that_leaves_takes_its_sessions_back_first(tmp_path):
    # Catches: a window whose session's account is gone, with a pane nobody can close.
    async def test():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key = await app.started()
        await app.do("out", session=key)
        Window(app, key)
        await app.passes(2)
        await app.backend.apart.let_go("another")
        assert entry_of(app, key)                                            # not of that account
        await app.backend.accounts._let_go("madeup")                         # what `account-forget` waits for
        assert app.parent.apart == [] and app.hub.view.selected is None and not app.terminals[0].closed
        await app.end()
    asyncio.run(test())
