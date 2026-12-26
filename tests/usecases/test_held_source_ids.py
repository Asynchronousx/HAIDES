"""How a source of a described CLI (`usecases/held_source`) learns what its CLI calls a session: told in its terminal,
found in its list, or picked in its own view. Would catch: two rows that go by one session, one session in two rows, and
a row that opens another one's conversation.
"""
import asyncio                                                               # openings under way
import base64                                                                # how a program writes a word
from dataclasses import replace                                              # what is kept, without its id

import pytest                                                                # expected refusals

from ade.model.held.entry import Entry                                       # what is kept
from ade.model.path_form import WINDOWS                                      # how a system writes a path
from ade.usecases.held_source import CannotOpen                              # under test
from tests.usecases.held_source_rig import FULL, LEAST, LISTED, KEPT, Rig    # the source, and what is around it

LINE = "aaaaaaaa  kept\n"                                                    # the list has this one
OWN = FULL.replace("start = []", 'start = ["--session", "{id}"]').replace('"report"', '"ours"').replace(
    '["--", "{prompt}"]', '["--session", "{id}", "--prompt={prompt}"]') + 'told = "{hex:8}"\n'  # it takes our id, and
#                                                                              names the session at work in a terminal


def test_an_id_is_taken_from_a_signed_line_of_the_app_s_own_form(tmp_path):
    """With it the row can be opened again, in the folder that was told. A line of another form, or not signed, changes
    nothing."""
    # Catches: a text on the screen that sends the row to another conversation.
    async def test():
        rig = Rig(tmp_path)
        row = await rig.start()
        rig.tells(rig.program, "resume", "--last")
        rig.tells(rig.program, "exec", "aaaaaaaa")
        rig.ptys[-1].emit(b"\x1b]7577;pid=7:time=1:argv=eA==,cmVzdW1l,YWFhYWFhYWE=:mac=" + b"0" * 64 + b"\x07")
        assert (await rig.rows())[0].raw["id"] is None and not rig.views.get(f"madeup/{row.key}").kept
        rig.tells(rig.program, "resume", "aaaaaaaa", cwd="/work/tree")
        told = (await rig.rows())[0]
        assert (told.raw["id"], told.cwd, told.key) == ("aaaaaaaa", "/work/tree", row.key)
        assert rig.views.get(f"madeup/{row.key}").kept
    asyncio.run(test())


def test_of_two_programs_in_one_place_the_later_one_counts(tmp_path):
    """The script that started the CLI has started it anew: what the second one says is so, not what the first said."""
    # Catches: a row that is opened again on the session its terminal had shown before.
    async def test():
        rig = Rig(tmp_path)
        await rig.start()
        rig.tells(rig.program, "resume", "aaaaaaaa", pid=7)
        rig.tells(rig.program, "resume", "bbbbbbbb", pid=8)
        assert (await rig.rows())[0].raw["id"] == "bbbbbbbb"
    asyncio.run(test())


def test_a_folder_a_cli_tells_is_in_the_app_s_own_form(tmp_path):
    """On the system that writes a path in several ways, a row's folder is written in the one way of the app."""
    # Catches: one folder in two groups of the list; a folder that is refused because of how it is written.
    async def test():
        rig = Rig(tmp_path, host=WINDOWS)
        await rig.start()
        rig.tells("madeup", "resume", "aaaaaaaa", cwd="c:\\work\\tree")
        told = (await rig.rows())[0]
        assert (told.raw["id"], told.cwd) == ("aaaaaaaa", "C:/work/tree")
    asyncio.run(test())


def test_without_its_id_it_opens_the_cli_s_own_view(tmp_path):
    """The person finds the session there, and from then on its row has the id. A CLI without such a view says why it
    cannot be opened."""
    # Catches: a session that worked, and that nobody can reach any more.
    async def test():
        rig, least = Rig(tmp_path), Rig(tmp_path, LEAST)
        for one in (rig, least):
            one.store.files["madeup"] = (Entry("1" * 32, "/work", 6, state="working", begun=True),)
            await one.source.load()
        row, = await rig.rows()
        await rig.source.view(row)
        assert rig.ptys[0].opened.argv == (rig.program, "overview")
        rig.says("state=idle")
        rig.tells(rig.program, "resume", "aaaaaaaa")
        assert [(one.key, one.raw["id"]) for one in await rig.rows()] == [(row.key, "aaaaaaaa")]
        with pytest.raises(CannotOpen, match="has not said what this session is called there"):
            await least.source.view(row)
    asyncio.run(test())


