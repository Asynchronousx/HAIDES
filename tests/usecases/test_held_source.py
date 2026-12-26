"""A described CLI as a source of sessions (`usecases/held_source`), with made-up terminals, lines and files. Would
catch: a line of somebody else's that is run, a session that is lost or doubled because something failed, and a file
that is written over though it could not be read. The same source over a program that runs: `test_held_source_live.py`.
"""
import asyncio                                                               # openings under way
import base64                                                                # how a program writes a word
import inspect                                                               # the port's names and forms

import pytest                                                                # expected refusals

from ade.adapters.source_port import SessionSource                           # what every source answers
from ade.model.held.entry import Entry                                       # what is kept
from ade.model.source import HELD, REPORTED, NotOffered, Resume, Start       # what is asked
from ade.usecases.held_source import HeldSource                              # under test
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program
from tests.usecases.held_source_rig import FULL, LEAST, KEPT, Rig            # the source, and what is around it


def test_it_answers_the_whole_port(tmp_path):
    """Every name of the port, asked and answered in the same form."""
    # Catches: a method another source has, which fails here the first time a person needs it.
    source = Rig(tmp_path).source
    for name, wanted in inspect.getmembers(SessionSource, inspect.isfunction):
        if not name.startswith("_"):
            assert str(inspect.signature(getattr(HeldSource, name))) == str(inspect.signature(wanted)), name
    assert {"source", "conversations", "on_change"} <= set(vars(source))


def test_what_it_offers_is_what_its_file_says(tmp_path):
    """A file with everything, and the least one there can be."""
    # Catches: a button for something the CLI has no line for.
    sources = Rig(tmp_path).source, Rig(tmp_path, LEAST).source
    full, least = (one.source for one in sources)
    assert (full.id, full.label, full.home) == ("madeup", "Made up", None)
    assert (full.can.open, full.can.live, full.can.survives_pane) == (HELD, REPORTED, True)
    assert full.can.acts == least.can.acts == {"stop", "delete"} and [one.history for one in sources] == [0, 5000]
    assert full.can.agent_view and full.can.account and full.can.resume and full.can.start == ("background",)
    assert not (least.can.agent_view or least.can.account) and not (full.can.models or full.can.efforts)


def test_what_it_does_not_offer_is_refused_in_words(tmp_path):
    """The two lines of a pane that runs a program of its own; an act; a sign-in, an overview it has no line for; a
    first prompt it cannot take; a model."""
    # Catches: a line made up where the file has none.
    async def test():
        full, least = Rig(tmp_path).source, Rig(tmp_path, LEAST).source
        for ask in (lambda: full.open_line(None), lambda: full.agent_view_line(None), least.login_line):
            with pytest.raises(NotOffered):
                ask()
        for ask in (full.act("restart", None), least.overview("/work")):
            with pytest.raises(NotOffered):
                await ask
        for start in (Start("/work", "dark", "words"), Start("/work", "dark", None, "a model"),
                      Start("/work", "dark", None, None, "high")):
            with pytest.raises(ValueError):
                least.start_line(start)
        assert not full.untrusted(None)
    asyncio.run(test())


