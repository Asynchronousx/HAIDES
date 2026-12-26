"""A described CLI as a source, with a program that runs: a session from its start to the next start of the app, once
for each way a CLI tells what it calls a session (`usecases/held_source`, `held_finder`, `held_server`).
"""
import asyncio                                                               # two starts at once
import os                                                                    # whether a command lives
import time                                                                  # how long a rest was

import pytest                                                                # each way of telling an id

from ade.adapters import pty_bridge                                          # how long a stop waits for an end
from ade.usecases import held_finder, held_server, held_stop                 # their waits, shorter here
from tests.usecases.held_rig import held, until                              # a program of its own; a wait
from tests.usecases.source_rig import KEYS, App, each_way                    # one run of the app; all the ways


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """What is waited for comes sooner than with a real CLI."""
    monkeypatch.setattr(held_finder, "WAITS_S", (0.0, 0.05, 0.05, 0.1, 0.2))  # between two looks at a list
    monkeypatch.setattr(held_server, "BETWEEN_S", 0.02)                      # between two questions to a server
    for name, seconds in (("PRESS_S", 0.05), ("STANDS_S", 0.1), ("TAKES_S", 0.1), ("SENT_S", 0.05), ("DONE_S", 0.1)):
        monkeypatch.setattr(held_stop, name, seconds)                        # between two keys, and after them


def test_a_session_comes_back_after_a_restart():
    """Started with a prompt, seen to its end, left with the app and opened again: the same row, the same session."""
    # Catches: a session that is gone after a restart, or comes back as another one or under another key.
    async def test(made, way):
        first = App(made, way)
        row = await first.start("mend the bill")
        assert (row.kind, row.cwd, row.name, row.id) == ("background", str(made.work), "mend the bill", row.key)
        done = await first.when(row.key, lambda one: one.state == "done")
        assert done.pid and done.said_at == "" and not done.ends_with_window
        theirs = await first.known(row.key)
        await first.quit()

        second = App(made, way)
        await second.source.load()
        kept = await second.row(row.key)
        assert (kept.session_id, kept.name, kept.pid, kept.state) == (row.session_id, "mend the bill", None, "done")
        assert kept.said_at and second.view(row.key) is None                 # its last word, and when
        view = await second.source.view(kept)
        await until(lambda: view.said is not None)
        assert made.wrote("view")[-1] == theirs and view.said.state == "done"  # the server had it
        assert (await second.row(row.key)).said_at == "" and second.view(row.key) is view
        await second.quit()
    each_way(test)


def test_two_starts_at_once_do_not_swap_their_ids():
    """Two sessions started in the same moment, in one folder: each row goes by the id of its own."""
    # Catches: a click on one row that opens the other one's conversation.
    async def test(made, way):
        app = App(made, way)
        await app.source._server.up(str(made.program), made.variables(), str(made.folder))  # both find it running
        one, two = (app.source.start_line(line) for line in app.starts("first thing", "second thing"))
        ran = await asyncio.gather(app.source.run(one), app.source.run(two))
        assert [each.code for each in ran] == [0, 0]
        rows = {row.name: await app.known(row.key) for row in await app.rows()}
        assert rows == {title: id for id, _, title in made.listed()} and len(rows) == 2
        await app.quit()
    each_way(test)


def test_starts_at_one_moment_in_one_folder_all_open():
    """Four starts at once of a CLI whose windows of a folder open one file: each of them is there, and says what it
    does."""
    # Catches: a start that ends with «database is locked», because another one of the same folder was starting.
    async def test(made):
        app = App(made, MADEUP_SHARES="1")
        lines = [app.source.start_line(one) for one in app.starts("one", "two", "three", "four")]
        ran = await asyncio.gather(*(app.source.run(line) for line in lines))
        assert [(one.code, one.stderr) for one in ran] == [(0, "")] * 4
        assert len(await app.rows()) == 4 and all([row.pid for row in await app.rows()])
        await app.quit()
    held(test)


