"""A pane with no terminal is a card, and holds nothing of another session.
On the rig: every reset carries a number no earlier reset carried, a close that ends a pty
clears every page's widget at once, and the pane's part of the tree says what it shows: a pty, or a card.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the start sequence
from ade.model.view import select                                            # the selection
from ade.usecases.lifecycle import UNLISTED                                  # a launch after which nothing is listed
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from ade.usecases.terminal_types import NOTE_ENDED                           # the note beside an ended attach
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes
from tests.usecases.test_notes_words import GONE, GoneRig                    # a pty whose folder is gone
from tests.start_choice import CHOICE                                        # every start's model and effort

A, ASLEEP = "0000000a", "0000000b"                                           # a live session; one with no process
ELSEWHERE = "sid:00000000-0000-4000-8000-0000000000b1"                       # the interactive row's key


def card_kind(rig) -> "str | None":
    """The kind of the pane's card as pushed, or None."""
    card = rig.hub.state()["terminal"]["card"]                               # as a page draws it
    return None if card is None else card["kind"]                            # its kind


async def attached(rig) -> "tuple[Sink, Sink]":
    """Two pages, A listed and attached by ↵; the sinks of both pages."""
    await rig.sessions.poll_once()                                           # listed
    (_p1, one), (_p2, two) = rig.join(), rig.join()                          # two pages
    await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
    rig.pty.emit(b"A's screen")                                              # the session draws
    return one, two                                                          # for the test


def test_after_an_attached_row_an_interactive_one_resets_every_page_and_shows_elsewhere(tmp_path):
    # Catches: the previous session's screen, a prompt included, left in the widget under a one-line
    # note: no reset was sent when the pty closed and nothing opened after it.
    async def body():
        rig = Rig(tmp_path, [entry(A), interactive()])                       # a live row; an interactive one
        one, two = await attached(rig)                                       # A's screen in both pages
        before = (list(one.resets()), list(two.resets()))                    # what each page got so far
        await rig.table.call("select", {"session": ELSEWHERE, "now": True}, PAGE_CALLER)  # a click on it
        for sink, seen in zip((one, two), before):                           # each page
            new = sink.resets()[len(seen):]                                  # the resets since
            assert len(new) == 1 and new[0] not in seen, (seen, new)         # one, numbered as no reset before
        t = rig.hub.state()["terminal"]                                      # the pane
        assert (t["kind"], t["session"], t["note"], card_kind(rig)) == (None, ELSEWHERE, None, "elsewhere")
        assert len(rig.ptys) == 1 and rig.ptys[0].closed                     # never attached
    asyncio.run(body())


def test_an_arrow_onto_an_asleep_row_and_nothing_selected_are_cards_after_a_reset(tmp_path):
    # Catches: the same stale screen on a row passed over (asleep), and after the selection went to none.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(ASLEEP, pid=None, state="stopped")])  # a live row; an asleep one
        one, _two = await attached(rig)                                      # A attached
        seen = list(one.resets())                                            # so far
        await rig.table.call("select", {"session": ASLEEP}, PAGE_CALLER)     # an arrow onto it
        assert card_kind(rig) == "asleep" and rig.hub.state()["terminal"]["card"]["opens"] is True
        assert len(one.resets()) == len(seen) + 1 and one.resets()[-1] not in seen  # the widget cleared
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # A again
        seen = list(one.resets())                                            # so far
        await rig.terminal.attach(None)                                      # nothing selected
        assert card_kind(rig) == "none" and rig.hub.state()["terminal"]["kind"] is None
        assert len(one.resets()) == len(seen) + 1 and one.resets()[-1] not in seen  # cleared again
        assert len(set(one.resets())) == len(one.resets())                   # no number twice, ever
    asyncio.run(body())


def test_a_close_and_the_next_open_carry_two_numbers_and_the_close_s_lets_nothing_through(tmp_path):
    # Catches: the close's reset and the next pty's sharing one number, so that a page that
    # acknowledged the close (its widget's late reply to A still on the way) writes into B.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry("0000000c")])                   # two live sessions
        await rig.sessions.poll_once()                                       # listed
        page, sink = rig.join(Sink(auto=False))                              # a page that acknowledges by hand
        rig.terminal.acknowledge(page, sink.resets()[-1])                    # the join's
        rig.terminal.report(page, "input", True)                             # it owns the size
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # pty 1: one reset
        rig.terminal.acknowledge(page, sink.resets()[-1])                    # cleared for A
        count = len(sink.resets())                                           # so far
        await rig.table.call("select", {"session": "0000000c", "open": True}, PAGE_CALLER)  # pty 2
        close, open_ = sink.resets()[count:]                                 # the close's, then the open's
        assert close != open_                                                # two numbers
        rig.terminal.acknowledge(page, close)                                # the close's: the old screen cleared
        rig.terminal.send_input(page, b"\x1b[?1;2c")                         # A's late reply
        rig.terminal.acknowledge(page, open_)                                # the new pty's
        rig.terminal.send_input(page, b"for C")                              # written
        assert [p.fed for p in rig.ptys] == [[], [b"for C"]]                 # nothing of A's reached C
    asyncio.run(body())


