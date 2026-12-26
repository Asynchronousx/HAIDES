"""What a source of a described CLI (`usecases/held_source`) keeps, and how its terminals open and end. Would catch: a
session lost at a restart, one opened twice, a click that never answers, and a file that says what the programs said as
they ended.
"""
import asyncio                                                               # openings under way
import base64                                                                # how a program writes a word
from dataclasses import replace                                              # what is kept, a little different

import pytest                                                                # expected refusals

from ade.model.held.entry import Entry                                       # what is kept
from ade.model.session import WAITING_PERMISSION                             # what a row says of it
from ade.model.source import Start                                           # what a person starts
from ade.usecases import held_kept, held_source, pane_held                   # their bounds; what a click gets
from ade.usecases.held_source import CannotOpen                              # under test
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program
from tests.usecases.held_source_rig import FULL, LISTED, KEPT, Rig           # the source, and what is around it


def test_what_is_said_is_written_soon_and_once(tmp_path):
    """Five words in one moment are one change of the list and one write; without a new one, none. What stands in the
    file is enough to find the session after a crash."""
    # Catches: a disk written at every word; a session known only to an app that ended in order.
    async def test():
        rig = Rig(tmp_path)
        await rig.start()
        rig.tells(rig.program, "resume", "aaaaaaaa")
        for word in ("state=done", "state=working", "state=blocked:kind=permission", "state=done"):
            rig.says(word)                                                   # the last one after a question: at once
        changes = rig.changes
        await rig.passes(held_source.SOON_S)
        assert rig.changes == changes + 1 and rig.store.writes == []
        await rig.passes(held_kept.SAVE_S)
        assert len(rig.store.writes) == 1
        kept, = rig.store.files["madeup"]
        assert (kept.id, kept.state, kept.name, kept.begun) == ("aaaaaaaa", "done", "mend the bill", True)
        rig.says("state=done")
        await rig.passes(60)
        assert len(rig.store.writes) == 1
    asyncio.run(test())


def test_a_disk_that_refuses(tmp_path):
    """The session goes on; it is said once in the log, and written with the next word."""
    # Catches: an app that stops telling states because its disk was full for a moment.
    async def test():
        rig = Rig(tmp_path)
        await rig.start()
        rig.store.unwritable = "No space left on device"
        await rig.passes(1)
        assert rig.store.files == {} and rig.log.events[-1][1]["outcome"] == "not written"
        rig.store.unwritable = None
        rig.says("state=done")
        await rig.passes(1)
        assert [one.state for one in rig.store.files["madeup"]] == ["done"]
    asyncio.run(test())


def test_a_file_that_could_not_be_read(tmp_path):
    """Set aside: said, and a new one is begun. One that could not even be moved: nothing is written over it, neither at
    a word nor at the end."""
    # Catches: the only list of a person's sessions, taken away by the app that could not read it.
    async def test():
        aside, stuck = Rig(tmp_path), Rig(tmp_path)
        aside.store.set_aside, stuck.store.unmovable = "x: not JSON", "Permission denied"
        for rig in (aside, stuck):
            await rig.source.load()
            assert [event[0] for event in rig.log.events] == ["held.store"]
            await rig.start()
            await rig.passes(1)
            await rig.source.close()
        assert len(aside.store.writes) == 1 and stuck.store.writes == []
        read = await stuck.source.read_rows()
        assert len(read.rows) == 1 and read.missing.endswith("could not be read: Permission denied")  # in this run
        assert (await aside.source.read_rows()).missing is None              # there is nothing else any more
    asyncio.run(test())


def test_only_what_can_be_found_again_comes_back(tmp_path):
    """A session that ended before its id was known is gone at the next start; the others are as they were."""
    # Catches: a list that fills with rows that open nothing.
    async def test():
        rig = Rig(tmp_path)
        found = Entry("3" * 32, "/w", 8, state="working", begun=True, open=True)  # in its CLI's own view, by a person
        rig.store.files["madeup"] = (KEPT, Entry("1" * 32, "/w", 6, state="stopped"), Entry("2" * 32, "/w", 7), found)
        await rig.source.load()
        assert [row.key for row in await rig.rows()] == ["00000000", "33333333"]
        assert rig.source.last() == (("madeup/00000000", "done"),)           # only that one by itself
        await rig.source.close()
        left, found = (replace(one, open=False) for one in (KEPT, found))    # nobody opened them in this run
        assert rig.store.writes == [("madeup", (left, found))]
        next_one = Rig(tmp_path)
        next_one.store.files["madeup"] = (left, found)
        await next_one.source.load()
        assert next_one.source.last() == ()                                  # so the next one does not either
        await next_one.source.close()
        assert next_one.store.writes == []                                   # nothing is another than in the file
    asyncio.run(test())


