"""A described CLI in the whole app: its sessions in the list, in the pane, in the record and at the next start.
Would catch: a session ended because the pane went somewhere else, a program answered or asked twice, a row that opens
nothing, and a CLI's own words on the disk or in the log.
"""
import asyncio                                                               # the app is one loop
import base64                                                                # how a program writes a title

import pytest                                                                # expected refusals

from ade.model.pane import ATTACHING, NOT_OPEN                               # the cards of one, open or closed
from ade.model.source import own_row                                         # a row as its source has it
from ade.usecases import pane_size                                           # the wait for a page's size
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from ade.usecases.terminal_listed import fresh_or_card                       # a row read again after a rest
from ade.usecases.wanted_start import wanted_while                           # a start that is taken back
from tests.usecases.held_app_rig import FOLDER, SCREEN, TEXT, HeldApp, got   # the app
from tests.usecases.rig import Rig, Sink, entry                              # an app, a page's socket, a session of the
                                                                             # default source

OTHER_SCREEN = b"\x1b[?1049h\x1b[?2004h\x1b[?1006h"                          # as a program that takes the whole screen
RESET = {"type": "reset", "held": True, "lines": 5000}                       # what a page is told of such a session


def app(test):
    """Run `test(rig)`, a coroutine, over an app that has started; it ends in order whatever happens."""
    def run(tmp_path):
        """One loop."""
        async def body():
            """Start, test, end."""
            rig = await HeldApp(tmp_path).begin()
            try:
                await test(rig)
            finally:
                await rig.end()
        asyncio.run(body())
    run.__name__, run.__doc__ = test.__name__, test.__doc__                  # as pytest shows it
    return run


def held_resets(sink: Sink) -> "list[dict]":
    """Every reset of a terminal that is kept open, without its number."""
    return [{**{k: v for k, v in frame.items() if k != "n"}} for frame in sink.frames if frame.get("held")]


@app
async def test_a_start_is_in_the_list_and_in_the_pane(rig):
    """A person starts one: its row is there, selected, its terminal in the pane, and the page is told that its program
    is answered here and how many lines to keep. What the person types reaches it as it is."""
    # Catches: a start that takes the pane for something else, or a terminal opened twice.
    page, sink = rig.join()
    key = await rig.started(OTHER_SCREEN)
    row, = rig.rows()
    assert (row["key"], row["state"], row["name"]) == (key, "working", "mend the bill"), row
    assert rig.hub.view.selected == key and len(rig.terminals) == 1
    assert rig.pane()["card"]["kind"] == "attaching"                         # it set its modes, and has drawn nothing
    rig.terminals[0].emit(SCREEN)
    pane = rig.pane()
    assert (pane["kind"], pane["session"], pane["alive"], pane["card"]) == ("attach", key, True, None)
    assert held_resets(sink) == [RESET] and got(sink).startswith(b"\x1b[?1049h")
    opened = rig.terminals[0].opened
    assert opened.cwd == FOLDER and opened.argv[1:3] == ("--session", rig.its(key).raw["id"])
    rig.terminal.report(page, "input", True)
    rig.terminal.send_input(page, "già".encode())
    assert rig.terminals[0].fed[-1] == "già".encode()


@app
async def test_the_loader_stays_until_there_is_something_to_read(rig):
    """A program that starts paints its ground first, and nothing on it, and then a row of tabs: the pane goes on
    loading, so that what the person types is kept, until its screen stands. It does so for fifteen seconds from the
    program's start, on a computer that is slow."""
    # Catches: words typed into a program that does not read yet, which are gone (OpenCode 2.6.7).
    rig.join()
    await rig.started(b"\x1b[?2004h\x1b[?2026h\x1b[48;2;8;8;8m\x1b[1;1H" + b" " * 80 + b"\x1b[0m\x1b[?2026l")
    assert rig.pane()["card"]["kind"] == "attaching"
    await rig.passes(14)
    assert rig.pane()["card"]["kind"] == "attaching"
    rig.terminals[0].emit(b"\x1b[1;4Hmend the bill\x1b[1;33H+")
    assert rig.pane()["card"]["kind"] == "attaching"                         # it has no input yet
    rig.terminals[0].emit("\x1b[3;3Hmend the bill\x1b[20;3H\u2503 Ask anything".encode())
    assert rig.pane()["card"] is None
    silent = await rig.started()
    await rig.passes(14)
    before = rig.pane()
    await rig.passes(1.5)
    assert (before["session"], before["card"]["kind"], rig.pane()["card"]) == (silent, "attaching", None)


