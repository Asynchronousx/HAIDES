"""What goes wrong with a program in a terminal that outlives its page, tried on a made-up coding CLI in a real terminal
(`tests/usecases/held_rig`): the ways in which other tools lose a session, its state or its screen. The order of each
step is in `tests/usecases/test_held_view.py`.
"""
import asyncio                                                               # a moment for what must not happen
import os                                                                    # the end of an app nobody asked
import signal                                                                # the one that asks nobody
import sys                                                                   # an app in a process of its own

from tests.contract.standins import gone                                     # a process that ended
from tests.usecases.held_rig import Page, held, until                        # the program, the page
from tests.usecases.source_rig import App                                    # an app that starts it as a described CLI

ANOTHER_APP = """
import asyncio, sys
from pathlib import Path
from tests.usecases.held_rig import MadeUp
from tests.usecases.source_rig import App

async def run():
    app = App(MadeUp.at(Path(sys.argv[1])))
    row = await app.start("permission")
    await app.when(row.key, lambda one: one.state == "blocked")
    await asyncio.sleep(1)
    print(row.key, flush=True)
    await asyncio.sleep(60)
asyncio.run(run())
"""


def test_with_no_page_a_program_is_answered_and_speaks():
    """No page has ever shown it: it gets both answers, the status first, before it stops waiting, and says its state.
    Nothing is typed into it."""
    # Catches: a program that waits for a terminal nobody plays, and one that never says what it does.
    async def test(made):
        view = await made.view()
        assert made.wrote("answers") == [["status", "device"]] and made.wrote("rest") == [""]
        assert view.said.state == "idle" and made.wrote("typed") == []       # it speaks only if the status came first
    held(test)


def test_a_program_tells_how_it_comes_back():
    """After its first turn it reports its line, signed with the token this terminal gave it."""
    # Catches: a token that never reaches the program, or not the one its reports are held against.
    async def test(made):
        view = await made.view("--tells", "--session", "s1", "--prompt=hello")
        await until(lambda: view.resumes.kept)
        assert view.resumes.kept[-1].argv == (str(made.program), "--tells", "--session", "s1")
        assert view.resumes.kept[-1].cwd == str(made.work) and view.said.state == "done"
    held(test)


def test_a_command_of_a_program_says_nothing_for_it():
    """A command that the program runs has the terminal's token, and signs a report of another session with it: nothing
    changes. The same program behind a small script is believed: its report is not the script's, and yet its own."""
    # Catches: a row that goes over to a session opened by a command; one that cannot be opened again because its CLI
    # was installed as a script.
    async def test(made):
        for script in (False, True):
            if script:
                made.by_a_script()
            view = await made.view("--tells", "--session", "s1", "--prompt=hello")
            await until(lambda: view.resumes.kept)
            assert (view.resumes.kept[0].pid == view.pid) is not script
            view.feed_pty(b"runs s9\r")
            await until(lambda: len(made.wrote("reported")) == 1 + script)
            await asyncio.sleep(0.2)                                         # what it wrote is read by now
            assert [one.argv[-1] for one in view.resumes.kept] == ["s1"]
        silent = await made.view("--session", "s2")                          # it never says how it comes back
        silent.feed_pty(b"runs s9\r")
        await until(lambda: len(made.wrote("reported")) == 3)
        await asyncio.sleep(0.2)
        assert silent.resumes.kept == ()
    held(test)


