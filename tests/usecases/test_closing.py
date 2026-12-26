"""What closing the app would end, told to the pages and to the window's process (`usecases/closing`), over the whole
backend with a described CLI and with Claude Code alone. Would catch: work that ends with the window and nobody was asked,
a question where nothing is lost, and a window that knows of neither.
"""
import asyncio                                                               # the app is one loop
from types import SimpleNamespace                                            # who leads, made up

import pytest                                                                # one case a CLI

from ade.adapters.descriptions import Descriptions                           # the files, really read
from ade.model.view import select                                            # what the pane shows
from ade.usecases.closing import Closing                                     # under test
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from ade.usecases.held_build import HeldAdapters                             # what the launcher is given
from ade.usecases.start_held import start_held                               # a person's start
from tests.fakes.cli_lines import FakeCliLines                               # its short lines
from tests.fakes.held_store import FakeHeldStore                             # what it keeps
from tests.fakes.outlive import FakeOutlive                                  # its server's start
from tests.fakes.parent_link import FakeParentLink                           # the window's process, a list
from tests.usecases.held_app_rig import FOLDER, TEXT, HeldApp                # the app, and a CLI with a server
from tests.usecases.held_usual import join_usual                             # how it joins
from tests.usecases.rig import Rig, entry                                    # Claude Code alone, and what it lists

ALONE = TEXT.replace(TEXT[TEXT.index("[server]"):TEXT.index("[lines]")], "")  # the same CLI with no server


def asked(app) -> "list[tuple] | None":
    """What the pages were told would be lost; None: they were told nothing, ever."""
    said = app.hub.state().get("closing")
    return None if said is None else [(one["name"], one["words"], one["orange"]) for one in said]


async def types(app: HeldApp, page: int, text: bytes) -> None:
    """A person types in the session in the pane."""
    app.terminal.send_input(page, text)
    await app.passes(0.3)                                                    # the list hears of it


async def says(app: HeldApp, word: str) -> None:
    """Its program says what it does, long enough for the list."""
    app.says(word)
    await app.passes(4)                                                      # some words have to stand first


def test_each_thing_that_would_be_lost_is_told_as_it_comes_and_goes(tmp_path):
    """Work, a question, a text that is typed and not sent; at rest there is nothing. The window's process hears a number
    each time it is another one, and the pages the name and the word."""
    # Catches: a text that nobody hears of until the next turn; a window that asks when the work is over.
    async def test():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        page, _sink = app.join()
        assert asked(app) is None and app.parent.lines == []                 # nothing runs
        await app.started()
        app.terminal.report(page, "input", True)                             # its keys are the session's
        assert asked(app) == [("mend the bill", "working", False)] and app.parent.lines == ["LOSING 1"]
        await says(app, "state=blocked:kind=permission")
        assert asked(app) == [("mend the bill", "needs you", True)] and app.parent.lines == ["LOSING 1"]  # as many
        await says(app, "state=done")
        assert asked(app) == [] and app.parent.lines == ["LOSING 1", "LOSING 0"]
        await types(app, page, b"and the")
        assert asked(app) == [("mend the bill", "has unsent text", False)] and app.parent.lines[2:] == ["LOSING 1"]
        await types(app, page, b" other one")                                # it waits already
        assert app.parent.lines[2:] == ["LOSING 1"]
        await types(app, page, b"\r")                                        # sent: it is the program's now
        assert asked(app) == [] and app.parent.lines[2:] == ["LOSING 1", "LOSING 0"]
        await app.end()
    asyncio.run(test())


def test_two_of_them_are_two_and_one_that_ends_is_none(tmp_path):
    """In the order of the list. One whose program has ended loses nothing any more."""
    # Catches: a number that only grows; a session that is named after its terminal has gone.
    async def test():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        app.join()
        await app.started(prompt="mend the bill")
        await app.started(prompt="write the notes")
        app.says("state=blocked:kind=permission")
        await app.passes(4)
        listed = [row["name"] for row in app.rows()]
        assert [name for name, _, _ in asked(app)] == listed and len(listed) == 2
        assert app.parent.lines == ["LOSING 1", "LOSING 2"]
        app.terminals[-1].end(0)                                             # by its own program
        await app.passes(0.3)
        assert asked(app) == [("mend the bill", "working", False)] and app.parent.lines[2:] == ["LOSING 1"]
        await app.end()
    asyncio.run(test())