@app
async def test_a_start_where_no_terminal_is_kept_open(rig):
    """On Claude Code, whose sessions start in the pane, and on a source that is not there: refused in words, with
    nothing run and nothing in the list."""
    # Catches: a session of another account started out of the person's sight, and told as a start that failed.
    ran = len(rig.adapters.cli.calls)
    with pytest.raises(ValueError, match="Claude Code keeps no terminal open"):
        await rig.starts(source="")
    with pytest.raises(ValueError, match="gone: the CLI or the account it runs on is not there any more"):
        await rig.starts(source="gone")
    await rig.passes(1)
    assert len(rig.adapters.cli.calls) == ran and rig.rows() == [] and rig.terminals == []


@app
async def test_the_pane_goes_and_comes_back(rig):
    """To another session and back: the first runs on, says its state, and is shown again as it is: the same terminal,
    its modes, and a screen drawn anew. No line is run a second time."""
    # Catches: a turn cut because the person looked elsewhere; a blank pane on the way back.
    _, sink = rig.join()
    first = await rig.started(OTHER_SCREEN)
    for _ in range(2):                                                       # a column off, and at the page's size
        rig.terminals[0].emit(b"\x1b[2J")
    second = await rig.started()
    assert rig.hub.view.selected == second and rig.pane()["session"] == second
    rig.terminals[0].emit(b"out of sight")
    rig.says("state=blocked:kind=permission", rig.terminals[0])
    await rig.passes(0.3)
    assert b"out of sight" not in got(sink) and rig.its(first).state == "blocked"
    sink.out.clear()
    await rig.do("select", session=first, open=True)
    rig.terminals[0].emit(b"\x1b[2J" + SCREEN)                               # it draws, a column off
    await rig.passes(0.3)
    assert rig.pane()["session"] == first and rig.pane()["card"] is None
    assert got(sink).startswith(b"\x1b[?1049h") and len(rig.terminals) == 2
    cols, rows = rig.pane()["cols"], rig.pane()["rows"]
    assert rig.terminals[0].sizes[-2:] == [(cols - 1, rows), (cols, rows)]   # drawn again
    assert not any(one.hung_up or one.signalled for one in rig.terminals)


@app
async def test_a_page_closed_and_opened_again(rig):
    """The window goes while an approval waits: nothing of the session ends. The next page has it back by itself, and
    a second page gets the modes as well."""
    # Catches: a session that ends with the window; a page that types where no program listens.
    page, _ = rig.join()
    key = await rig.started(OTHER_SCREEN)
    rig.says("state=blocked:kind=permission")
    await rig.terminal.leave(page)
    await rig.passes(5)
    assert rig.pane()["kind"] is None and rig.terminals[0].hung_up is False
    assert rig.its(key).state == "blocked" and rig.its(key).pid == 7001
    _, back = rig.join()
    await rig.until(lambda: held_resets(back), step=0.1)
    await rig.passes(0.3)
    assert held_resets(back) == [RESET] and b"\x1b[?1049h" in got(back) and rig.pane()["session"] == key
    _, second = rig.join()
    assert held_resets(second) == [RESET] and got(second).startswith(b"\x1b[?1049h")
    assert len(rig.terminals) == 1


@app
async def test_a_page_that_goes_as_its_terminal_opens(rig):
    """The only page leaves in the moment a session was opened for it, and comes back: the terminal is there, as it was
    left, and no card."""
    # Catches: «Not open» over a terminal that is open; a click that has to be made twice.
    page, _ = rig.join()
    key = await rig.started()
    await rig.ends("stop", session=key)
    await rig.passes(1)
    await rig.do("select", session=key, open=True)
    await rig.terminal.leave(page)                                           # before the list was read again
    _, back = rig.join()
    await rig.settle()
    assert rig.pane()["card"]["kind"] == ATTACHING                           # from the first moment on
    await rig.until(lambda: held_resets(back), step=0.1)
    rig.terminals[1].emit(SCREEN)
    await rig.passes(0.3)
    assert rig.pane()["session"] == key and rig.pane()["card"] is None and len(rig.terminals) == 2
    assert got(back) == SCREEN