def test_a_turn_that_is_read_in_one_piece_still_says_whose_it_is(tmp_path):
    """A CLI names the session it shows while that one works, and takes the name back at the end; on a busy computer all
    of it can be read at once. The row follows, and an overview becomes a row. Of two that were named at once nobody can
    say which is shown, also when they end one after the other."""
    # Catches: a row that still opens the conversation its terminal has left, because its turn was read in one piece.
    whole = "state=working", "id={0}:state=working", "state=done", "id={0}:state=clear"

    async def test():
        rig = Rig(tmp_path, OWN)

        def reads(*words: str, id: str = "") -> None:
            """The last terminal's program has written all of this since the last look."""
            rig.ptys[-1].emit("".join(f"\x1b]7501;{word.format(id)}\x07" for word in words).encode())
        row = await rig.start()
        mine = row.raw["id"]
        reads(*whole, id="bbbbbbbb")
        assert (await rig.rows())[0].raw["id"] == "bbbbbbbb" != mine
        assert rig.views.get(f"madeup/{row.key}").named == ("bbbbbbbb",)     # taken back, and still the last one
        reads(*whole, id="cccccccc")
        assert (await rig.rows())[0].raw["id"] == "cccccccc"
        reads("id={0}:state=working", "id=dddddddd:state=working", "id={0}:state=clear", "id=dddddddd:state=clear",
              "state=done", id="99999999")                                   # its own name comes before a part's
        assert (await rig.rows())[0].raw["id"] == "99999999"
        reads(*whole, id="cccccccc")
        reads("state=working", "id=cccccccc:state=working", "id=dddddddd:state=working")
        reads("id=cccccccc:state=clear", "id=dddddddd:state=clear", "state=done")
        assert (await rig.rows())[0].raw["id"] == "cccccccc"
        seen = await rig.source.overview("/work")
        rig.says("state=idle")
        reads(*whole, id="eeeeeeee")
        assert rig.source.became(seen.key) == seen.key
        assert [one.raw["id"] for one in await rig.rows()] == ["cccccccc", "eeeeeeee"]
    asyncio.run(test())


def test_an_overview_and_the_rows_it_makes(tmp_path):
    """It is no row, nor written, while nobody knows what it shows. When the id it tells is another row's, it is that
    row and none of its own; else it is one. A row it has made goes on by itself."""
    # Catches: one conversation twice in the list; a row of an overview that shows no session.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        seen = await rig.source.overview("/work")
        view = rig.views.get(f"madeup/{seen.key}")
        rig.says("state=idle")
        assert [row.key for row in await rig.rows()] == ["00000000"] and view.passing
        assert rig.source.became(seen.key) is None
        rig.tells(rig.program, "resume", "aaaaaaaa")                         # the one that is kept
        assert [row.key for row in await rig.rows()] == ["00000000"] and view.passing
        assert rig.source.became(seen.key) == "00000000"
        rig.tells(rig.program, "resume", "bbbbbbbb")                         # and on to one that is new
        assert rig.source.became(seen.key) == seen.key and len(await rig.rows()) == 2
        rig.says("state=working")                                            # which it stays, whatever it says next
        assert rig.source.became(seen.key) == seen.key
        rig.tells(rig.program, "resume", "aaaaaaaa")                         # back: its own row stays what it is
        assert [row.raw["id"] for row in await rig.rows()] == ["aaaaaaaa", "bbbbbbbb"] and not view.passing
    asyncio.run(test())


@pytest.mark.parametrize("last", [("done", "id"), ("id", "done")])
@pytest.mark.parametrize("id, rows", [("aaaaaaaa", ["aaaaaaaa"]), ("bbbbbbbb", ["aaaaaaaa", "bbbbbbbb"])])
def test_a_session_picked_at_work_is_known_at_the_end_of_its_turn(tmp_path, last, id, rows):
    """As Codex tells it. Until then the list has no second row, and its terminal stays open though the person went on
    to another one. Then it is the row that was there, whose terminal goes; or a new one, whose terminal stays."""
    # Catches: one conversation in two rows for as long as a turn takes; a session at work that is in no row and in no
    # terminal either.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        seen = await rig.source.overview("/work")
        view = rig.views.get(f"madeup/{seen.key}")
        rig.says("state=idle")
        rig.says("state=working")                                            # picked, and nothing says which it is
        assert [row.key for row in await rig.rows()] == ["00000000"] and rig.source.became(seen.key) is None
        await rig.passes(60)                                                 # nobody looks at it
        assert rig.views.get(view.key) is view and len(await rig.rows()) == 1
        for one in last:                                                     # in one moment, in either order
            rig.says("state=done") if one == "done" else rig.tells(rig.program, "resume", id)
        assert [row.raw["id"] for row in await rig.rows()] == rows
        assert rig.source.became(seen.key) == ("00000000" if len(rows) == 1 else seen.key)
        await rig.passes(60)
        assert rig.views.get(view.key) is (None if len(rows) == 1 else view)
    asyncio.run(test())