def test_a_session_in_a_worktree_that_its_cli_makes(tmp_path):
    """Asked for in its own words, before all the rest; the session stands in the worktree once it is known, and is taken
    up again there. A CLI that has no such words starts none."""
    # Catches: a first prompt that swallows the words; a session taken up again in the folder it was to keep out of.
    async def test():
        rig = Rig(tmp_path, FULL.replace("[lines]", '[lines]\nworktree = ["--in", "worktree"]'))
        wanted = Start("/work", "dark", "mend the bill", worktree=True)
        line = rig.source.start_line(wanted)
        assert (line.argv, line.cwd) == (("madeup", "--in", "worktree", "--", "mend the bill"), "/work")
        assert rig.source.source.can.worktree and not Rig(tmp_path).source.source.can.worktree
        with pytest.raises(ValueError, match="^Made up starts no session in a worktree of its own$"):
            Rig(tmp_path).source.start_line(wanted)
        row = await rig.start()                                              # one without it: its CLI's words are left out
        assert rig.ptys[-1].opened.argv == (rig.program, "--", "mend the bill")
        rig.source.stands_in(row.key, "/trees/1a2b/work")
        assert [one.cwd for one in await rig.rows()] == ["/trees/1a2b/work"]
        rig.tells(rig.program, "resume", "aaaaaaaa", cwd="/trees/1a2b/work")  # its own word, when it has one, wins
        await rig.act("stop", row)
        await rig.source.view(row)
        assert rig.ptys[-1].opened.cwd == "/trees/1a2b/work"
        rig.source.stands_in("made-up", "/x")                                # it ended meanwhile: nothing comes of it
        assert len(await rig.rows()) == 1
    asyncio.run(test())


def test_it_runs_as_from_the_person_s_own_terminal(tmp_path):
    """Their variables, without what a CLI leaves in the environment of what it starts; for a second account its folder,
    in the terminal, in the server's start and in every short line. A session is taken up again with the same."""
    # Catches: a session that believes it is part of another one; a second account on the first one's login; one
    # of its sessions, taken up again by a line that does not name its folder, looked for in the first one's.
    async def test():
        first = Rig(tmp_path)
        await first.start()
        assert {**first.source.environment()} == {"PATH": first.variables["PATH"], "MINE": "1"}
        second = Rig(tmp_path, home="/accounts/two", id="madeup@two")
        second.lines.prints[("server", "status")] = [(0, "stopped"), (0, "server is running")]
        row = await second.start()
        second.tells(second.program, "resume", "aaaaaaaa")
        await second.act("stop", row)
        await second.source.view(row)
        assert second.ptys[1].opened.argv == (second.program, "resume", "aaaaaaaa")
        await second.source.check()
        for variables in (*(pty.opened.env for pty in second.ptys), *second.lines.variables, *second.outlive.variables):
            assert variables["MADEUP_HOME"] == "/accounts/two" and "MADEUP_SESSION" not in variables
        assert len(second.lines.variables) == 3 and len(second.outlive.variables) == 1
        assert second.views.get("madeup@two/" + (await second.rows())[0].key)
    asyncio.run(test())


def test_only_a_line_it_built_is_run_and_each_once(tmp_path):
    """Two starts that are alike are two sessions; the line of another source is refused, and so is one run before."""
    # Catches: a start that opens the session of the other one; a command of somebody else's in a kept terminal.
    async def test():
        rig = Rig(tmp_path)
        lines = [rig.source.start_line(Start("/work", "dark", "the same")) for _ in range(2)]
        assert lines[0] == lines[1] and lines[0].argv == ("madeup", "--", "the same")
        ran = [asyncio.ensure_future(rig.source.run(line)) for line in lines]
        for n in (1, 2):                                                     # the second starts when the first spoke
            await rig.until(lambda: len(rig.ptys) == n and rig.ptys[-1].opened)
            rig.says("state=idle")
        assert [(await one).code for one in ran] == [0, 0]
        assert len({row.key for row in await rig.rows()}) == 2
        assert rig.ptys[0].opened.argv == (rig.program, "--", "the same")    # by the path it was found at
        for line in (lines[0], rig.source.login_line()):
            with pytest.raises(ValueError, match="not a line of Made up built here"):
                await rig.source.run(line)
    asyncio.run(test())