def test_two_sessions_nobody_can_tell_apart_stay_unknown():
    """Two started at once with the same words: the list says the same of both, so neither is given an id, and the app
    closes neither terminal by itself."""
    # Catches: a guess, that would open each other's conversation.
    async def test(made):
        app = App(made, "list")
        lines = [app.source.start_line(line) for line in app.starts("the same words", "the same words")]
        finder, both, asked = app.source._ids._finder, asyncio.Barrier(2), []
        look = finder._look

        async def together():
            """What is listed before each of the two is asked for before either runs, however busy the computer is."""
            asked.append(await look())
            if len(asked) <= 2:                                              # else the second is told from the first
                await both.wait()
            return asked[-1]
        finder._look = together
        await asyncio.gather(*(app.source.run(line) for line in lines))
        await app.looked()                                                   # every look there is
        rows = await app.rows()
        assert [row.raw["id"] for row in rows] == [None, None] and len({row.key for row in rows}) == 2
        assert not any(app.view(row.key).kept for row in rows)
        third = await app.start("other words")                               # and nothing is wrong with the next one
        assert await app.known(third.key) in {id for id, _, title in made.listed() if title == "other words"}
        await app.quit()
    held(test)


def test_a_row_follows_its_terminal_to_another_session():
    """A person goes on to a new session inside the terminal: from its first turn on the row goes by that one."""
    # Catches: a conversation that is lost, for the row still opens the one before it.
    async def test(made, way):
        app = App(made, way)
        row = await app.start("first thing")
        first = await app.known(row.key)
        app.view(row.key).feed_pty(b"new\r")
        await app.when(row.key, lambda one: one.state == "idle")             # it is there, with nothing in it
        app.view(row.key).feed_pty(b"work 0.2\r")
        await app.when(row.key, lambda one: one.raw["id"] != first)
        now = await app.known(row.key)
        assert [title for id, _, title in made.listed() if id == now] == ["work 0.2"]
        assert len(await app.rows()) == 1 and app.view(row.key).kept
        await app.quit()
    each_way(test)


def test_two_rows_never_go_by_one_session():
    """A person goes on, inside a terminal, to the session of another row: that one stays the other row's."""
    # Catches: two rows that open the same conversation, and one that nobody can open any more.
    async def test(made, way):
        app = App(made, way)
        one, two = await app.start("first thing"), await app.start("second thing")
        theirs = [await app.known(row.key) for row in (one, two)]
        for each in (one, two):                                              # else the first line of the second one
            await app.when(each.key, lambda row: row.state == "done")        # answers what waits below
        app.view(one.key).feed_pty(f"go {theirs[1]}\r".encode())
        app.view(one.key).feed_pty(b"permission\r")                          # it waits from then on, and says who it is
        await app.when(one.key, lambda row: row.state == "blocked")
        await app.looked()                                                   # a list is looked at more than once
        assert [await app.known(row.key) for row in (one, two)] == theirs
        await app.quit()
    each_way(test)


def test_a_session_picked_in_the_overview_becomes_a_row():
    """The CLI's own view is no row; the session picked in it is one from then on, by the id it has there."""
    # Catches: an empty row for a view that shows no session, or a session joined under no id.
    async def test(made, way):
        app = App(made, way)
        made.server("start")
        await made.view("--session", "00000001", "--prompt=started elsewhere")  # in another terminal
        seen = await app.source.overview(str(made.work))
        view = await app.source.view(seen)
        await until(lambda: view.said is not None)                           # it says that it rests, and nothing else
        assert await app.rows() == () and app.source.became(seen.key) is None and view.passing
        view.feed_pty(b"go 00000001\r")
        await until(lambda: view.said.state == "done")                       # it is there, at rest
        view.feed_pty(b"work 0.2\r")
        await until(lambda: app.source.became(seen.key))
        assert app.source.became(seen.key) == seen.key and not view.passing
        row = await app.when(seen.key, lambda one: one.state == "done")
        assert await app.known(seen.key) == "00000001" and view.kept and row.name == "started elsewhere"
        await app.quit()
    each_way(test)


def test_a_session_picked_that_is_in_the_list_already():
    """It stays the row it was; the view that found it is nobody's, and goes when no page shows it."""
    # Catches: one conversation in two rows.
    async def test(made, way):
        app = App(made, way)
        row = await app.start("first thing")
        seen = await app.source.overview(str(made.work))
        view = await app.source.view(seen)
        await until(lambda: view.said is not None)
        view.feed_pty(f"go {await app.known(row.key)}\r".encode())
        await until(lambda: view.said.state == "done")                       # it is there, at rest
        view.feed_pty(b"work 0.2\r")
        await until(lambda: app.source.became(seen.key))
        assert app.source.became(seen.key) == row.key and view.passing
        assert [one.key for one in await app.rows()] == [row.key]
        await app.quit()
    each_way(test)