def test_a_session_picked_at_work_that_is_never_known(tmp_path):
    """Its turn ends and its program tells no id: it is nobody's, and its terminal goes once the person has left it. A
    CLI whose file says that it has no ids is asked for none: what works there is a row at once."""
    # Catches: a terminal that stays open for ever and that no row leads to; a CLI whose sessions are never listed.
    async def test():
        rig = Rig(tmp_path)
        seen = await rig.source.overview("/work")
        rig.says("state=working")
        rig.says("state=done")
        await rig.passes(60)
        assert await rig.rows() == () and rig.views.count == 0 and rig.source.became(seen.key) is None
        told = 'resume = ["resume", "{id}"]\n', '"report"\nshape = "{hex:8}"'
        rig = Rig(tmp_path, FULL.replace(told[0], "").replace(told[1], '"none"'))
        seen = await rig.source.overview("/work")
        rig.says("state=idle")
        assert await rig.rows() == ()
        rig.says("state=working")
        assert [row.key for row in await rig.rows()] == [seen.key] and rig.source.became(seen.key) == seen.key
    asyncio.run(test())


def test_a_session_picked_that_waits_for_the_person_is_a_row_at_once(tmp_path):
    """Though nobody knows which it is: somebody has to answer it. It stays one when it goes on, and joins the row that
    it had already as soon as its id is told. A CLI that asks for a sign-in shows no session yet."""
    # Catches: an approval that waits for hours, and nothing in the list that says so; two rows of it for ever.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["madeup"] = (KEPT,)
        await rig.source.load()
        seen = await rig.source.overview("/work")
        view = rig.views.get(f"madeup/{seen.key}")
        rig.says("state=blocked:kind=auth")
        await rig.passes(5)
        assert view.said.state == "blocked" and len(await rig.rows()) == 1 and view.passing
        rig.says("state=working")                                            # somebody is, and has picked one
        for said, state in (("blocked:kind=permission", "blocked"), ("working", "working")):  # until it is answered
            rig.says(f"state={said}")
            assert [(row.key, row.state) for row in await rig.rows()] == [("00000000", "done"), (seen.key, state)]
            assert not view.passing and rig.source.became(seen.key) == seen.key
        rig.says("state=done")
        rig.tells(rig.program, "resume", "aaaaaaaa")
        assert [row.key for row in await rig.rows()] == ["00000000"] and view.passing
        assert rig.source.became(seen.key) == "00000000"
    asyncio.run(test())


def test_an_overview_that_is_closed_leaves_nothing(tmp_path):
    """Nor does one that did not open."""
    # Catches: an empty row for every look at the CLI's own list.
    async def test():
        rig = Rig(tmp_path)
        for survives in (False, True):                                       # its program may take its time to end
            seen = await rig.source.overview("/work")
            rig.ptys[-1].survives_hangup = survives
            await rig.source.act("stop", seen)
            assert await rig.rows() == () and rig.views.count == 0 and rig.source._picks == {}
        rig.variables["PATH"] = "/nowhere"
        with pytest.raises(CannotOpen):
            await rig.source.overview("/work")
        assert rig.source._picks == {}
        await rig.source.close()
        assert rig.store.writes == []
    asyncio.run(test())


def test_a_row_whose_terminal_shows_one_of_several(tmp_path):
    """The terminal went on to a session whose title two others have: the row keeps no id, and is not closed by the app.
    Closed and opened again it is looked for again, though it tells the same title."""
    # Catches: a row that opens the conversation its terminal has left.
    async def test():
        rig = Rig(tmp_path, LISTED)
        rig.store.files["madeup"] = (KEPT,)
        rig.lines.prints[("list",)] = (0, "aaaaaaaa  mend\nbbbbbbbb  same\ncccccccc  same\n")
        await rig.source.load()
        row, = await rig.rows()
        view, same = await rig.source.view(row), base64.b64encode(b"same").decode()
        assert view.kept
        rig.says(f"state=working:title={same}")
        await rig.passes(0)
        await rig.passes(5)
        await rig.passes(5)
        assert (await rig.rows())[0].raw["id"] is None and not view.kept
        assert (await rig.act("stop", row)).code == 0
        rig.lines.prints[("list",)] = (0, "aaaaaaaa  mend\nbbbbbbbb  same\n")
        await rig.source.view(row)
        rig.says(f"state=idle:title={same}")
        await rig.passes(0)
        await rig.passes(5)
        await rig.passes(5)
        assert (await rig.rows())[0].raw["id"] == "bbbbbbbb"
    asyncio.run(test())