def test_one_that_nobody_looks_at_is_told_as_well(tmp_path):
    """The person has gone back to the start card: its turn ends there, and it asks something later."""
    # Catches: a window that knows only of the session in its pane.
    async def test():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        app.join()
        await app.started()
        app.hub.apply(lambda view: select(view, None))                       # nothing is selected
        await says(app, "state=done")
        assert asked(app) == [] and app.parent.lines == ["LOSING 1", "LOSING 0"]
        app.says("state=blocked:kind=permission")                            # a word that is told at once
        await app.passes(0.3)                                                # sooner than Claude Code is read again
        assert asked(app) == [("mend the bill", "needs you", True)] and app.parent.lines[2:] == ["LOSING 1"]
        await app.end()
    asyncio.run(test())


async def silent(app: HeldApp, prompt: "str | None") -> str:
    """A session whose program never says what it does: its key. The app waits its time for a first word."""
    count, ran = len(app.terminals), app.starts(prompt)
    await app.until(lambda: len(app.terminals) > count and app.terminals[-1].opened)
    await app.until(ran.done, 0.5)
    await app.passes(0.3)                                                    # the list hears of it
    return ran.result().row.key


def test_a_silent_one_that_was_given_a_message_is_told(tmp_path):
    """Its program says nothing, so nobody knows whether it works on what the start handed over: «open». At the app's
    next start a click opens it in a new terminal, and nothing was sent in that."""
    # Catches: work of a CLI that never speaks, ended without a question; and one about it at every close for ever.
    async def test():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        app.join()
        key = await silent(app, "mend the bill")
        assert [row["words"] for row in app.rows()] == ["open · ends with the window"]
        assert asked(app) == [("mend the bill", "open", False)] and app.parent.lines == ["LOSING 1"]
        await app.end()
        again = await HeldApp(tmp_path, app, text=ALONE).begin()
        again.join()
        await again.do("select", session=key, open=True)
        await again.until(lambda: again.terminals and again.terminals[-1].opened, 0.1)
        await again.passes(8)                                                # in silence
        assert [row["name"] for row in again.rows()] == ["mend the bill"]
        assert asked(again) is None and again.parent.lines == []
        await again.end()
    asyncio.run(test())


def test_a_silent_one_that_was_only_opened_is_not_told_until_a_line_is_sent(tmp_path):
    """Opened, looked at, its folder trusted with Enter: nothing to lose. From the first line on there is."""
    # Catches: a box at every close, which a person learns to press away unread.
    async def test():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        page, _sink = app.join()
        await silent(app, None)
        app.terminal.report(page, "input", True)
        await types(app, page, b"\r")
        assert asked(app) is None and app.parent.lines == []
        await types(app, page, b"mend the bill")                             # typed: that much is known
        assert [words for _, words, _ in asked(app)] == ["has unsent text"]
        await types(app, page, b"\r")
        assert [words for _, words, _ in asked(app)] == ["open"] and app.parent.lines == ["LOSING 1"]
        await app.end()
    asyncio.run(test())


def test_one_that_leaves_the_list_leaves_the_question(tmp_path):
    """Hidden while it holds a text: its terminal is closed with it, so closing the app ends nothing more."""
    # Catches: a box that names a session which the list shows no more.
    async def test():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        page, _sink = app.join()
        key = await app.started()
        app.terminal.report(page, "input", True)
        await says(app, "state=done")
        await types(app, page, b"and the other one")
        assert asked(app) == [("mend the bill", "has unsent text", False)]
        assert not (await app.table.call("hide", {"session": key}, PAGE_CALLER))["ok"]  # the text would go: said first
        await app.do("hide", session=key)
        await app.passes(0.3)
        assert app.rows() == [] and asked(app) == [] and app.parent.lines[-1] == "LOSING 0"
        await app.end()
    asyncio.run(test())


def test_a_session_that_a_server_keeps_is_never_told(tmp_path):
    """The same CLI with its server: it works, asks, holds a text, and goes on without the window."""
    # Catches: a question about work that nothing threatens.
    async def test():
        app = await HeldApp(tmp_path).begin()
        page, _sink = app.join()
        await app.started()
        app.terminal.report(page, "input", True)
        await types(app, page, b"and the other one")
        await says(app, "state=blocked:kind=permission")
        assert asked(app) is None and app.parent.lines == []
        await app.end()
    asyncio.run(test())


