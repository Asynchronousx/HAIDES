"""The terminal's races: which session a keystroke reaches when a timer, a close, a list read or a
page's socket interleaves with the person. The fakes can yield and be held (`FakePty.open_gate`, `close_gate`,
`emit(late=True)`, `FakeClock.advance(concurrent=True)`), so each race is played step by step.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

A, B = "0000000a", "0000000b"                                                # two sessions


def attaches(rig) -> list[str]:
    """The ids each pty was attached to, in order."""
    return [p.opened.argv[2] for p in rig.ptys if p.opened and p.opened.argv[1] == "attach"]  # every attach


def test_the_rest_never_attaches_a_row_the_selection_left_during_its_read(tmp_path):
    # Catches: the rest's list read holding the terminal while the person moves on, then
    # attaching the row the selection left; the person's next bytes reach that session while another is selected.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two live sessions
        await rig.sessions.poll_once()                                       # listed
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", False)                            # it owns the size
        gate, original, slow = asyncio.Event(), rig.cli.list_raw, {"on": False}  # a slow read of the list

        async def list_raw(cwd):
            """The rest's read waits for the gate."""
            if slow["on"]:                                                   # only the rest's read
                await gate.wait()                                            # slow
            return await original(cwd)                                       # as listed
        rig.cli.list_raw = list_raw                                          # used by the rest
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # passing over A
        slow["on"] = True                                                    # its rest's read is slow
        rest = asyncio.create_task(rig.clock.advance(0.4, concurrent=True))  # the rest: the read starts
        await rig.settle()                                                   # reading
        slow["on"] = False                                                   # B's own read is quick
        mover = asyncio.create_task(rig.table.call("select", {"session": B}, PAGE_CALLER))  # the person moves on
        await rig.settle()                                                   # the view selects B at once
        assert rig.hub.view.selected == B and mover.done()                   # without waiting for A's read
        gate.set()                                                           # A's read ends
        await rest                                                           # its rest is over
        await mover                                                          # (done already)
        await rig.settle()                                                   # A's rest has decided
        rig.terminal.send_input(page, b"typed while B is selected")          # the person types
        await rig.clock.advance(0.4)                                         # B's rest
        assert attaches(rig) == [B]                                          # A never attached
        assert all(p.fed == [] for p in rig.ptys)                            # nothing typed reached any session
    asyncio.run(body())


def test_a_page_reloaded_while_the_pty_closes_gets_the_attach_back(tmp_path):
    # Catches: the only page reloads; its old socket leaves while the pty is closing and the
    # new one joins meanwhile: the selected session must be attached again, not left as an empty pane.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        page, _sink = rig.join()                                             # the only page
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
        rig.pty.close_gate = asyncio.Event()                                 # its attach client takes a moment to end
        leaving = asyncio.create_task(rig.terminal.leave(page))              # the old socket closes
        await rig.settle()                                                   # closing
        rig.join()                                                           # the reloaded page joins meanwhile
        rig.ptys[0].close_gate.set()                                         # the close ends
        await leaving                                                        # done
        await rig.clock.advance(0.0)                                         # the attach the join asked for
        await rig.clock.advance(0.4)                                         # rested, list read again
        assert attaches(rig) == [A, A]                                       # attached again
        assert rig.hub.state()["terminal"]["kind"] == "attach"               # the pane shows it
    asyncio.run(body())


def test_a_pages_bytes_before_it_acknowledged_the_new_pty_are_dropped(tmp_path):
    # Catches: a widget's late reply to the previous pty's query, sent before the page cleared its
    # widget for the new pty, written into the new session.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        await rig.sessions.poll_once()                                       # listed
        page, sink = rig.join(Sink(auto=False))                              # a page that acknowledges by hand
        rig.terminal.acknowledge(page, sink.resets()[-1])                    # the join's reset, acknowledged
        rig.terminal.report(page, "input", True)                             # it owns the size
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # pty 1
        rig.terminal.send_input(page, b"before A's reset is acknowledged")   # a late reply: dropped
        rig.terminal.acknowledge(page, sink.resets()[-1])                    # the widget is clear
        rig.terminal.send_input(page, b"for A")                              # written
        await rig.table.call("select", {"session": B, "open": True}, PAGE_CALLER)  # pty 2
        rig.terminal.acknowledge(page, sink.resets()[-2])                    # an old number: changes nothing
        rig.terminal.send_input(page, b"\x1b[?1;2c")                         # A's late device reply: dropped
        rig.terminal.acknowledge(page, sink.resets()[-1])                    # the new pty's number
        rig.terminal.send_input(page, b"for B")                              # written
        assert [p.fed for p in rig.ptys] == [[b"for A"], [b"for B"]]         # each pty got its own bytes only
        assert len(set(sink.resets())) == len(sink.resets())                 # every reset has its own number
    asyncio.run(body())