@app
async def test_a_terminal_that_closes_while_the_pane_comes_to_it(rig):
    """An arrow passes to a session whose terminal closes in that moment: the pane says that it is not open, and how to
    open it, and nothing is started. A second page beside one whose program has ended gets no frame of it."""
    # Catches: «asleep» of a session that is not; a terminal started by an arrow; a page fed by a program that is gone.
    rig.join()
    first, second = await rig.started(), await rig.started(OTHER_SCREEN)
    rig.terminals[1].end(0)                                                  # its screen stays, and what it said
    await rig.passes(0.3)
    _, late = rig.join()
    assert got(late) == b"" and rig.pane()["session"] == second
    await rig.do("select", session=first)
    rig.terminals[0].end(0)
    await rig.passes(2)
    card = rig.pane()["card"]
    assert (card["kind"], card["title"], card["opens"]) == (NOT_OPEN, "Not open", True), card
    assert await fresh_or_card(rig.source, own_row(rig.its(first))) == (None, card)  # said by the read itself
    assert len(rig.terminals) == 2


@app
async def test_a_start_has_the_size_of_the_pane_and_the_folder_behind_a_link(rig):
    """A session started out of sight has the size of the pane as it is; it runs in the folder that a link leads to, so
    that it stands with the others of that folder."""
    # Catches: a first screen drawn for another size; one folder that is two groups of the list.
    rig.fs.links["/home/user/short"] = FOLDER
    page, _ = rig.join(size=(91, 29))
    ran = rig.starts(folder="/home/user/short")
    await rig.until(lambda: rig.terminals and rig.terminals[-1].opened)
    opened = rig.terminals[-1].opened
    assert (opened.cols, opened.rows, opened.cwd) == (91, 29, FOLDER)
    rig.says("state=working")
    assert (await ran).row.cwd == FOLDER
    await rig.passes(0.3)
    rig.terminal.resize(page, 91, 29)                                        # told again: it has it already
    assert [event["state"] for name, event in rig.log.events if name == "pty.resize"][-1] == "same"


@app
async def test_a_slow_server_holds_nobody(rig):
    """The CLI's server takes its time while a session is opened: the pane says so and shows another one meanwhile; the
    first is open afterwards, and the pane has not moved."""
    # Catches: a window that stands still for as long as a server needs.
    rig.join()
    first = await rig.started()
    await rig.ends("stop", session=first)
    second = await rig.started()
    rig.lines.gate = asyncio.Event()                                         # from here on it says nothing
    await rig.passes(10)                                                     # and what it said is old
    opening = asyncio.ensure_future(rig.do("select", session=first, open=True))
    await rig.passes(0.3)
    assert rig.pane()["session"] == first and rig.pane()["card"]["kind"] == "attaching" and not opening.done()
    await rig.do("select", session=second, open=True)
    await rig.passes(0.3)
    assert rig.pane()["session"] == second and rig.pane()["kind"] == "attach"
    rig.lines.gate.set()
    await rig.until(opening.done)
    await rig.passes(0.3)
    assert rig.its(first).pid == 7003 and rig.pane()["session"] == second


@app
async def test_two_starts_at_the_same_moment(rig):
    """In one folder: the second starts a second later, for the first says nothing. Each finds its own row, by its key
    and not by looking for what is new."""
    # Catches: a prompt that is answered in the other one's window.
    rig.join()
    one, two = rig.starts("the first"), rig.starts("the second")
    await rig.until(lambda: len(rig.terminals) == 1 and rig.terminals[0].opened)
    await rig.passes(0.9)
    assert len(rig.terminals) == 1
    await rig.passes(0.2)
    await rig.until(lambda: len(rig.terminals) == 2 and rig.terminals[1].opened)
    for terminal in reversed(rig.terminals):
        rig.says("state=working", terminal)
    names = [(await start).row.name for start in (one, two)]
    assert names == ["the first", "the second"]
    prompts = {terminal.opened.argv[2]: terminal.opened.argv[3] for terminal in rig.terminals}
    assert {rig.its(row["key"]).raw["id"]: f"--prompt={row['name']}" for row in rig.rows()} == prompts


