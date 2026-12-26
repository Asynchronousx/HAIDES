"""No byte reaches a session's pty except a page's input from the page that owns the size. The fake pty
records every byte; the test compares the record with what it sent itself. The orders of the session that leads the
others, the one other thing that types, have their own.
"""
import asyncio                                                               # the use cases are async

from ade.model.view import select                                            # what the pane shows
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

A, B = "0000000a", "0000000b"                                                # two live sessions


def test_record_equals_sent_bytes(tmp_path):
    # Catches: a byte the app writes on its own (an auto-answer, a reply, a reset), a byte of a page that does not
    # own the size, a byte of an old pty reaching a new one, or bytes written by a start, a selection,
    # a resize, a poll or a delete.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        await rig.sessions.poll_once()                                       # listed
        one, two = Sink(), Sink()                                            # two pages
        (p1, _), (p2, _) = rig.join(one), rig.join(two)                      # both open; each acknowledges new ptys
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a person's start
        await rig.settle()                                                   # the launch pty is open
        launch = rig.pty                                                     # pty 1
        rig.terminal.report(p1, "input", True)                               # the person pressed a key in page 1
        rig.terminal.send_input(p1, b"1")                                    # answers a dialog of the launch
        rig.terminal.send_input(p2, b"\x1b[I")                               # page 2's widget replies: not the owner
        rig.cli.entries = rig.cli.entries + [entry("0000000c")]              # the supervisor lists the new session
        launch.end(0)                                                        # the launch ends
        await start                                                          # selected and attached: pty 2
        rig.terminal.send_input(p1, b"made-up text\r")                       # typed into the new session
        rig.hub.apply(lambda v: select(v, B))                                # an arrow: B
        await rig.terminal.attach(rig.row(B))                                # closes pty 2 at once
        rig.terminal.send_input(p1, b"lost")                                 # no pty while the selection rests
        await rig.clock.advance(0.4)                                         # rested: pty 3, after a fresh read
        rig.terminal.resize(p1, 100, 30)                                     # a resize: a size, not bytes
        await rig.sessions.poll_once()                                       # a poll
        await rig.lifecycle.delete(rig.row(A))                               # a delete of another session
        rig.terminal.send_input(p2, b"x")                                    # page 2 still not the owner
        rig.terminal.send_input(p1, b"\x1b[A")                               # an arrow key in page 1
        assert [p.opened.argv[:2] for p in rig.ptys] == [("claude", "--bg"), ("claude", "attach"), ("claude", "attach")]
        assert [p.fed for p in rig.ptys] == [[b"1"], [b"made-up text\r"], [b"\x1b[A"]]  # exactly what page 1 sent
        assert rig.ptys[2].sizes == [(100, 30)]                              # the resize reached the pty as a size
    asyncio.run(body())