def test_nothing_is_written_once_the_app_has_ended(tmp_path):
    """What the programs say as they end is not kept: the file holds what each session said while the app ran."""
    # Catches: a session at work that is «at rest» at the next start, and is not opened again.
    async def test():
        rig = Rig(tmp_path)
        await rig.start()
        await rig.passes(1)                                                  # written: nothing is on its way
        await rig.source.close()
        rig.says("state=done")
        await rig.views.end_all()
        await rig.passes(5)
        (_, (last,)), = rig.store.writes[-1:]
        assert (last.state, last.open) == ("working", True)
    asyncio.run(test())


def test_an_opening_called_off_as_its_waiter_is_ended(tmp_path):
    """The opening is broken off and who waits for it is ended, in whatever order the two come: it ends as asked, and
    only one that nobody ended says that the terminal was closed."""
    # Catches: an app that takes its own end for a failed opening, and goes on.
    async def test():
        for count in range(8):
            rig = Rig(tmp_path)
            rig.store.files["madeup"] = (KEPT,)
            await rig.source.load()
            row, = await rig.rows()
            rig.lines.gate = asyncio.Event()                                 # the server takes its time
            waits = asyncio.ensure_future(rig.source.view(row))
            await asyncio.sleep(0.01)
            closed = asyncio.ensure_future(rig.source.act("stop", row))
            for _ in range(count):
                await asyncio.sleep(0)
            asked = waits.cancel()                                           # False: it has ended by itself
            ended, _ = await asyncio.gather(waits, closed, return_exceptions=True)
            assert isinstance(ended, asyncio.CancelledError if asked else held_source.CannotOpen), (count, ended)
        assert not asked                                                     # both were seen
    asyncio.run(test())


def test_the_file_does_not_grow_for_ever(tmp_path, monkeypatch):
    """The sessions that said something last are kept, in their order."""
    # Catches: a file of years, written at every word.
    monkeypatch.setattr(held_kept, "KEPT_MAX", 2)

    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = tuple(Entry(str(n) * 32, "/w", n, f"{n}" * 8, at=float(-n)) for n in range(3))
        await rig.source.load()
        await rig.source.close()
        assert [one.started for one in rig.store.files["madeup"]] == [0, 1]
    asyncio.run(test())


def test_a_cli_that_signs_in_first_takes_nothing_away(tmp_path):
    """Opened again, it says for a moment that it needs a sign-in: until there is a word of now the row says what it
    said last, with its hour, and keeps it."""
    # Catches: a question that waits, drawn as answered, or written as «open», while its CLI starts.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (replace(KEPT, state="blocked", kind="permission"),)
        await rig.source.load()
        opening = asyncio.ensure_future(rig.source.again("00000000"))
        await rig.until(lambda: rig.ptys and rig.ptys[-1].opened)
        rig.says("state=blocked:kind=auth")
        assert await opening is not None
        await rig.passes(2)
        row = (await rig.rows())[0]
        assert (row.state, row.waiting_for) == ("blocked", WAITING_PERMISSION) and row.said_at
        assert rig.store.files["madeup"][0].state == "blocked"
        rig.says("state=working")
        row = (await rig.rows())[0]
        assert (row.state, row.said_at) == ("working", "")
    asyncio.run(test())


def test_an_opening_goes_on_when_the_pane_has_left(tmp_path):
    """A click opens a session, the person goes elsewhere while its server starts, and comes back: one terminal."""
    # Catches: a server whose start is broken off by every click elsewhere; two programs on one session.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"], rig.lines.gate = (KEPT,), asyncio.Event()  # its server answers when it is let
        await rig.source.load()
        row, = await rig.rows()
        left = asyncio.ensure_future(rig.source.view(row))
        await rig.until(lambda: rig.lines.ran)
        left.cancel()
        back = asyncio.ensure_future(rig.source.view(row))
        await asyncio.sleep(0.01)
        assert rig.ptys == [] and left.cancelled()
        rig.lines.gate.set()
        assert (await back) is rig.views.get("madeup/00000000") and len(rig.ptys) == 1
        assert await rig.source.view(row) is await back                      # and there it stays
    asyncio.run(test())