@app
async def test_a_start_that_fails_leaves_the_window_as_it_was(rig):
    """Its program ends at once: the reason in words, no row, nothing kept, and the pane where it was."""
    # Catches: a row that opens nothing; a person thrown out of the session they were in.
    rig.join()
    before = await rig.started()
    ran = rig.starts()
    await rig.until(lambda: len(rig.terminals) == 2 and rig.terminals[1].opened)
    rig.terminals[1].end(3)
    done = await ran
    assert done.row is None and "ended at once, with the code 3" in done.error
    await rig.passes(1)
    assert [row["key"] for row in rig.rows()] == [before] and rig.hub.view.selected == before
    assert rig.pane()["session"] == before and len(rig.held_store.files["madeup"]) == 1


@app
async def test_a_person_who_has_moved_on(rig):
    """They pick another session while one starts: it is in the list, and the pane stays where they are."""
    # Catches: a pane that jumps away from under a person who types.
    rig.join()
    first, second = await rig.started(), await rig.started()
    ran = rig.starts()
    await rig.until(lambda: len(rig.terminals) == 3 and rig.terminals[2].opened)
    await rig.do("select", session=first, open=True)
    rig.says("state=working")
    done = await ran
    assert done.row.key not in (first, second) and not done.selected
    assert rig.hub.view.selected == first and rig.pane()["session"] == first and len(rig.rows()) == 3


@app
async def test_a_terminal_that_cannot_be_opened(rig):
    """The program is gone: the pane says why, in words, and a click tries again."""
    # Catches: a card that names another CLI; an error nobody sees.
    rig.join()
    key = await rig.started()
    await rig.ends("stop", session=key)
    await rig.passes(0.3)
    assert rig.its(key).pid is None and rig.terminals[0].hung_up
    (rig.root / "bin" / "madeup").chmod(0o600)
    await rig.do("select", session=key, open=True)
    await rig.until(lambda: rig.pane()["card"] and rig.pane()["card"]["kind"] == "failed")
    card = rig.pane()["card"]
    assert card["opens"] and "madeup is not on the PATH" in card["lines"][0], card
    (rig.root / "bin" / "madeup").chmod(0o700)
    await rig.do("select", session=key, open=True)
    await rig.until(lambda: rig.pane()["kind"] == "attach")
    assert rig.pane()["session"] == key and len(rig.terminals) == 2


@app
async def test_an_arrow_passes_over_one_that_is_not_open(rig):
    """A session whose terminal is closed says so, in words that are true of it, and opens on a click alone."""
    # Catches: «not running» said of a session at work in its CLI's server; a terminal opened by an arrow.
    rig.join()
    key = await rig.started()
    await rig.ends("stop", session=key)
    await rig.do("select", session=key)
    await rig.passes(5)
    card = rig.pane()["card"]
    assert (card["kind"], card["opens"], len(rig.terminals)) == ("not_open", True, 1), card


@app
async def test_hidden_brought_back_and_forgotten(rig):
    """Hidden: its terminal is hung up, never signalled, and it is in the history. Brought back, it opens on its own id,
    as any other. Forgotten: nothing of it is kept."""
    # Catches: a program that runs on for a session nobody sees; one that comes back at the next start.
    rig.join()
    key = await rig.started()
    own = rig.its(key).raw["id"]
    await rig.passes(1)
    assert len(rig.held_store.files["madeup"]) == 1
    await rig.ends("hide", session=key)
    assert rig.rows() == [] and rig.terminals[0].hung_up and not rig.terminals[0].signalled
    past, = await rig.do("history")
    await rig.do("restore", session_id=past["session_id"])
    row, = rig.rows()
    assert row["key"] == key and not row["recorded"]
    await rig.until(lambda: rig.pane()["kind"] == "attach", step=0.1)
    assert rig.terminals[1].opened.argv[1:] == ("--session", own) and rig.pane()["session"] == key
    await rig.ends("hide", session=key)
    await rig.do("forget", session_id=past["session_id"])
    await rig.passes(1)
    assert await rig.do("history") == [] and rig.held_store.files["madeup"] == ()