def test_an_attach_that_cannot_start_is_the_failed_card(tmp_path):
    # Catches: the widget left blank with a dim line, or the previous screen, when the attach did not start.
    async def body():
        rig = GoneRig(tmp_path, [entry(A, cwd=GONE)])                        # its folder went
        await launcher.start(rig.backend)                                    # the start sequence
        rig.join(Sink())                                                     # a page
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # ↵
        t = rig.hub.state()["terminal"]                                      # the pane
        assert (t["kind"], t["note"], t["card"]) == (None, None, {
            "kind": "failed", "title": "Could not attach", "opens": True, "control": None,
            "lines": ["The session's folder is gone, or claude cannot run there."]})
    asyncio.run(body())


class NoLaunchRig(Rig):
    """The real wiring whose launch ptys cannot start: no `claude` on the PATH."""

    def _new_pty(self):
        """One pty that cannot open a launch, kept."""
        pty = super()._new_pty()                                             # the fake
        async def refuse(argv, cwd, env, cols, rows):
            """Refused as the system refuses an executable that is not there."""
            raise FileNotFoundError(2, "No such file or directory", "claude")  # its words
        pty.open = refuse                                                    # every open
        return pty                                                           # to the terminal


def test_a_launch_that_could_not_start_is_the_not_started_card_with_its_reason(tmp_path):
    # Catches: a pane left blank (no pty, no words) or showing the last session's screen after a launch that never
    # ran (lifecycle.py:103).
    async def body():
        rig = NoLaunchRig(tmp_path, [entry(A)])                              # nothing can launch
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        started = await rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE)  # a person's start
        said = ("claude could not start in /home/user/project-1: it was not found. Install it, or add its folder to "
                "your PATH")
        assert started.error == said
        t = rig.hub.state()["terminal"]                                      # the pane
        assert (t["kind"], t["note"], t["card"]) == (None, None, {
            "kind": "not_started", "title": "Not started", "opens": False, "control": None,
            "lines": [said]})
    asyncio.run(body())


def test_an_ended_attach_keeps_its_screen_and_its_note_and_a_failed_launch_its_output(tmp_path):
    # Catches: a card drawn over an ended attach's last screen, or over a failed launch's own output (both are
    # the session's or the launch's words, and stay).
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        one, _two = await attached(rig)                                      # attached
        count = len(one.resets())                                            # so far
        rig.pty.end(0)                                                       # the attach client ended
        t = rig.hub.state()["terminal"]                                      # the pane
        assert (t["kind"], t["alive"], t["note"], t["card"], t["note_click"]) == ("attach", False, NOTE_ENDED, None,
                                                                                  "open")
        assert len(one.resets()) == count                                    # its screen stays: no reset
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a launch
        await rig.settle()                                                   # in the pane
        rig.pty.emit(b"made-up launch failure")                              # its own words
        rig.pty.end(1)                                                       # it failed
        await start                                                          # «not started», under its output
        t = rig.hub.state()["terminal"]                                      # the pane
        assert (t["kind"], t["card"], t["note_click"]) == ("launch", None, None)
        assert t["note"] == UNLISTED.format(cwd="/home/user/project-1")      # beside the output
        assert one.out[-1] == b"made-up launch failure"                      # the output was drawn
    asyncio.run(body())


def test_a_row_selected_with_no_page_says_attaching_and_a_new_page_gets_the_card(tmp_path):
    # Catches: a page that opens on a pane with no pty and no card (blank: neither the terminal nor words).
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        rig.hub.apply(lambda v: select(v, A))                                # selected
        await rig.terminal.attach(rig.row(A))                                # no page yet
        assert card_kind(rig) == "attaching" and rig.hub.state()["terminal"]["card"]["lines"] == []
    asyncio.run(body())
