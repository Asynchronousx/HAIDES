"""«Attaching…» until the attach's first bytes,
through the real wiring of `launcher.build` with the fake list, the fake pty and the fake clock: once an attach's
pty is open the pushed terminal is `kind: attach`, `alive`, the row, and the card `attaching`; the card goes at the
pty's first bytes, or after `LOADER_MAX_S` (3 s) on the clock with none; an older pty's bytes do not clear it; a note
put meanwhile stays; a pty that ends before any byte shows what an ended attach shows. The page that types is given the
session only once it has that pty's number: until then its bytes are dropped. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two live rows
FIRST = b"\x1b[0m"                                                           # a pty's first bytes (a mode, nothing drawn)


def pane(rig) -> tuple:
    """The pushed terminal: (kind, alive, session, the card's kind or None, the note)."""
    t = rig.hub.state()["terminal"]                                          # as every page draws it
    return t["kind"], t["alive"], t["session"], t["card"] and t["card"]["kind"], t["note"]


async def clicked(rig, key: str) -> None:
    """A click on the row `key`: attached at once (`select … now`)."""
    await rig.table.call("select", {"session": key, "now": True}, PAGE_CALLER)  # as a click sends it


async def ready(tmp_path) -> Rig:
    """Two live rows listed and a page open."""
    rig = Rig(tmp_path, [entry(A), entry(B)])                                # both running
    await rig.sessions.poll_once()                                           # listed
    rig.join()                                                               # a page: an attach may happen
    return rig                                                               # for the case


def test_the_card_stays_over_the_open_pty_until_its_first_bytes(tmp_path):
    # Catches: the widget shown blank between the attach's open and its first bytes, or a
    # card that stays once the session has drawn.
    async def body():
        rig = await ready(tmp_path)
        await clicked(rig, A)                                                # the pty opens
        opened = pane(rig)                                                   # before any byte
        await rig.clock.advance(2.0)                                         # time passes, nothing written
        held = pane(rig)
        rig.pty.emit(FIRST)                                                  # its first bytes
        return opened, held, pane(rig)
    opened, held, drawn = asyncio.run(body())
    assert opened == ("attach", True, A, "attaching", None) and held == opened
    assert drawn == ("attach", True, A, None, None)                          # the widget, nothing else changed


def test_a_silent_pty_shows_the_widget_after_three_seconds(tmp_path):
    # Catches: a loader that never ends on a session that writes nothing at its attach.
    async def body():
        rig = await ready(tmp_path)
        await clicked(rig, A)                                                # the pty opens, says nothing
        await rig.clock.advance(2.99)                                        # under the bound
        before = pane(rig)
        await rig.clock.advance(0.01)                                        # 3 s
        return before, pane(rig)
    before, after = asyncio.run(body())
    assert before == ("attach", True, A, "attaching", None)
    assert after == ("attach", True, A, None, None)                          # the widget, blank as the pty is


def test_an_older_ptys_bytes_do_not_end_the_newer_loader(tmp_path):
    # Catches: the previous session's late output taken as the new attach's first bytes (its card gone while its own
    # pty has drawn nothing).
    async def body():
        rig = await ready(tmp_path)
        await clicked(rig, A)                                                # A's pty
        first = rig.pty                                                      # kept
        await clicked(rig, B)                                                # A's closes, B's opens
        first.emit(FIRST, late=True)                                         # a chunk of A's, already read
        late = pane(rig)
        await rig.clock.advance(3.0)                                         # A's timer would have fired too
        return late, pane(rig)
    late, bound = asyncio.run(body())
    assert late == ("attach", True, B, "attaching", None)                    # B's loader stays
    assert bound == ("attach", True, B, None, None)                          # until B's own bound


def test_a_note_put_meanwhile_stays_and_an_end_before_any_byte_is_an_ended_attach(tmp_path):
    # Catches: the loader's end wiping a note said meanwhile (a second client's), or a pty that ended before any
    # byte left under «Attaching…» instead of saying that it ended.
    async def body():
        rig = await ready(tmp_path)
        await clicked(rig, A)                                                # the pty opens
        rig.terminal.note("made-up note of a second client")                 # said meanwhile
        rig.pty.emit(FIRST)                                                  # its first bytes
        noted = pane(rig)
        await clicked(rig, B)                                                # another attach
        rig.pty.end(1)                                                       # it ends before any byte
        return noted, pane(rig)
    noted, ended = asyncio.run(body())
    assert noted == ("attach", True, A, None, "made-up note of a second client")  # the card went, the note stayed
    assert ended == ("attach", False, B, None, "the attach ended: ↵ attaches again")  # as an ended attach shows


async def slow_page(tmp_path) -> "tuple[Rig, int, Sink]":
    """A page that has the keys and acknowledges by hand, with A in the pane; its number, and what it is sent."""
    rig = Rig(tmp_path, [entry(A), entry(B)])                                # both running
    await rig.sessions.poll_once()                                           # listed
    page, sink = rig.join(Sink(auto=False))
    rig.terminal.report(page, "input", True)                                 # the person pressed something there
    await clicked(rig, A)
    rig.pty.emit(FIRST)                                                      # A has drawn
    rig.terminal.acknowledge(page, sink.resets()[-1])                        # and the page is clear for it
    return rig, page, sink


def test_the_loader_stays_until_the_page_that_types_is_clear_for_the_new_pty(tmp_path):
    # Catches: finding F5: the push that shows the session overtakes the pty's own frame, which comes over another
    # socket; the page types what the person typed under the loader, and it is dropped without a word.
    async def body():
        rig, page, sink = await slow_page(tmp_path)
        first, told = pane(rig), len(sink.resets())
        await clicked(rig, B)
        rig.pty.emit(FIRST)                                                  # B has drawn, its frame is on the way
        drawn = pane(rig)
        close, opened = sink.resets()[told:]                                 # A's end, then B's pty
        rig.terminal.acknowledge(page, close)
        cleared = pane(rig)                                                  # that was the old one's
        rig.terminal.acknowledge(page, opened)
        given = pane(rig)
        rig.terminal.send_input(page, b"please")                             # as the page types once no card stands
        return first, drawn, cleared, given, rig.pty.fed
    first, drawn, cleared, given, fed = asyncio.run(body())
    assert first == ("attach", True, A, None, None)
    assert drawn == cleared == ("attach", True, B, "attaching", None)
    assert given == ("attach", True, B, None, None) and fed == [b"please"]


def test_a_page_that_never_answers_holds_the_loader_no_longer_than_a_silent_pty(tmp_path):
    # Catches: a loader for ever over a session that has drawn, with a page that sleeps; one held back by a page that
    # does not type.
    async def body():
        rig, _page, _sink = await slow_page(tmp_path)
        await clicked(rig, B)
        rig.pty.emit(FIRST)
        await rig.clock.advance(2.99)
        before = pane(rig)
        await rig.clock.advance(0.01)                                        # 3 s
        after, (other, _its) = pane(rig), rig.join()                         # a page that answers at once
        rig.terminal.report(other, "input", True)                            # it types from here on
        await clicked(rig, A)
        rig.pty.emit(FIRST)
        return before, after, pane(rig)
    before, after, others = asyncio.run(body())
    assert before == ("attach", True, B, "attaching", None) and after == ("attach", True, B, None, None)
    assert others == ("attach", True, A, None, None)                         # the sleeping page holds nothing