@app
async def test_what_waits_is_told_once_and_a_turn_that_ended_is_ready(rig):
    """A notification when one waits for the person and they look elsewhere, none for the one they look at. «Ready» is
    said of a turn that ended, never of a session at rest."""
    # Catches: a person who is never called; one called for what is before their eyes; «ready» at every start.
    page, _ = rig.join()
    rig.terminal.report(page, "visible", True)
    first, second = await rig.started(), await rig.started()
    told = lambda: [event["key"] for event in rig.hub.state()["events"]]     # as the page reads them
    before = told()
    rig.says("state=blocked:kind=permission", rig.terminals[0])
    await rig.passes(0.3)
    assert told()[len(before):] == [first]
    rig.says("state=idle", rig.terminals[0])
    await rig.passes(0.3)
    assert not rig.its(first).ready
    rig.says("state=working", rig.terminals[0])
    await rig.passes(0.3)
    rig.says("state=done", rig.terminals[0])
    await rig.passes(0.3)
    assert not rig.its(first).ready                                          # it may go on
    await rig.passes(0.3)
    assert rig.its(first).ready and not rig.its(second).ready
    await rig.do("select", session=first, open=True)
    await rig.passes(1)
    assert not rig.its(first).ready                                          # looked at


@app
async def test_no_word_of_the_cli_is_written(rig):
    """What it calls a session, what it wants to run, what the person asked: shown, and in no file and no log."""
    # Catches: a private subject on the disk; a prompt in the log.
    rig.join()
    title, text = (base64.b64encode(word).decode() for word in (b"a private subject", b"rm -rf /private/folder"))
    await rig.started()
    key = await rig.started(prompt=None)
    rig.says(f"state=blocked:kind=permission:title={title}:msg={text}")
    await rig.passes(1)
    assert rig.its(key).name == "a private subject"
    await rig.do("rename", session=key, label="mine")
    await rig.ends("hide", session=key)
    await rig.passes(1)
    files = rig.adapters.record, rig.adapters.record.of("madeup"), rig.held_store, rig.log
    written = repr([vars(one) for one in files])
    assert "mine" in written and "private" not in written and "mend the bill" not in repr(rig.log.events)


def test_the_next_start(tmp_path):
    """The rows are there, none asleep, with their names and their pins; the one that worked and the one that was shown
    are open again, and the shown one is in the pane; the hidden one stays hidden."""
    # Catches: a session lost with the app; one drawn asleep, which nothing can wake; forty programs at a start.
    async def test():
        first = await HeldApp(tmp_path).begin()
        first.join()
        keys = [await first.started() for _ in range(4)]
        works, rests, hidden, shown = keys
        first.says("state=done", first.terminals[1])
        first.says("state=done", first.terminals[3])
        await first.ends("hide", session=hidden)
        await first.do("rename", session=rests, label="the old one")
        await first.do("select", session=shown, open=True)
        await first.passes(1)
        await first.end()
        assert all(one.hung_up and not one.signalled for one in first.terminals)
        again = HeldApp(tmp_path, first)
        again.hub.apply(lambda view: first.hub.view)                         # the selection, as the layout keeps it
        await again.begin()
        try:
            _, sink = again.join()
            for n in (1, 2):                                                 # one after the other, in one folder
                await again.until(lambda: len(again.terminals) == n and again.terminals[-1].opened)
                again.says("state=idle")
            await again.passes(1)
            then = again.clock.now()
            await again.until(lambda: again.pane()["kind"] == "attach", step=0.01)  # a moment after the read that told it
            assert again.clock.now() - then < 0.5                            # that read, no later one
            assert {row["key"] for row in again.rows()} == {works, rests, shown}
            assert not any(row.get("recorded") for row in again.rows()) and again.its(rests).label == "the old one"
            opened = {terminal.opened.argv[-1] for terminal in again.terminals}
            assert opened == {again.its(key).raw["id"] for key in (works, shown)}
            assert again.its(rests).pid is None and again.pane()["session"] == shown
            assert again.pane()["kind"] == "attach" and held_resets(sink) == [RESET]
        finally:
            await again.end()
    asyncio.run(test())


