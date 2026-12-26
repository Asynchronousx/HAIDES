"""What a stop does to a session of a described CLI that is at work or waits for a person (`usecases/held_stop`), over
terminals without a program: the turn is ended first, and what does not end is told and keeps its terminal. Would
catch: a session that says «stopped» while it goes on writing files.
"""
import asyncio                                                               # two stops at once
from dataclasses import replace                                              # a session kept in another state

from ade.model.source import Start                                           # a start without a word of work
from tests.usecases.held_source_rig import FULL, KEPT, Rig                   # a source with all around it made up

ESCAPE = b"\x1b"                                                             # what the made-up CLI's file names
KEYS = 'interrupt = ["\\u001b"]\n'                                           # its line there
LEAVES = FULL.replace(KEYS, KEYS + 'end_commands = "/stop"\n')               # a CLI that leaves commands running
KEYLESS = FULL.replace(KEYS, "")                                             # one whose file names no key
SERVER = FULL[FULL.index("[server]"):FULL.index("[account]")]                # what keeps its sessions


def deaf(pty, data: bytes) -> None:
    """A program that does nothing with what is typed."""


async def at_work(rig: Rig, id: "str | None" = "aaaaaaaa"):
    """A session at work whose CLI has told its id; None: it has not."""
    row = await rig.start()
    if id is not None:
        rig.tells(rig.program, "resume", id)
    return row


def test_the_turn_ends_before_the_terminal_closes(tmp_path):
    """At work, and while it waits for a person: the key is pressed, its terminal stays until its program says that it
    rests and has stood by it, and then it is hung up. The row rests, with that word."""
    # Catches: a terminal closed over a turn that goes on in the CLI's server; a row that says «working» afterwards.
    async def test():
        for word in ("state=working", "state=blocked:kind=permission", "state=blocked:kind=question", "state=blocked"):
            rig = Rig(tmp_path)
            row = await at_work(rig)
            rig.says(word)
            pressed = []
            rig.typed = lambda pty, data: pressed.append((data, pty.hung_up))
            acting = asyncio.ensure_future(rig.source.act("stop", row))
            await rig.passes(0)
            assert pressed == [(ESCAPE, False)], word
            rig.says("state=idle")
            await rig.passes(0.3)
            assert not acting.done() and not rig.ptys[0].hung_up             # it may go on yet
            await rig.until(acting.done, 0.05)
            assert acting.result().code == 0 and pressed == [(ESCAPE, False)]
            assert rig.ptys[0].hung_up and not rig.ptys[0].signalled and rig.views.count == 0
            left, = await rig.rows()
            assert (left.state, left.pid, left.waiting_for) == ("idle", None, None)
    asyncio.run(test())