def test_a_start_that_fails_leaves_nothing(tmp_path):
    """No such folder, no such program, a program that ends at once with and without a code: a reason, and no row."""
    # Catches: a row for a session that never was; a start that failed and said it had not.
    async def test():
        rig = Rig(tmp_path)

        async def refused(*_):
            """No such folder."""
            raise FileNotFoundError(2, "No such file or directory", "/gone")
        rig.views._new_pty = lambda: (pty := FakePty(), setattr(pty, "open", refused))[0]
        ran = await rig.source.run(rig.source.start_line(Start("/gone", "dark")))
        assert ran.code == 127 and "/gone" in ran.stderr
        rig.views._new_pty = rig.pty
        for code in (2, 0):
            start = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark"))))
            await rig.until(lambda: rig.ptys and rig.ptys[-1].opened and not rig.ptys[-1]._ended)
            rig.ptys[-1].end(code)
            ran = await start
            assert ran.code != 0 and ran.stderr == f"Made up ended at once, with the code {code}"
        rig.variables["PATH"] = "/nowhere"
        ran = await rig.source.run(rig.source.start_line(Start("/work", "dark")))
        assert (ran.code, ran.stderr) == (127, "madeup is not on the PATH this app sees")
        assert await rig.rows() == () and rig.views.count == 0
        await rig.source.close()
        assert rig.store.writes == []
    asyncio.run(test())


def test_a_program_that_refuses_is_quoted(tmp_path):
    """It prints why and ends with an error before its session is there: nobody sees that terminal, so its own words
    stand in the answer. One whose screen a page has shown is not quoted: they were read there."""
    # Catches: «ended at once, with the code 1» alone, which says nothing of what to do.
    async def test():
        rig = Rig(tmp_path)
        for shown, words in ((False, ": «Error: no key is set for this model»"), (True, "")):
            start = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark"))))
            await rig.until(lambda: rig.ptys and rig.ptys[-1].opened and not rig.ptys[-1]._ended)
            if shown:
                next(iter(rig.views._views.values())).show(80, 24)
            rig.ptys[-1].emit(b"\x1b[31mError: no key is set\x1b[0m for this model\r\n\r\n")
            rig.ptys[-1].end(1)
            ran = await start
            assert (ran.code, ran.stderr) == (1, "Made up ended at once, with the code 1" + words)
        assert "no key" not in repr(rig.log.events)                          # for the window alone
        await rig.source.close()
    asyncio.run(test())


def test_what_is_taken_up_again(tmp_path):
    """A session of the list by the id of its row, or by its CLI's; one that the app never saw, by an id of the CLI's
    form; anything else is refused."""
    # Catches: an option in the place of an id; a second row for a session that has one.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT, Entry("1" * 32, "/work", 6, begun=True))
        await rig.source.load()
        for wanted in (KEPT.session, "aaaaaaaa"):
            line = rig.source.resume_line(Resume(wanted, "/other", "dark"))
            assert (line.argv, line.cwd) == (("madeup", "resume", "aaaaaaaa"), "/other")
        for wanted in ("--last", "x", "1" * 32):
            with pytest.raises(ValueError):
                rig.source.resume_line(Resume(wanted, "/work", "dark"))
        for count, wanted in enumerate(("aaaaaaaa", "bbbbbbbb"), 1):         # the first has a row, the second gets one
            ran = asyncio.ensure_future(rig.source.run(rig.source.resume_line(Resume(wanted, "/other", "dark"))))
            await rig.until(lambda: len(rig.ptys) == count and rig.ptys[-1].opened)
            rig.says("state=idle")
            assert (await ran).code == 0
        assert [row.raw["id"] for row in await rig.rows()] == ["aaaaaaaa", None, "bbbbbbbb"]
        assert (await rig.rows())[0].cwd == "/other" == rig.ptys[0].opened.cwd  # where it was asked for
    asyncio.run(test())