def test_one_that_cannot_be_opened(tmp_path):
    """Its program is gone, or it is not in the list any more; at a start of the app that is said in the log alone. The
    next click tries anew."""
    # Catches: a start of the app that ends with one broken session; a row that can never be opened again.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        row, = await rig.rows()
        path, rig.variables["PATH"] = rig.variables["PATH"], "/nowhere"
        with pytest.raises(CannotOpen, match="not on the PATH"):
            await rig.source.view(row)
        assert await rig.source.again(row.key) is None and await rig.source.again("gone") is None
        assert [event[0] for event in rig.log.events] == ["held.again"] * 2 and len(await rig.rows()) == 1
        rig.variables["PATH"] = path

        async def refused(*_):
            """Its folder is gone."""
            raise FileNotFoundError(2, "No such file or directory", "/work")
        rig.views._new_pty = lambda: (pty := FakePty(), setattr(pty, "open", refused))[0]
        with pytest.raises(FileNotFoundError):
            await rig.source.view(row)
        assert [one.key for one in await rig.rows()] == [row.key]            # it is not taken for one that never was
        rig.views._new_pty = rig.pty
        assert await rig.source.view(row)
        with pytest.raises(CannotOpen, match="no such session any more"):
            await rig.source.view(row.__class__(**{**vars(row), "key": "gone"}))
    asyncio.run(test())


def test_one_whose_last_program_does_not_end(tmp_path):
    """The program lives on after its terminal was closed. A click waits for it, and is answered in words when it takes
    too long: the row stays what it was, and a click after its end opens it."""
    # Catches: two programs on one session; a pane that says «attaching» for ever.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        row, = await rig.rows()
        await rig.source.view(row)
        rig.says("state=done")
        rig.ptys[0].survives_hangup, rig.ptys[0].pid = True, 70
        await rig.source.act("stop", row)
        left = await rig.rows()
        clicked = asyncio.ensure_future(pane_held.opened_or_card(rig.source, row))
        await rig.passes(0)                                                  # it waits from here on
        await rig.passes(9)
        assert not clicked.done() and len(rig.ptys) == 1
        await rig.passes(1)
        shown, card = await clicked
        assert shown is None and card["title"] == "Could not open it" and card["opens"]
        assert card["lines"] == ["the program in its last terminal has not ended yet (process 70): "
                                 "try again in a moment"]
        assert await rig.rows() == left and rig.views.count == 0
        rig.ptys[0].end(0)
        shown, card = await pane_held.opened_or_card(rig.source, row)
        assert card is None and rig.views.count == 1 and len(rig.ptys) == 2
    asyncio.run(test())


def test_nothing_is_looked_for_after_the_end(tmp_path):
    """A session whose id is found in its CLI's list, while the app ends: the list is not asked again."""
    # Catches: a program started by an app that is closing.
    async def test():
        rig = Rig(tmp_path, LISTED)
        await rig.start()
        rig.says(f"state=working:title={base64.b64encode(b'a title').decode()}")
        await rig.passes(1)
        await rig.source.close()
        asked = len(rig.lines.ran)
        assert rig.lines.ran[-1].argv == (rig.program, "list")
        await rig.passes(30)
        assert len(rig.lines.ran) == asked
    asyncio.run(test())


def test_a_session_taken_out_of_the_app(tmp_path):
    """Its terminal is hung up, and nothing of it is kept; the others stay. Its CLI is asked nothing."""
    # Catches: a session that cannot be got rid of; one that comes back at the next start.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        row = await rig.start()
        lines = len(rig.lines.ran)
        assert (await rig.act("delete", row)).code == 0
        assert [one.key for one in await rig.rows()] == ["00000000"] and len(rig.lines.ran) == lines
        assert rig.ptys[0].hung_up and not rig.ptys[0].signalled and rig.views.count == 0
        await rig.passes(1)
        assert [one.key for one in rig.store.files["madeup"]] == ["00000000"]
        assert (await rig.source.act("delete", row)).code == 0               # twice: it is gone, as asked
    asyncio.run(test())


def test_an_opening_that_a_person_calls_off(tmp_path):
    """Stopped or taken out while its server is still starting: no terminal comes after it, and who waited for one is
    told in words, not ended."""
    # Catches: a program that runs on for a session nobody has any more; a pane whose click never answers.
    async def test():
        for verb, left in (("stop", ["00000000"]), ("delete", [])):
            rig = Rig(tmp_path)
            rig.store.files["madeup"] = (KEPT,)
            await rig.source.load()
            row, = await rig.rows()
            rig.lines.gate = asyncio.Event()                                 # the server takes its time
            waits = asyncio.ensure_future(rig.source.view(row))
            await asyncio.sleep(0.01)
            assert (await rig.source.act(verb, row)).code == 0
            with pytest.raises(CannotOpen, match="closed before it was open"):
                await waits
            rig.lines.gate.set()
            await rig.passes(5)
            assert rig.ptys == [] and [one.key for one in await rig.rows()] == left
    asyncio.run(test())