def test_a_program_that_ends_by_itself():
    """Its row rests and opens again on the same session."""
    # Catches: a row that says «working» for ever, or a session that cannot be reached after its program was left.
    async def test(made, way):
        app = App(made, way)
        row = await app.start("first thing")
        theirs = await app.known(row.key)
        await app.when(row.key, lambda one: one.state == "done")             # its first turn is over
        app.view(row.key).feed_pty(b"idle\r")
        await app.when(row.key, lambda one: one.state == "idle")
        app.view(row.key).feed_pty(b"exit\r")
        await until(lambda: app.view(row.key) is None)
        gone = await app.row(row.key)
        assert (gone.state, gone.pid) == ("idle", None) and gone.said_at
        view = await app.source.view(gone)
        await until(lambda: view.said is not None)
        assert made.wrote("view")[-1] == theirs
        await app.quit()
    each_way(test)


def test_one_that_ends_before_its_id_is_known():
    """It had no prompt and no turn: its row says that it ended before it began, and is gone at the next start of the
    app."""
    # Catches: a row for ever that opens nothing, or that opens somebody else's session.
    async def test(made):
        app = App(made, "report")
        row = await app.start()                                              # no turn: nothing was told
        app.view(row.key).feed_pty(b"exit\r")
        gone = await app.when(row.key, lambda one: one.state == "stopped")
        assert gone.pid is None and gone.said_at == ""
        assert gone.unbegun == "ended before it began"
        await app.quit()
        second = App(made, "report")
        await second.source.load()
        assert await second.rows() == ()
    held(test)


def test_a_rest_between_two_steps_is_not_told():
    """A turn of two steps, at rest for a tenth of a second between them: the row says that it works, and then that it
    has ended."""
    # Catches: a person called for a turn that goes on.
    async def test(made):
        app = App(made)
        row = await app.start("first thing")
        view, words, read = app.view(row.key), [], []
        await app.when(row.key, lambda one: one.state == "done")
        app.source.on_change = lambda: words.append(view.said.state)
        view.on_output(lambda data: read.append((data, time.monotonic())) if b"]7501;state" in data else None)
        for _ in range(9):                                                   # a busy machine may draw a rest out
            words.clear(), read.clear()
            view.feed_pty(b"steps\r")
            await until(lambda: words and words[-1] == "done")
            rests = [at for data, at in read if b"=idle" in data]            # when it was read
            if not rests or next(at for data, at in read if b"=working" in data and at >= rests[0]) - rests[0] < 0.4:
                break                                                        # it was one that the row has to pass over
        assert words[-1] == "done" and set(words[:-1]) == {"working"}        # no rest told on the way, however often it
        await app.quit()                                                     # says that it works
    held(test)


def test_a_terminal_closed_at_work_leaves_the_work():
    """As the end of the app closes it. The row keeps its last word; opened again it says what happened meanwhile."""
    # Catches: a turn that dies with its terminal, or a row that goes on saying «working» of now.
    async def test(made, way):
        app = App(made, way)
        row = await app.start("first thing")
        await app.known(row.key)
        app.view(row.key).feed_pty(b"work 2\r")                              # longer than a busy computer needs here
        await app.when(row.key, lambda one: one.state == "working")
        await app.views.close(f"madeup/{row.key}")
        left = await app.row(row.key)
        assert (left.state, left.pid) == ("working", None) and left.said_at and app.view(row.key) is None
        await until(lambda: [state for _, state, _ in made.listed()] == ["done"])  # it ends with nobody looking
        view = await app.source.view(left)
        await until(lambda: view.said is not None)
        assert view.said.state == "done" and (await app.row(row.key)).said_at == ""
        await app.quit()
    each_way(test)