def test_what_it_says_of_its_program_and_its_account(tmp_path):
    """Not there; there, and signed in, out, not saying which, not answering or not able to run; a CLI with no such line
    is not asked."""
    # Catches: «not signed in» for a CLI that failed in another way; one that hangs or cannot run told as fine.
    async def test():
        rig, least = Rig(tmp_path), Rig(tmp_path, LEAST)
        for code, state, verdict in ((0, "in", None), (1, "out", "signed-out"), (2, "unknown", None),
                                     (None, "unknown", "madeup-silent"), (127, "unknown", "madeup-fails")):
            rig.lines.prints[("login", "status")] = (code, "words")
            assert (await rig.source.account()).state == state
            said = (await rig.source.check()).verdict
            assert (said and said.kind) == verdict
        assert rig.lines.ran[-1].argv == (rig.program, "login", "status")
        assert rig.source.login_line().argv == ("madeup", "login")
        assert (await least.source.account()).state == "unknown" and (await least.source.check()).verdict is None
        assert least.lines.ran == []
        rig.variables["PATH"] = "/nowhere"
        assert (await rig.source.check()).verdict.kind == "absent" and (await rig.source.account()).state == "unknown"
    asyncio.run(test())


def test_a_row_closed_at_work_keeps_its_last_word(tmp_path):
    """Its terminal is closed while it works, as the end of the app does: that is what it said last, with its hour, for
    the work goes on."""
    # Catches: «at rest» of a session that works in its server.
    async def test():
        rig = Rig(tmp_path)
        row = await rig.start()
        rig.tells(rig.program, "resume", "aaaaaaaa")
        await rig.views.close(f"madeup/{row.key}")
        left = (await rig.rows())[0]
        assert (left.state, left.pid) == ("working", None) and left.said_at
        await rig.source.view(left)
        rig.ptys[-1].end(1)                                                  # and here its program ended by itself
        assert (await rig.rows())[0].state == "idle"
        ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark"))))
        await rig.until(lambda: len(rig.ptys) == 3 and rig.ptys[-1].opened)
        rig.says("state=idle")                                               # one nobody has worked in, nor can find
        await ran
        await rig.source.act("stop", (await rig.rows())[1])
        assert (await rig.rows())[1].state == "stopped"
    asyncio.run(test())


def test_a_turn_that_ended_a_moment_ago_is_not_lost(tmp_path):
    """A rest is told once it has stood for half a second. A terminal closed before that, and a program that ends before
    that, leave the row with that last word and not with «working»; so does the end of the app."""
    # Catches: a session at rest that says «working» until somebody opens it, and is opened again at each start.
    async def test():
        rig = Rig(tmp_path)
        said = {}
        for how, word in (("closed", "idle"), ("ended", "done"), ("quit", "done")):
            row = await rig.start()
            rig.tells(rig.program, "resume", f"{len(said):08x}")
            rig.says(f"state={word}")
            assert (await rig.rows())[-1].state == "working"                 # not yet
            if how == "closed":
                await rig.views.close(f"madeup/{row.key}")
            elif how == "ended":
                rig.ptys[-1].end(0)
            else:
                await rig.source.close()
            said[how] = (await rig.rows())[-1].state
        assert said == {"closed": "idle", "ended": "done", "quit": "done"}
        assert [one.state for one in rig.store.files["madeup"]] == ["idle", "done", "done"]
    asyncio.run(test())


def test_one_that_is_not_heard_any_more(tmp_path):
    """The reading of its terminal failed: its row says that it is open, as of now, and nothing else."""
    # Catches: a state of an hour ago shown as the one of now.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        await rig.start()
        await rig.source.view((await rig.rows())[0])                         # one that has not said a word yet
        for pty, view in zip(rig.ptys, list(rig.views._views.values())):
            view._hear = lambda data: 1 / 0
            rig.says("state=done", pty)
            assert view.deaf
        assert [(one.state, one.said_at) for one in await rig.rows()] == [("open", ""), ("open", "")]
    asyncio.run(test())