def test_pages_that_come_and_go_while_it_asks_type_nothing():
    """A page comes, goes and comes again while the program still waits for its answers: it gets each once, and its line
    is empty. Later it waits for a yes, and pages come again: no choice is made."""
    # Catches: a second or a late answer, taken for keys: text in its line, or a yes nobody gave.
    async def test(made):
        opening = asyncio.ensure_future(made.view("--session", "s1"))        # it asks as soon as it runs
        await until(lambda: made.views and made.views[0].alive and made.views[0].pid)
        view = made.views[0]
        for size in ((120, 40), (100, 30), (100, 30)):                       # three pages in its first moments
            Page(view).come(*size)
            await asyncio.sleep(0.03)
            await view.close()
        await opening
        assert made.wrote("answers") == [["status", "device"]] and made.wrote("typed") == []
        view.feed_pty(b"permission\r")                                       # now it needs a yes
        await until(lambda: view.said.state == "blocked")
        for _ in range(3):                                                   # and pages come and go
            Page(view).come(100, 30)
            await asyncio.sleep(0.1)
            await view.close()
        assert made.wrote("answered") == [] and view.said.state == "blocked"  # still waiting
    held(test)


def test_what_is_pasted_into_a_page_that_came_back_is_one_text():
    """Three lines pasted once the page is back are one text in its line, and nothing is sent. The mouse and the other
    screen are on again, and no frame is left open."""
    # Catches: three prompts sent instead of one text written; a page that stands still because of an old open frame.
    async def test(made):
        view = await made.view()
        Page(view).come(120, 40)                                             # one page
        await view.close()
        page = Page(view).come(120, 40)                                      # another, after it
        await until(lambda: b"madeup 120x40" in page.got)                    # drawn
        assert page.on(1049) and page.on(1003) and page.on(1006) and page.on(2004) and not page.on(2026)
        page.paste("one\ntwo\nthree")
        await until(lambda: made.wrote("typed"))
        await asyncio.sleep(0.1)                                             # a line that was sent would be noted now
        assert made.wrote("sent") == [] and view.unsent                      # one text, and the app knows it waits
        view.feed_pty(b"\r")
        await until(lambda: made.wrote("sent"))
        assert made.wrote("sent") == ["one⏎two⏎three"] and not view.unsent
    held(test)


def test_a_page_of_the_same_size_is_drawn_and_a_hidden_one_changes_no_size():
    """A page that comes back at the size the program has gets the whole screen. One whose box is not laid out yet gets
    it at the size the program has, and the right one as soon as it is known."""
    # Catches: an empty page over a program that sees no change; a program drawn for a window of nought.
    async def test(made):
        view = await made.view()
        first = Page(view).come(120, 40)
        await until(lambda: b"madeup 120x40" in first.got)                   # it never drew twice at one size by itself
        await view.close()
        hidden = Page(view).come(0, 0)
        await until(lambda: b"madeup 120x40" in hidden.got)                  # whole, at the size of before
        view.resize(90, 25)                                                  # its box is there now
        await until(lambda: b"madeup 90x25" in hidden.got)
        assert [0, 0] not in made.wrote("size") and view.size == (90, 25)
    held(test)


def test_it_works_on_and_is_heard_with_no_page():
    """The page goes while the program works: it ends its turn, the app hears it, and the next page finds it so."""
    # Catches: a program that stands still because nobody reads it, a turn that ended unseen.
    async def test(made):
        view = await made.view()
        page = Page(view).come(120, 40)
        view.feed_pty(b"work 0.3\r")
        await until(lambda: view.said.state == "working")
        await view.close()                                                   # the person looks at something else
        await until(lambda: view.said.state == "done")                       # heard with no page
        assert b"state done" not in page.got                                 # nothing went to the page that left
        again = Page(view).come(120, 40)
        await until(lambda: b"state done" in again.got and b"worked" in again.got)
    held(test)


def test_a_view_that_is_hung_up_ends_nothing_else():
    """The view of a session goes away: its server, the session in it and the program the session has started go on, and
    another view finds the session as it was."""
    # Catches: a development server, or an answer still being written, ended with the window that showed it.
    async def test(made):
        made.server("start")
        view = await made.view("--session", "s1")
        view.feed_pty(b"bg\r")                                               # the session starts a program that runs on
        await until(lambda: made.wrote("background"))
        view.feed_pty(b"permission\r")                                       # and then waits for a person
        await until(lambda: view.said.state == "blocked")
        pid = view.pid
        await view.hang_up()
        assert gone(pid) and not view.alive                                  # the view is gone
        assert "running" in made.server("status") and not gone(made.wrote("background")[0])  # and nothing else
        other = await made.view("--session", "s1")
        await until(lambda: other.said.state == "blocked")                   # it still waits
        other.feed_pty(b"y")
        await until(lambda: other.said.state == "done")                      # and goes on
    held(test)