def test_nothing_that_says_yes_is_ever_typed(tmp_path):
    """While a question waits the app types its keys, each by itself, and nothing else, however long that takes."""
    # Catches: a stop that allows the command it was meant to prevent; two keys in one write, which some take for one.
    async def test():
        two = FULL.replace('["\\u001b"]', '["\\u001b", "\\u0003"]')
        rig = Rig(tmp_path, two)
        row = await at_work(rig)
        rig.says("state=blocked:kind=permission")
        when = []
        rig.typed = lambda pty, data: when.append((data, round(rig.clock.monotonic() - began, 1)))
        began = rig.clock.monotonic()
        assert (await rig.act("stop", row)).code == 1
        assert {data for data, _ in when} == {b"\x1b", b"\x03"} and when[0] == (b"\x1b", 0.0)
        assert [data for data, _ in when] == [b"\x1b", b"\x03"] * (len(when) // 2) and when[1][1] >= 0.3
        assert when[2][1] - when[1][1] >= 1                                  # it had time to answer before the next try
    asyncio.run(test())


def test_a_turn_that_does_not_end_is_said(tmp_path):
    """The keys are pressed again and again for five seconds. Then the answer says so and what to do; the terminal stays
    as it is, the row says «working», and a delete keeps the session."""
    # Catches: «stopped» said of a session that goes on; work that no row shows.
    async def test():
        for verb in ("stop", "delete"):
            rig = Rig(tmp_path)
            rig.typed, row = deaf, await at_work(rig)
            began = rig.clock.monotonic()
            result = await rig.act(verb, row)
            assert 5 <= rig.clock.monotonic() - began < 6
            assert result.code == 1
            assert result.stderr == "Made up has not ended its turn within 5 s: end it in its terminal"
            assert len(rig.ptys[0].fed) > 2 and not rig.ptys[0].hung_up and rig.views.count == 1
            assert [one.state for one in await rig.rows()] == ["working"]
    asyncio.run(test())


def test_words_that_were_queued_start_no_turn_behind_it(tmp_path):
    """The first press ends a turn and the next one begins at once, with what the person had typed meanwhile: the key is
    pressed again. A rest of an instant between two steps is no end either."""
    # Catches: a stop that leaves the next turn running.
    async def test():
        rig = Rig(tmp_path)
        row, presses = await at_work(rig), []

        def typed(pty, data):
            presses.append(data)
            rig.says("state=idle", pty)
            if len(presses) < 3:                                             # two lines were waiting
                rig.clock.call_later(0.2, lambda: rig.says("state=working", pty))
        rig.typed = typed
        assert (await rig.act("stop", row)).code == 0 and presses == [ESCAPE] * 3
        assert rig.ptys[0].hung_up and (await rig.rows())[0].state == "idle"
        row = await at_work(rig, "bbbbbbbb")
        rig.typed = lambda pty, data: rig.says("state=idle", pty)
        rig.says("state=idle")                                               # for an instant, as it happens
        rig.clock.call_later(0.1, lambda: rig.says("state=working"))
        assert (await rig.act("stop", row)).code == 0 and rig.ptys[-1].fed == [ESCAPE]
        row = await at_work(rig, "cccccccc")
        rig.says("state=done")                                               # and here it has ended by itself
        assert (await rig.act("stop", row)).code == 0 and rig.ptys[-1].fed == []
        assert (await rig.rows())[-1].state == "done"
    asyncio.run(test())


def test_one_at_rest_is_closed_as_before(tmp_path):
    """A turn that has ended, one that failed, one that never began: nothing is typed and nothing is waited for."""
    # Catches: a key that empties the line a person was typing; a hide that takes a second for each session at rest.
    async def test():
        for word in ("idle", "done", "error"):
            rig = Rig(tmp_path, LEAVES)
            row = await at_work(rig)
            rig.says(f"state={word}")
            await rig.passes(1)
            assert (await rig.source.act("stop", row)).code == 0             # no time passes
            assert rig.ptys[0].fed == [] and rig.ptys[0].hung_up and len(rig.ptys) == 1
            assert (await rig.rows())[0].state == word
    asyncio.run(test())


def test_one_with_no_terminal_is_opened_to_be_ended(tmp_path):
    """Its last word was that it works or waits, and its terminal is closed: opened by its id, looked at once it has
    said what it does (some say «at rest» first), ended, and closed again. One that has ended by itself is not typed
    to."""
    # Catches: a delete that forgets a session whose server goes on with it.
    async def test():
        for state in ("working", "blocked"):
            for goes_on in (True, False):
                rig = Rig(tmp_path)
                rig.store.files["madeup"] = (replace(KEPT, state=state),)
                await rig.source.load()
                row, = await rig.rows()
                acting = asyncio.ensure_future(rig.source.act("delete", row))
                await rig.until(lambda: rig.ptys and rig.ptys[0].opened)
                assert rig.ptys[0].opened.argv[1:] == ("resume", "aaaaaaaa")
                await rig.passes(3)                                          # a busy computer: it takes that long
                assert not acting.done() and rig.ptys[0].fed == []
                rig.says("state=idle")
                await rig.passes(0.1)
                if goes_on:
                    rig.says("state=working")
                await rig.until(acting.done, 0.05)
                assert acting.result().code == 0 and rig.ptys[0].hung_up and await rig.rows() == ()
                assert rig.ptys[0].fed == ([ESCAPE] if goes_on else [])
    asyncio.run(test())


def test_one_that_is_being_opened_is_waited_for(tmp_path):
    """A click has asked for the terminal of a session at work, and its server takes its time: the stop waits for that
    one terminal, and ends the turn there. Nothing is called off."""
    # Catches: an opening called off, and the work with nobody to end it.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (replace(KEPT, state="working"),)
        await rig.source.load()
        row, = await rig.rows()
        rig.lines.gate = asyncio.Event()                                     # the server's answer
        clicked = asyncio.ensure_future(rig.source.view(row))
        await rig.passes(0)
        acting = asyncio.ensure_future(rig.source.act("stop", row))
        await rig.passes(0)
        rig.lines.gate.set()
        view = await clicked
        rig.says("state=working")
        await rig.until(acting.done, 0.05)
        assert acting.result().code == 0 and len(rig.ptys) == 1 and rig.ptys[0].fed == [ESCAPE] and view.hung
    asyncio.run(test())


def test_one_that_was_opened_and_says_nothing_yet_is_waited_for(tmp_path):
    """A click has opened the terminal of a session that was at work, and its program has not spoken: what it does now
    is awaited, for its last word is an old one."""
    # Catches: a terminal closed over a turn because its program was still starting.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (replace(KEPT, state="working"),)
        await rig.source.load()
        row, = await rig.rows()
        opened = asyncio.ensure_future(rig.source.view(row))
        await rig.until(opened.done)
        acting = asyncio.ensure_future(rig.source.act("stop", row))
        await rig.passes(2)
        assert not acting.done() and rig.ptys[0].fed == []
        rig.says("state=working")
        await rig.until(acting.done, 0.05)
        assert acting.result().code == 0 and rig.ptys[0].fed == [ESCAPE] and len(rig.ptys) == 1
    asyncio.run(test())


def test_one_that_waits_for_a_sign_in_is_closed(tmp_path):
    """Nobody is signed in, so there is no work to end, and the key does nothing there: closed at once, also in the
    first seconds of that word, which no row says yet. With its terminal closed there is nothing to look at."""
    # Catches: a session that cannot be stopped, for its sign-in never ends by a key.
    async def test():
        for seconds in (0.1, 4):
            rig = Rig(tmp_path)
            row = await at_work(rig)
            rig.says("state=idle")
            await rig.passes(1)
            rig.says("state=blocked:kind=auth")
            await rig.passes(seconds)
            assert (await rig.rows())[0].state == ("idle" if seconds < 3 else "blocked")
            assert (await rig.source.act("stop", row)).code == 0 and rig.ptys[0].fed == [] and rig.ptys[0].hung_up
            assert (await rig.source.act("delete", row)).code == 0 and len(rig.ptys) == 1 and await rig.rows() == ()
        rig = Rig(tmp_path)
        ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark", "mend the bill"))))
        await rig.until(lambda: rig.ptys and rig.ptys[0].opened)
        rig.says("state=blocked:kind=auth")                                  # its first word, and nothing before it
        await rig.until(ran.done, 0.5)
        assert (await rig.act("stop", (await rig.rows())[0])).code == 0 and rig.ptys[0].fed == []
    asyncio.run(test())


def test_one_that_cannot_be_looked_at_is_said(tmp_path):
    """Its last word was that it works, and nobody can say more: its CLI never told its id, its program is gone, it says
    nothing when it is opened again, or its program ends at once. The reason is said, and the session is kept."""
    # Catches: a session forgotten while it works; one that is never let go although its program cannot run any more.
    async def test():
        async def ends(rig, *words):
            """Deleted, its terminal given these words once it is open; what was said."""
            row, = await rig.rows()
            acting, count = asyncio.ensure_future(rig.source.act("delete", row)), len(rig.ptys)
            for _ in range(200):
                await rig.passes(0.05)
                if len(rig.ptys) > count and rig.ptys[-1].opened and words:
                    count, _ = len(rig.ptys), words[0](rig)
                if acting.done():
                    break
            return acting.result()
        was = "it was at work when its terminal was closed, and "
        for name, id, words, said in (
                ("no id", None, (), "Made up has not said what it is called there: open it and end it there"),
                ("gone", "aaaaaaaa", (), "it cannot be opened again: madeup is not on the PATH this app sees"),
                ("silent", "aaaaaaaa", (), "Made up has said nothing since: look at its terminal"),
                ("ends", "aaaaaaaa", (lambda rig: rig.ptys[-1].end(1),),
                 "Made up ends at once when it is opened again")):
            rig = Rig(tmp_path)
            rig.store.files["madeup"] = (replace(KEPT, state="working", id=id),)
            await rig.source.load()
            if name == "gone":
                rig.variables["PATH"] = "/nowhere"
            result = await ends(rig, *words)
            assert (result.code, result.stderr) == (127 if name == "gone" else 1, was + said), name
            assert [row.key for row in await rig.rows()] == [KEPT.key]
            assert rig.views.count == (1 if name == "silent" else 0)
        assert (await rig.source.act("delete", (await rig.rows())[0])).code == 0  # it rests now: nothing keeps it
        assert await rig.rows() == ()
    asyncio.run(test())


def test_a_cli_whose_file_names_no_key(tmp_path):
    """At work, or never heard of, it is not stopped, and the words say what a person can do; at rest it is closed. A
    session that lives in its terminal alone needs no key: it ends with it, and its row does not say that it works."""
    # Catches: «stopped» of a session that goes on, because nobody knew how to end it; a CLI without a server whose
    # sessions could not be stopped at all.
    async def test():
        rig = Rig(tmp_path, KEYLESS)
        row = await at_work(rig)
        result = await rig.source.act("stop", row)
        assert (result.code, result.stderr) == (1, "Made up is at work, and its file names no key that ends a turn: "
                                                   "end it in its terminal")
        assert rig.ptys[0].fed == [] and not rig.ptys[0].hung_up
        rig.says("state=clear")
        result = await rig.source.act("stop", row)
        assert result.code == 1 and result.stderr.startswith("Made up does not say whether it is at work, and its file")
        rig.says("state=working")
        rig.says("state=done")                                               # a moment ago: no row says it yet
        assert (await rig.act("stop", row)).code == 0 and rig.ptys[0].hung_up
        alone = Rig(tmp_path, KEYLESS.replace(SERVER, ""))
        row = await at_work(alone)
        assert row.ends_with_window and (await alone.source.act("stop", row)).code == 0 and alone.ptys[0].hung_up
        assert (await alone.rows())[0].state == "idle"
    asyncio.run(test())


def test_one_that_ends_with_its_terminal_is_always_closed(tmp_path):
    """The CLI's server does not run. The key is pressed all the same, so that what its turn has started can end in
    order; whether it helps or not the terminal is closed, and the row does not say that it works. One at rest says
    what it said."""
    # Catches: a session that cannot be stopped because its program does not listen; a row at work that has ended.
    async def test():
        rig = Rig(tmp_path, LEAVES)
        rig.lines.prints[("server", "status")], rig.outlive.code = (0, "stopped"), 1
        row = await rig.start(step=0.5)
        rig.tells(rig.program, "resume", "aaaaaaaa")
        for listens in (True, False):
            if not listens:
                row = await rig.start(step=0.5)
                rig.typed = deaf
            assert (await rig.act("stop", row)).code == 0
            assert ESCAPE in rig.ptys[-1].fed and rig.ptys[-1].hung_up and len(rig.ptys) == (1 if listens else 2)
        row = await rig.start(step=0.5)
        rig.says("state=done")
        await rig.passes(1)
        assert (await rig.source.act("stop", row)).code == 0
        assert [one.state for one in await rig.rows()] == ["idle", "stopped", "done"]  # no way back to the second one:
        #                                                                      it has no id; the third did its work
    asyncio.run(test())


def test_the_commands_a_turn_leaves_running_are_ended_too(tmp_path):
    """The CLI's own command for it is typed in a new terminal of the session, once that one rests, and sent a moment
    later; never in the old one, where a person's words may stand."""
    # Catches: a command that writes its files after the stop; a person's half sentence sent to a model.
    async def test():
        rig = Rig(tmp_path, LEAVES)
        row, typed = await at_work(rig), []

        def hears(pty, data):
            typed.append((rig.ptys.index(pty), data, rig.clock.monotonic()))
            rig.says("state=idle", pty)
        rig.typed = hears
        acting = asyncio.ensure_future(rig.source.act("stop", row))
        await rig.until(lambda: len(rig.ptys) == 2 and rig.ptys[1].opened, 0.05)
        assert rig.ptys[0].hung_up and rig.ptys[1].opened.argv[1:] == ("resume", "aaaaaaaa")
        opened = rig.clock.monotonic()
        rig.says("state=idle")
        await rig.until(acting.done, 0.05)
        assert acting.result().code == 0
        assert [(n, data) for n, data, _ in typed] == [(0, ESCAPE), (1, b"/stop"), (1, b"\r")]
        assert typed[1][2] - opened >= 0.5 and typed[2][2] - typed[1][2] >= 0.4
        assert rig.ptys[1].hung_up and rig.views.count == 0 and (await rig.rows())[0].state == "idle"
    asyncio.run(test())


def test_a_command_that_may_go_on_is_said(tmp_path):
    """The turn has ended, and the CLI's command could not be given: its id was never told, no new terminal opens, or
    that one is at work, silent, or takes the command for a prompt. The words name the command and where to type it."""
    # Catches: «stopped» of a session whose command goes on; a command typed into somebody's new turn.
    async def test():
        why = "its turn has ended, but a command of it may still run: type /stop in its terminal"
        for name in ("no id", "gone", "at work", "silent", "a prompt"):
            rig = Rig(tmp_path, LEAVES)
            row = await at_work(rig, None if name == "no id" else "aaaaaaaa")
            acting = asyncio.ensure_future(rig.source.act("delete", row))
            await rig.passes(0.1)                                            # the key is pressed
            if name == "gone":
                rig.variables["PATH"] = "/nowhere"
            elif name != "no id":
                await rig.until(lambda: len(rig.ptys) == 2 and rig.ptys[1].opened, 0.05)
                rig.typed = lambda pty, data: rig.says("state=working", pty) if name == "a prompt" else None
                if name != "silent":
                    rig.says("state=working" if name == "at work" else "state=idle")
            await rig.until(acting.done, 0.05)
            extra = " (madeup is not on the PATH this app sees)" if name == "gone" else ""
            assert (acting.result().code, acting.result().stderr) == (1, why + extra), name
            assert len(await rig.rows()) == 1 and rig.views.count == (0 if name == "gone" else 1)
            assert len(rig.ptys) == (1 if name in ("no id", "gone") else 2)  # no view of all its sessions is typed in
            assert (b"/stop" in rig.ptys[-1].fed) == (name == "a prompt") and b"/stop" not in rig.ptys[0].fed
    asyncio.run(test())


def test_two_stops_of_one_session_are_one(tmp_path):
    """A second one waits for the first and finds it done; a delete that comes with it still forgets."""
    # Catches: a key pressed twice for one stop, which some CLIs take for another one.
    async def test():
        rig = Rig(tmp_path)
        row = await at_work(rig)
        both = [asyncio.ensure_future(rig.source.act(verb, row)) for verb in ("stop", "delete")]
        await rig.until(lambda: all(one.done() for one in both), 0.05)
        assert [one.result().code for one in both] == [0, 0]
        assert rig.ptys[0].fed == [ESCAPE] and len(rig.ptys) == 1 and await rig.rows() == ()
    asyncio.run(test())


def test_one_whose_program_ended_at_work(tmp_path):
    """A person sent its turn to the background in the CLI's own way, and its window ended by itself: the row rests, as
    of any program that has ended. A delete looks at it first, and ends the turn. One that ended at rest is let go."""
    # Catches: work that no row shows, left behind by a delete.
    async def test():
        for word, looked in (("working", True), ("done", False)):
            rig = Rig(tmp_path)
            row = await at_work(rig)
            rig.says(f"state={word}")
            await rig.passes(1)
            rig.ptys[0].end(0)
            assert (await rig.rows())[0].state == ("idle" if looked else "done")
            acting = asyncio.ensure_future(rig.source.act("delete", row))
            if looked:
                await rig.until(lambda: len(rig.ptys) == 2 and rig.ptys[1].opened)
                rig.says("state=working")
            await rig.until(acting.done, 0.05)
            assert acting.result().code == 0 and await rig.rows() == ()
            assert len(rig.ptys) == (2 if looked else 1) and rig.ptys[-1].fed == ([ESCAPE] if looked else [])
    asyncio.run(test())


def test_one_that_ended_at_work_and_was_heard_again(tmp_path):
    """What it did when its program ended is not asked twice: a person has opened it again and it said that it rests, or
    its program ended at once and nobody can hear it. One with no way back, and one that nothing keeps, are over."""
    # Catches: a delete that opens a session for nothing, or that can never forget it.
    async def test():
        for name in ("rests", "ends at once", "no id", "alone"):
            rig = Rig(tmp_path)
            if name == "alone":
                rig.lines.prints[("server", "status")], rig.outlive.code = (0, "stopped"), 1
            row = await rig.start(step=0.5)
            if name != "no id":
                rig.tells(rig.program, "resume", "aaaaaaaa")
            rig.ptys[0].end(0)                                               # at work
            if name in ("rests", "ends at once"):
                clicked = asyncio.ensure_future(rig.source.view(row))
                await rig.until(clicked.done)
                if name == "rests":
                    rig.says("state=done")
                    await rig.passes(1)
                    await rig.views.close(f"madeup/{row.key}")
                else:
                    rig.ptys[1].end(1)
            count = len(rig.ptys)
            assert (await rig.source.act("delete", (await rig.rows())[0])).code == 0, name
            assert len(rig.ptys) == count and await rig.rows() == (), name
    asyncio.run(test())


def test_a_program_that_ends_at_the_key(tmp_path):
    """Its server may go on with the turn: that is said, and a second delete looks at the session again. A second key
    finds nobody."""
    # Catches: the end of a window taken for the end of its turn; a stop that fails over it.
    async def test():
        rig = Rig(tmp_path, FULL.replace('["\\u001b"]', '["\\u001b", "\\u001b"]'))
        rig.typed, row = lambda pty, data: pty.end(0), await at_work(rig)
        result = await rig.act("delete", row)
        assert result.code == 1
        assert result.stderr == "Made up ended before it said that its turn had: open the session again and look"
        acting = asyncio.ensure_future(rig.source.act("delete", row))
        await rig.until(lambda: len(rig.ptys) == 2 and rig.ptys[1].opened)
        rig.says("state=idle")
        await rig.until(acting.done, 0.05)
        assert acting.result().code == 0 and rig.ptys[1].fed == [] and await rig.rows() == ()
    asyncio.run(test())


def test_one_that_never_says_what_it_does(tmp_path):
    """Nobody can tell whether it works: the key is pressed once, and its terminal is closed."""
    # Catches: five seconds of keys for a program that would never answer; a program left as it was.
    async def test():
        rig = Rig(tmp_path)
        rig.typed, row = deaf, await at_work(rig)
        rig.says("state=clear")                                              # it takes back all it said
        await rig.passes(1)
        assert (await rig.rows())[0].state == "open"
        began = rig.clock.monotonic()
        assert (await rig.act("stop", row)).code == 0 and rig.ptys[0].fed == [ESCAPE] and rig.ptys[0].hung_up
        assert rig.clock.monotonic() - began < 1
        assert (await rig.source.act("delete", row)).code == 0 and len(rig.ptys) == 1 and await rig.rows() == ()
    asyncio.run(test())