def test_a_stop_ends_the_work_and_closes_the_terminal(tmp_path):
    """A command that would make a file, an approval that waits, and a second line that was typed meanwhile: stopped,
    the command's program has ended and the file is never made, nothing was allowed, and the session rests in its
    server."""
    # Catches: a session that is «stopped» in the list and goes on writing files.
    async def test(made, way):
        for presses in ("1", "2"):
            app = App(made, way, keys=KEYS if presses == "1" else 'interrupt = ["\\u001b", "\\u001b"]\n',
                      MADEUP_PRESSES=presses)
            row, file = await app.start("first thing"), tmp_path / f"{way}{presses}"
            await app.known(row.key)
            for line, state in ((f"command 1 {file}", "working"), ("permission", "blocked")):
                view = await app.source.view(await app.row(row.key))
                await until(lambda: view.said is not None)
                view.feed_pty(line.encode() + b"\r")
                await app.when(row.key, lambda one: one.state == state)
                view.feed_pty(b"then work 9\r" if state == "working" else b"")
                result = await app.source.act("stop", await app.row(row.key))
                assert (result.code, result.stderr) == (0, ""), result
                left = await app.row(row.key)
                assert (left.state, left.pid, app.view(row.key)) == ("idle", None, None), left
            assert {state for id, state, _ in made.listed()} == {"idle"} and "allowed" not in str(made.facts())
            with pytest.raises(ProcessLookupError):
                os.kill(made.wrote("command")[-1], 0)
            await asyncio.sleep(1)                                           # as long as it would have taken
            assert not file.exists()
            await app.quit()
    each_way(test)


def test_a_command_that_outlives_its_turn_is_ended(tmp_path):
    """Its CLI ends the turn at the key and leaves the command running, as one of the real ones does: the CLI's own
    command ends it, typed in a new window of the session. What a person had typed and not sent goes nowhere."""
    # Catches: a file written after the stop; the person's words sent to a model by the app.
    async def test(made):
        app, file = App(made, keys=KEYS + 'end_commands = "/stop"\n'), tmp_path / "made"
        row = await app.start("first thing")
        view = app.view(row.key)
        view.feed_pty(f"leaves 3 {file}\r".encode())
        await app.when(row.key, lambda one: one.state == "working")
        view.feed_pty(b"half a sentence")
        assert (await app.source.act("stop", await app.row(row.key))).code == 0
        assert made.wrote("stopped") == [await app.known(row.key)] and len(made.wrote("view")) == 2
        with pytest.raises(ProcessLookupError):
            os.kill(made.wrote("command")[0], 0)
        assert made.wrote("sent") == [f"leaves 3 {file}", "/stop"]
        await asyncio.sleep(3)
        assert not file.exists() and (await app.row(row.key)).state == "idle"
        await app.quit()
    held(test)


def test_a_program_that_does_not_listen_goes_on(monkeypatch):
    """The key does nothing in it: the stop is refused in words after its bound, the terminal stays and the turn goes on
    to its end."""
    # Catches: a stop that says nothing of the work it could not end.
    monkeypatch.setattr(held_stop, "WITHIN_S", 0.5)                          # five seconds with a real one

    async def test(made):
        app = App(made, MADEUP_PRESSES="0")
        row = await app.start("first thing")
        app.view(row.key).feed_pty(b"work 3\r")
        await app.when(row.key, lambda one: one.state == "working")
        result = await app.source.act("stop", await app.row(row.key))
        assert result.code == 1 and "has not ended its turn" in result.stderr
        assert app.view(row.key).alive and (await app.row(row.key)).state == "working"
        await app.when(row.key, lambda one: one.state == "done")
        await app.quit()
    held(test)


def test_the_next_program_starts_once_the_last_one_has_ended(monkeypatch):
    """A program that lives on after its window, as some do. The session is opened again at once: its second program
    starts after the end of its first."""
    # Catches: two programs that write one conversation at the same time.
    monkeypatch.setattr(pty_bridge, "CLOSE_GRACE_S", 0.1)                    # a stop does not wait for its end

    async def test(made):
        app = App(made, MADEUP_LINGERS_S="0.6")
        row = await app.start("first thing")
        await app.when(row.key, lambda one: one.state == "done")
        await app.source.act("stop", await app.row(row.key))
        assert made.wrote("left") == []                                      # it is there still
        await app.source.view(await app.row(row.key))
        await until(lambda: len(made.wrote("view")) == 2)
        first, second = (fact["at"] for fact in made.facts() if "view" in fact)
        left, = (fact["at"] for fact in made.facts() if "left" in fact)
        assert first < left < second
        await app.quit()
    held(test)