def test_an_app_that_is_killed_takes_no_session_with_it():
    """The app and all it runs are ended at once while a session waits for a yes. The next app has the row, the session
    still waits, and the yes counts."""
    # Catches: a server that is a child of the app, or in its group; a session known only to an app that ends in order.
    async def test(made):
        app = await asyncio.create_subprocess_exec(sys.executable, "-c", ANOTHER_APP, str(made.folder),
                                                   stdout=asyncio.subprocess.PIPE, start_new_session=True)
        key = (await asyncio.wait_for(app.stdout.readline(), 20)).decode().strip()
        os.killpg(app.pid, signal.SIGKILL)                                   # this test's own process, and its group
        await app.wait()
        assert "running" in made.server("status")
        second = App(made)
        await second.source.load()
        row = await second.row(key)
        assert (row.state, row.waiting_for, row.pid) == ("blocked", "permission prompt", None) and row.said_at
        view = await second.source.view(row)
        await until(lambda: view.said is not None)
        assert (view.said.state, view.said.kind) == ("blocked", "permission")
        view.feed_pty(b"y")
        await second.when(key, lambda one: one.state == "done")
        assert made.wrote("answered") == ["y"] and len(await second.rows()) == 1
        await second.quit()
    held(test)


def test_a_server_that_cannot_run_is_said_before_the_window_closes(tmp_path):
    """The folder of an account has a name too long for the server's socket. The CLI opens its session all the same and
    says nothing; its row says that it ends with the window."""
    # Catches: a session that is lost with the window, because its CLI had quietly done without its server.
    async def test(made):
        app = App(made)
        row = await app.start("work 5")
        assert row.ends_with_window and [one.key for one in app.source.losing()] == [row.key]
        assert made.wrote("alone") == [True]                                 # so it is: nothing else holds it
        await app.quit()
    held(test, home=tmp_path / ("a long name " * 9))


def test_a_server_that_was_stopped_is_started_for_the_next_session():
    """Stopped by a person, or with the PC: the next session opened has one again, and does not end with the window."""
    # Catches: «it runs», remembered from an hour ago.
    async def test(made):
        app = App(made)
        first = await app.start("first thing")
        await app.when(first.key, lambda one: one.state == "done")
        made.server("stop")
        await until(lambda: app.view(first.key) is None)                     # its view has gone with the server
        assert (await app.row(first.key)).state == "done"
        app.source._server._ran = None                                       # some seconds later
        second = await app.start("second thing")
        assert not second.ends_with_window and "running" in made.server("status") and made.wrote("alone") == []
        await app.quit()
    held(test)


def test_nothing_of_this_app_lives_on_in_a_server():
    """The server and the views start with the person's own variables: none of the package the app runs from, none of
    the session it was started from, no word meant for the app alone."""
    # Catches: a server that runs for days with the libraries of an app that is gone, or as part of another session.
    async def test(made):
        app = App(made, APPIMAGE="/tmp/x.AppImage", APPDIR="/tmp/.mount", MADEUP_SESSION="of its parent",
                  ADE_SHELL_BACKEND="1", OSC7577_TOKEN="of another terminal", OPENAI_API_KEY="the person's own")
        await app.start("first thing")
        started = [set(names) for names in made.wrote("names")]
        assert len(started) == 2 and all("OPENAI_API_KEY" in names for names in started)  # the server, then a view
        assert not any(names & {"APPIMAGE", "APPDIR", "MADEUP_SESSION", "ADE_SHELL_BACKEND"} for names in started)
        assert ["OSC7577_TOKEN" in names for names in started] == [False, True]  # and the view has one of its own
        await app.quit()
    held(test)