def test_what_its_cli_calls_it(tmp_path):
    """The title it tells with its state, made safe; or, where its file says so, the name in the title of its window.
    A session goes by it as long as the app runs, also once its terminal is closed; no file holds it."""
    # Catches: a title that turns the text of the list around; a row that loses its name with its terminal.
    async def test():
        plain, form = Rig(tmp_path), Rig(tmp_path, FULL.replace("[server]", 'title = "{name} | {folder}"\n[server]'))
        words = base64.b64encode("a\u202e title".encode()).decode()
        for rig, name in ((plain, "a title"), (form, "mend it")):
            ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark"))))
            await rig.until(lambda: rig.ptys and rig.ptys[-1].opened)
            rig.ptys[-1].emit("\x1b]0;⠋ mend it | work\x07".encode())
            rig.says(f"state=working:title={words}")
            await ran
            row, = await rig.rows()
            assert row.name == name and row.said_name                        # which nothing may write
            await rig.act("stop", row)
            assert (await rig.rows())[0].name == name
            await rig.source.close()
            assert "title" not in repr(rig.store.files) and "mend" not in repr(rig.store.files)
        again = await form.source.view((await form.rows())[0])
        assert (await form.rows())[0].name == "mend it"                      # until it says another
        form.ptys[-1].emit(b"\x1b]0;work\x07")
        form.says("state=idle")
        assert again.alive and (await form.rows())[0].name is None           # another session, with no name yet
    asyncio.run(test())


def test_one_that_shows_nothing_without_its_server_opens_no_empty_terminal(tmp_path):
    """Its server refuses: the start is refused with the server's own words, and no row and no terminal is left."""
    # Catches: a row «open · ends with the window» over an empty pane; what the CLI said of it swallowed.
    async def test():
        rig = Rig(tmp_path, FULL.replace('running = "is running"\n', 'running = "is running"\nneeded = true\n'))
        assert rig.source._described.server.needed
        rig.lines.prints[("server", "status")] = (0, "stopped")
        rig.outlive.code, rig.outlive.says = 1, "Error: port 49374 is in use"
        ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark", "mend it"))))
        while not ran.done():
            await rig.clock.advance(0.5)
            await asyncio.sleep(0.001)
        assert ran.result().code and ran.result().stderr == (
            "Made up opens no session without its server, which did not start: Error: port 49374 is in use")
        assert not await rig.rows() and rig.ptys == []
    asyncio.run(test())


def test_a_row_says_that_it_ends_with_the_window(tmp_path):
    """Its server did not start: the question of a closing window names it, while its terminal is open."""
    # Catches: a window that closes and takes a session with it, unasked.
    async def test():
        rig = Rig(tmp_path)
        rig.lines.prints[("server", "status")], rig.outlive.code = (0, "stopped"), 1
        row = await rig.start(step=0.5)
        rig.tells(rig.program, "resume", "aaaaaaaa")
        assert row.ends_with_window and [one.key for one in rig.source.losing()] == [row.key]
        assert not rig.views.get(f"madeup/{row.key}").kept                   # nor does the app close it by itself
        await rig.act("stop", row)
        assert rig.source.losing() == ()
        rig.lines.prints[("server", "status")] = (0, "server is running")    # it could be started meanwhile
        view = await rig.source.view(row)
        assert view.kept and rig.source.losing() == () and not (await rig.rows())[0].ends_with_window
    asyncio.run(test())


def test_nobody_hears_of_a_start_before_it_runs(tmp_path):
    """Its row is there once its program has said a word, or has run for two seconds: then the list is told, and the
    file has it. The start answers with its row's key."""
    # Catches: a start that failed, left in the list, in the history or in the file.
    async def test():
        rig = Rig(tmp_path)
        ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark"))))
        await rig.until(lambda: rig.ptys and rig.ptys[-1].opened)
        await rig.passes(1)
        assert await rig.rows() == () and rig.store.writes == [] and not ran.done()
        changes = rig.changes
        rig.says("state=working")
        answer = await ran
        row, = await rig.rows()
        assert (answer.code, answer.stdout, answer.stderr) == (0, row.key, "")
        await rig.passes(1)
        assert rig.changes == changes + 1 and len(rig.store.files["madeup"]) == 1
    asyncio.run(test())