@pytest.mark.parametrize("held", [False, True])
def test_the_launcher_tells_the_window_that_started_it(tmp_path, held):
    """The real wiring. With Claude Code alone, at work and waiting, there is never a word; with the other CLI beside it
    there is one as soon as a session of it works."""
    # Catches: a launcher that never connects the two; a key more in the state of a person who has Claude Code alone.
    parent, shipped = FakeParentLink(), tmp_path / "shipped"
    shipped.mkdir()
    (shipped / "madeup.toml").write_text(ALONE, encoding="utf-8")

    def given(adapters) -> HeldAdapters:
        """The app's own parts, and the window that starts it."""
        adapters.parent = parent                                             # before anything is built
        adapters.env.pty_environment = lambda: {"PATH": str(shipped)}
        return HeldAdapters(Descriptions(adapters.env, shipped), FakeHeldStore(), FakeCliLines(), FakeOutlive())
    program = shipped / "madeup"
    program.write_text("", encoding="utf-8")
    program.chmod(0o700)

    async def test():
        rig = Rig(tmp_path / "app", [entry("a", state="working"), entry("b", state="blocked")], held=given)
        await rig.sessions.poll_once()
        assert "closing" not in rig.hub.state() and parent.lines == []
        if held:                                                             # as an account that a person adds
            await join_usual(rig.backend.held, rig.backend.sources, "madeup")
            starting = asyncio.ensure_future(start_held(
                "madeup", FOLDER, "mend the bill", sources=rig.backend.sources, hub=rig.hub, lifecycle=rig.lifecycle,
                sessions=rig.sessions, log=rig.log, settings=rig.settings))  # as a person starts one
            for _ in range(400):                                             # its terminal opens through a worker thread
                if rig.ptys and rig.ptys[-1].opened:
                    break
                await asyncio.sleep(0.001)
            rig.ptys[-1].emit(b"\x1b]7501;state=working\x07")
            await starting
            await rig.sessions.poll_once("madeup/")
            assert asked(rig) == [("mend the bill", "working", False)] and parent.lines == ["LOSING 1"]
            await rig.backend.held.end()
    asyncio.run(test())


def test_a_start_in_the_pane_is_named_while_it_runs(tmp_path):
    """Claude Code asks about a folder in the pane, before it has a session: closed there, it keeps nothing of the first
    prompt. Once it has begun, or was refused, nothing is lost."""
    # Catches: a first prompt that is gone with the window, and nobody was asked.
    async def test():
        rig, parent = Rig(tmp_path, []), FakeParentLink()
        Closing(rig.backend.held, rig.sessions, rig.hub, parent.say_losing)
        await rig.sessions.poll_once()
        rig.join()
        begun = asyncio.ensure_future(rig.table.call("start", {"folder": FOLDER, "prompt": "mend the bill"}, PAGE_CALLER))
        for _ in range(400):
            if rig.ptys and rig.ptys[-1].opened:
                break
            await asyncio.sleep(0.001)
        await rig.sessions.poll_once()
        assert asked(rig) == [("a session that is starting", "not begun yet", False)] and parent.lines == ["LOSING 1"]
        rig.ptys[-1].end(1)
        await begun
        await rig.sessions.poll_once()
        assert asked(rig) == [] and parent.lines == ["LOSING 1", "LOSING 0"]
    asyncio.run(test())


def test_a_start_that_fails_with_no_server_says_that_its_program_ended(tmp_path):
    """The true reason, and not that a session of this CLI ends with its window."""
    # Catches: «keeps a session only while its terminal is open» for a program that refused its settings.
    async def case():
        app = await HeldApp(tmp_path, text=ALONE).begin()
        app.join()
        ran = app.starts()
        await app.until(lambda: app.terminals and app.terminals[0].opened)
        app.terminals[0].end(3)
        done = await ran
        await app.end()
        return done
    done = asyncio.run(case())
    assert done.row is None and done.error.endswith("ended at once, with the code 3"), done.error


def test_a_lead_with_orders_out_is_named(tmp_path):
    """Its orders end with the app, whatever goes on by itself."""
    # Catches: an app that closes on a round of work without a word; a lead at rest that asks each time.
    async def test():
        rig = Rig(tmp_path, [entry("0000000a", name="plan the work")])
        await rig.sessions.poll_once()
        told, now = [], [None]
        closing = Closing(SimpleNamespace(alone=dict), rig.sessions, rig.hub, told.append)
        closing.use_lead(SimpleNamespace(out=lambda: now[0]))
        await closing._read(None)
        assert rig.hub.state().get("closing") is None and told == []
        for orders, words in ((1, "leads the others, 1 order out"), (3, "leads the others, 3 orders out")):
            now[0] = rig.sessions.rows()[0], orders
            await closing._read(None)
            assert [(one["words"], one["leads"]) for one in rig.hub.state()["closing"]] == [(words, True)] and told == [1]
        now[0] = None
        await closing._read(None)
        assert rig.hub.state()["closing"] == [] and told == [1, 0]
    asyncio.run(test())