def test_output_of_a_closed_pty_is_never_drawn_with_the_next(tmp_path):
    # Catches: a chunk the loop read from the old pty, delivered after the next pty
    # opened, drawn in its pages; or the old child's end reported as the new one's.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        await rig.sessions.poll_once()                                       # listed
        _page, sink = rig.join()                                             # one page
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # pty 1
        old = rig.pty                                                        # A's
        await rig.table.call("select", {"session": B, "open": True}, PAGE_CALLER)  # pty 2
        old.emit(b"A's last chunk", late=True)                               # read just before the close
        old.end(0)                                                           # and its end, late too
        rig.pty.emit(b"B's screen")                                          # the new session draws
        assert sink.out == [b"B's screen"] and rig.hub.state()["terminal"]["alive"] is True
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a launch
        await rig.settle()                                                   # in the pane
        launch = rig.pty                                                     # its pty
        launch.survives_hangup = True                                        # its child runs on after the hangup
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # the person opens A
        launch.end(0)                                                        # the launch's child ends only now
        await start                                                          # the start reads that end
        t = rig.hub.state()["terminal"]                                      # A's pane
        assert (t["kind"], t["session"], t["alive"], t["note"]) == ("attach", A, True, None)  # untouched by it
    asyncio.run(body())


def test_the_pane_follows_a_selected_rows_new_process(tmp_path):
    # Catches: the card «Asleep» kept after the
    # session was restarted, and never attached although it now runs (by the rule: after a rest and a fresh read).
    async def body():
        a = entry(A, pid=None, state="stopped")                              # not running
        rig = Rig(tmp_path, [a])                                             # one session
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # one page
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # passing over it: noted
        assert rig.hub.state()["terminal"]["card"]["kind"] == "asleep" and attaches(rig) == []  # its card, no attach
        a["pid"], a["state"] = 4242, "working"                               # `claude respawn` restarted it
        await rig.table.call("restart", {"session": A}, PAGE_CALLER)         # its answer, then a poll
        await rig.clock.advance(0.4)                                         # the rest
        assert attaches(rig) == [A] and rig.hub.state()["terminal"]["card"]["kind"] == "attaching"  # by the rule
        rig.pty.emit(b"\x1b[0m")                                             # its first bytes
        assert rig.hub.state()["terminal"]["card"] is None                   # attached: the widget
        await rig.sessions.poll_once()                                     # the same process again
        assert attaches(rig) == [A]                                          # a live attach is left alone
    asyncio.run(body())


def test_a_launch_pty_is_hung_up_and_never_signalled(tmp_path):
    # Catches: closing a launch's pty with TERM and KILL to its process group, where the
    # supervisor it started may be: by the last page closing, or by a selection.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        page, _sink = rig.join()                                             # one page
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a launch
        await rig.settle()                                                   # in the pane
        launch = rig.pty                                                     # its pty
        await rig.terminal.leave(page)                                       # the window is closed
        assert launch.hung_up and not launch.signalled                       # a hangup, no signal
        await start                                                          # the start ends
        rig.join()                                                           # a page again
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # another launch
        await rig.settle()                                                   # in the pane
        launch = rig.pty                                                     # its pty
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # the person opens A
        assert launch.hung_up and not launch.signalled                       # a hangup, no signal
        assert rig.pty.opened.argv == ("claude", "attach", A)                # A's attach
        await start                                                          # the start ends
    asyncio.run(body())