def test_a_new_session_is_never_an_old_one_of_its_title(tmp_path):
    """The list has the one of yesterday with the same words, and the new one some seconds later."""
    # Catches: a row of today that opens the conversation of yesterday, because the list lagged behind.
    async def test():
        rig = Rig(tmp_path, LISTED)
        old, both = "aaaaaaaa  mend\n", "aaaaaaaa  mend\nbbbbbbbb  mend\n"
        rig.lines.prints[("list",)] = [(0, listed) for listed in (old, old, old, both, both)]
        await rig.start()
        rig.says(f"state=working:title={base64.b64encode(b'mend').decode()}")
        for _ in range(9):
            await rig.passes(2)
        assert (await rig.rows())[0].raw["id"] == "bbbbbbbb"
    asyncio.run(test())


def test_what_was_listed_before_is_known_though_the_last_program_ends_late(tmp_path):
    """A row nobody knows the id of is closed and opened at once, on the CLI's own view, while the program of its last
    terminal is still ending. A session started there has the title of an older one, and is told from it."""
    # Catches: what was looked up for the new terminal, forgotten with the old one.
    async def test():
        rig = Rig(tmp_path, LISTED)
        rig.store.files["madeup"] = (replace(KEPT, id=None),)
        rig.lines.prints[("list",)] = (0, "aaaaaaaa  mend\n")
        await rig.source.load()
        row, = await rig.rows()
        await rig.source.view(row)
        rig.ptys[0].close_gate = asyncio.Event()                             # it takes its time
        closing = asyncio.ensure_future(rig.source.act("stop", row))
        await rig.until(lambda: rig.views.count == 0)
        opening = asyncio.ensure_future(rig.source.view(row))
        await rig.passes(1)
        assert len(rig.ptys) == 1                                            # never two programs on one row
        rig.ptys[0].close_gate.set()
        await asyncio.gather(closing, opening)
        rig.lines.prints[("list",)] = (0, "aaaaaaaa  mend\nbbbbbbbb  mend\n")
        rig.says(f"state=working:title={base64.b64encode(b'mend').decode()}")
        for _ in range(3):
            await rig.passes(5)
        assert (await rig.rows())[0].raw["id"] == "bbbbbbbb"
    asyncio.run(test())


def test_a_row_without_its_id_is_looked_up_by_its_own_words(tmp_path):
    """The app ended before the id was known. The list of its CLI has one session of that name which no other row goes
    by: that one is opened. The CLI's own view opens where the list has several, has none, or does not answer."""
    # Catches: a new conversation that takes the row of an old one, whose own is out of reach from then on.
    async def test():
        for listed, ids, argv in ((LINE + "bbbbbbbb  kept\n", ("aaaaaaaa", None), ("resume", "bbbbbbbb")),
                                  ("cccccccc  another\n", (None,), ("overview",)),
                                  (LINE + "bbbbbbbb  kept\n", (None,), ("overview",)),
                                  (LINE, ("aaaaaaaa", None), ("overview",)),
                                  (None, (None,), ("overview",))):
            rig = Rig(tmp_path, LISTED)
            rig.store.files["madeup"] = tuple(replace(KEPT, session=str(n) * 32, id=id) for n, id in enumerate(ids))
            rig.lines.prints[("list",)] = (1, "it failed") if listed is None else (0, listed)
            await rig.source.load()
            row = (await rig.rows())[-1]
            assert (row.raw["id"], row.nameless) == (None, True)
            await rig.source.view(row)
            row = next(one for one in await rig.rows() if one.key == row.key)
            assert rig.ptys[-1].opened.argv == (rig.program, *argv), listed
            assert (row.raw["id"], row.nameless) == (argv[1] if len(argv) == 2 else None, False)  # it is open
    asyncio.run(test())


def test_an_overview_of_a_cli_that_lists(tmp_path):
    """The session picked there works: it is no row until the list has said which it is, or that nobody can say."""
    # Catches: a second row, for a moment, of a session that is in the list already.
    async def test():
        for listed, ids, does in (("aaaaaaaa  t\n", ["aaaaaaaa"], "working"),
                                  ("aaaaaaaa  t\n", ["aaaaaaaa"], "blocked:kind=permission"),  # asked for all the same
                                  ("bbbbbbbb  t\n", ["aaaaaaaa", "bbbbbbbb"], "working"),
                                  ("bbbbbbbb  t\ncccccccc  t\n", ["aaaaaaaa", None], "working")):
            rig = Rig(tmp_path, LISTED)
            rig.store.files["madeup"] = (KEPT,)
            rig.lines.prints[("list",)] = (0, listed)
            await rig.source.load()
            seen = await rig.source.overview("/work")
            rig.says(f"state={does}:title={base64.b64encode(b't').decode()}")
            assert len(await rig.rows()) == 1 and rig.source.became(seen.key) is None
            await rig.passes(0)
            await rig.passes(5)
            await rig.passes(5)
            assert [row.raw["id"] for row in await rig.rows()] == ids
            assert rig.source.became(seen.key) == ("00000000" if len(ids) == 1 else seen.key)
    asyncio.run(test())