def test_what_waited_at_the_end_waits_again_at_the_start():
    """The app ends while one session works and one waits for a yes: these two are to be opened again, and a click on
    the one that waits shows the question it had."""
    # Catches: an approval that is lost with the window.
    async def test(made, way):
        first = App(made, way)
        rest, waits = await first.start("first thing"), await first.start("second thing")
        for row in (rest, waits):
            await first.known(row.key)
        first.view(waits.key).feed_pty(b"permission\r")
        await first.when(waits.key, lambda one: one.waiting_for == "permission prompt")
        await first.quit()
        second = App(made, way)
        await second.source.load()
        assert dict(second.source.last()) == {f"madeup/{rest.key}": "done", f"madeup/{waits.key}": "blocked"}
        view = await second.source.again(waits.key)
        await until(lambda: view.said is not None)
        assert (view.said.state, view.said.kind) == ("blocked", "permission")
        view.feed_pty(b"y")                                                  # and it can be given
        await second.when(waits.key, lambda one: one.state == "done")
        assert made.wrote("answered") == ["y"]
        await second.quit()
    each_way(test)


def test_without_its_server_a_row_says_that_it_ends_with_the_window():
    """A CLI with no server, and one whose server does not start: the session runs, and its row says how long."""
    # Catches: a session that is lost with the window, and nobody said so.
    async def test(made):
        app = App(made, "ours", server="")
        row = await app.start("first thing")
        assert row.ends_with_window and not app.view(row.key).kept
        await app.quit()
        started = App(made, "ours")                                          # the same one, with its server
        await started.source.load()
        assert not (await started.start("second thing")).ends_with_window
        await started.quit()
    held(test)


def test_a_program_that_fails_at_once_leaves_no_row():
    """A start is answered with why it failed: the words of the CLI's server where that is the reason."""
    # Catches: a row that never worked, and a start that said nothing was wrong.
    async def test(made):
        app = App(made, "ours", server='[server]\nstart = ["server", "nothing"]\ncheck = ["server", "status"]\n'
                                       'running = "never said"\n', MADEUP_FAILS="7")
        ran = await app.source.run(app.source.start_line(*app.starts("first thing")))
        assert (ran.code, ran.stderr) == (7, "nobody is signed in; run `madeup login`")
        assert await app.rows() == ()
        await app.quit()
        assert not list((made.folder / "app").rglob("held-*.json"))
    held(test)


def test_what_a_cli_says_in_words_is_not_written():
    """Its title is in the row while its terminal is open, and in no file and no log line."""
    # Catches: what somebody is working on, left on the disk by an app that was only told it in passing.
    async def test(made):
        app = App(made, "report")
        row = await app.start()
        app.view(row.key).feed_pty(b"a very private title\r")
        named = await app.when(row.key, lambda one: one.name)
        assert named.name == "a very private title"
        await app.known(row.key)
        await app.quit()
        files = [path.read_text(encoding="utf-8") for path in (made.folder / "app").rglob("*") if path.is_file()]
        assert files and not any("private" in text for text in files) and "private" not in repr(app.log.events)
        second = App(made, "report")
        await second.source.load()
        assert (await second.row(row.key)).name is None
    held(test)


def test_two_clicks_open_one_terminal():
    """Asked for twice in one moment, a session has one terminal."""
    # Catches: two programs on one session.
    async def test(made):
        first = App(made, "ours")
        row = await first.start("first thing")
        await first.quit()
        second = App(made, "ours")
        await second.source.load()
        kept = await second.row(row.key)
        one, two = await asyncio.gather(second.source.view(kept), second.source.view(kept))
        await until(lambda: one.said is not None)
        assert one is two and second.views.count == 1 and len(made.wrote("view")) == 2
        await second.quit()
    held(test)


def test_a_program_that_takes_back_what_it_said_is_only_open():
    """It runs and says nothing any more: nothing is claimed of it."""
    # Catches: «working» for ever, after a program stopped saying what it does.
    async def test(made):
        app = App(made, "ours")
        row = await app.start("first thing")
        app.view(row.key).feed_pty(b"silent\r")
        silent = await app.when(row.key, lambda one: one.state == "open")
        assert silent.pid and silent.said_at == ""
        await app.quit()
    held(test)