def test_who_waits_for_a_terminal_can_be_ended(tmp_path):
    """The pane goes on to another session: its own wait ends as any other, and the opening goes on."""
    # Catches: an end of the app taken for a terminal that could not be opened.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        row, = await rig.rows()
        rig.lines.gate = asyncio.Event()
        waits = asyncio.ensure_future(rig.source.view(row))
        await asyncio.sleep(0.01)
        waits.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waits
        rig.lines.gate.set()
        await rig.until(lambda: rig.views.count == 1)
    asyncio.run(test())


def test_a_write_that_is_due_when_the_app_ends(tmp_path):
    """It is the one of the end: nothing is written once the terminals close."""
    # Catches: each terminal kept as one that a person had closed, so that none is opened again at the next start.
    async def test():
        rig = Rig(tmp_path)
        await rig.start()
        rig.tells(rig.program, "resume", "bbbbbbbb")                         # to be written in half a second
        await rig.source.close()
        await rig.views.end_all()
        await rig.passes(10)
        assert [(one.id, one.state, one.open) for one in rig.store.files["madeup"]] == [("bbbbbbbb", "working", True)]
    asyncio.run(test())


def test_the_end_of_the_app(tmp_path):
    """The last word is written before the terminals close, and what they say while they end is not kept, nor told; an
    opening under way is given up."""
    # Catches: a session that waited for a yes, kept as «at rest» because its program was closed with the app.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        await rig.start()
        rig.tells(rig.program, "resume", "bbbbbbbb")
        rig.says("state=blocked:kind=permission")
        rig.lines.gate = asyncio.Event()
        await rig.passes(10)                                                 # so that the server is asked again
        late = asyncio.ensure_future(rig.source.again("00000000"))
        await asyncio.sleep(0.01)
        write, changes = rig.store.write, rig.changes

        async def slow(*what) -> None:
            """A word comes while the file is written: it would be a second write, half a second later."""
            await write(*what)
            rig.says("state=idle")
        rig.store.write = slow
        await rig.source.close()
        rig.says("state=done")                                               # while the others are still written
        await rig.passes(10)
        await rig.views.end_all()
        kept = [(one.id, one.state) for one in rig.store.files["madeup"]]
        assert kept == [("aaaaaaaa", "done"), ("bbbbbbbb", "blocked")]
        assert rig.ptys[0].hung_up and not rig.ptys[0].signalled and len(rig.ptys) == 1
        assert await late is None and rig.changes == changes                 # its row keeps its last word
    asyncio.run(test())


CHOOSES = '[models]\nlist = ["models"]\nread = "lines"\nmodel = ["-m", "{model}"]\n'  # its CLI takes one at a start


@pytest.mark.parametrize("more, model, again", [
    ("forgets = true\n", "m-low", ("-m", "m-low", "resume", "aaaaaaaa")),    # as at the start
    ("forgets = true\n", None, ("resume", "aaaaaaaa")),                      # «Auto» is no choice
    ("", "m-low", ("resume", "aaaaaaaa")),                                   # it keeps the model by itself
])
def test_a_model_that_its_cli_forgets_is_given_again(tmp_path, more, model, again):
    """At the next start of the app the line that opens the session again names the model it was started with, and so
    does the line that a person copies. A CLI that lists it no more hears its name all the same."""
    # Catches: a session that comes back on its maker's dearer default, without a word.
    async def test():
        rig = Rig(tmp_path, FULL + CHOOSES + more)
        line = rig.source.start_line(Start("/work", "dark", "mend the bill", model=model))
        ran = asyncio.ensure_future(rig.source.run(line))
        await rig.until(lambda: rig.ptys and rig.ptys[-1].opened)
        rig.says("state=working")
        assert (await ran).code == 0
        rig.tells(rig.program, "resume", "aaaaaaaa")
        await rig.passes(60)
        await rig.source.close()
        after = Rig(tmp_path, FULL + CHOOSES + more)                         # the app's next start
        after.store.files = rig.store.files
        await after.source.load()
        row, = await after.rows()
        after.lines.prints[("models",)] = (0, "m-other\n")                   # its list has changed meanwhile
        after.source.models()
        await after.until(lambda: after.source.models(False).known)
        await after.source.view(row)
        assert tuple(after.ptys[-1].opened.argv[1:]) == again, after.ptys[-1].opened
        assert " ".join(again) in after.source.typed(row)
        await after.source.close()
    asyncio.run(test())