def test_a_start_that_cannot_read_what_was_kept(tmp_path):
    """The file of its sessions is there and cannot be read: the bar says so in words, what the person gave the sessions
    stays, and all is back once it can be read. A session started meanwhile is there as any other."""
    # Catches: an empty list where the sessions were; names and pins thrown away with it.
    async def test():
        first = await HeldApp(tmp_path).begin()
        key = await first.started()
        await first.do("rename", session=key, label="mine")
        await first.end()
        first.held_store.unmovable = "Permission denied"
        blind = await HeldApp(tmp_path, first).begin()
        await blind.passes(1)
        said = blind.hub.state()["rows_problem"]
        assert said["message"] == "Made up: what it kept of its sessions could not be read: Permission denied"
        assert blind.rows() == []
        new = await blind.started()
        assert [row["key"] for row in blind.rows()] == [new]
        await blind.end()
        first.held_store.unmovable = None
        again = await HeldApp(tmp_path, blind).begin()
        await again.passes(1)
        assert again.hub.state()["rows_problem"] is None and again.its(key).label == "mine"
        await again.end()
    asyncio.run(test())


def test_files_dropped_on_a_session(tmp_path):
    """Their paths are typed unless the program says that it waits for an answer: also into one that does not tell every
    question, since the page gives them as one paste, and also after a turn that failed."""
    # Catches: a name typed into a menu of answers; one refused for ever in a session that could take it.
    async def test():
        for text, waits in ((TEXT.replace("history", "waits = true\nhistory"), True), (TEXT, False)):
            (tmp_path / str(waits)).mkdir()                                  # an app of its own
            rig = await HeldApp(tmp_path / str(waits), text=text).begin()
            rig.join()
            await rig.started()
            rig.terminals[-1].emit(SCREEN)                                   # its input is there: no loader over it
            dropped = {"paths": ["/home/user/a plan.pdf"]}
            for word, ok in (("working", True), ("blocked:kind=question", False), ("done", True), ("error", True)):
                rig.says(f"state={word}")
                await rig.passes(0.3)
                answer = await rig.table.call("dropped", dropped, PAGE_CALLER)
                assert answer["ok"] is ok, (waits, word, answer)
                assert not ok or answer["result"] == {"texts": ["'/home/user/a plan.pdf' "]}
            assert b"plan" not in b"".join(rig.terminals[-1].fed)            # the page types it, nobody else
    asyncio.run(test())


def test_a_second_page_beside_a_session_attached_by_its_line(tmp_path):
    """The other kind of session, whose line is run in the pane: a page that comes later is told of it as before, and
    its program is asked nothing more."""
    # Catches: a widget that stops answering a program that nobody else answers.
    async def test():
        rig = Rig(tmp_path, [entry("0000000a")])
        await rig.sessions.poll_once()
        rig.join()
        await rig.table.call("select", {"session": "0000000a", "open": True}, PAGE_CALLER)
        told = list(rig.pty.sizes)
        _, late = rig.join(size=None)                                        # it tells no size of its own
        resets = [frame for frame in late.frames if frame["type"] == "reset"]
        assert resets == [{"type": "reset", "n": late.resets()[-1]}]
        assert got(late) == b"" and rig.pty.sizes == told
    asyncio.run(test())


def test_a_session_that_nothing_knows_any_more(tmp_path):
    """The file of its sessions is gone at the next start: so is the row, and it is not drawn asleep."""
    # Catches: a row that no click can open, kept for ever.
    async def test():
        first = await HeldApp(tmp_path).begin()
        await first.started()
        await first.end()
        first.held_store.files.clear()
        again = await HeldApp(tmp_path, first).begin()
        await again.passes(1)
        assert again.rows() == [] and again.hub.state()["rows_problem"] is None
        await again.end()
    asyncio.run(test())


def test_an_app_closed_while_it_starts(tmp_path):
    """Its terminals are still being opened again: no more come once it ends."""
    # Catches: a program that outlives the app that has just started it.
    async def test():
        first = await HeldApp(tmp_path).begin()
        for _ in range(4):
            await first.started()
        await first.end()
        again = await HeldApp(tmp_path, first).begin()
        await again.until(lambda: len(again.terminals) == 1 and again.terminals[0].opened)
        await again.passes(0.1)                                              # another one waits for its turn by now
        await again.end()
        await again.passes(30)
        assert len(again.terminals) == 1 and again.terminals[0].hung_up
    asyncio.run(test())


@app
async def test_a_start_that_nobody_wants_any_more_opens_no_terminal(rig):
    # Catches: a task given to a described CLI after the person has ended the leading that asked for it.
    def over():
        raise ValueError("the leading ended")
    with wanted_while(over):
        done = await rig.starts()
    assert done.row is None and "the leading ended" in done.error and not rig.terminals and not rig.rows()
