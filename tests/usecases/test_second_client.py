"""A session attached somewhere else too, on the rig with the fake
adapter of `adapters/attach_clients`: the note comes and goes with the other client, the size is told again on the
person's return (twice: one row fewer, then the pages' size at that moment, only on the same pty), never by itself
with no other client; `redraw` is refused with no live attach; the ask's timer stops with the attach.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.fakes.pty_bridge import FakePty                                   # records sizes
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two live sessions
NOTE = "also attached in another terminal, drawn for whichever changed size last: click to redraw it here"


class PidPty(FakePty):
    """A fake pty whose stand-in child has a pid, as the real `Pty.pid` gives it."""
    pid = 4242                                                               # made up


class PidRig(Rig):
    """The rig whose ptys have a pid."""

    def _new_pty(self):
        """One fake pty with a pid, kept."""
        pty = PidPty()                                                       # records lines and sizes
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to the terminal


async def attached(rig, others=()) -> int:
    """A listed, a page that owns the size at 100×30, A attached by ↵ with `others` attaching elsewhere; the page."""
    rig.adapters.clients.clients[A] = list(others)                           # who else attaches
    await rig.sessions.poll_once()                                           # listed
    page, _sink = rig.join()                                                 # a page
    rig.terminal.report(page, "input", False)                                # it owns the size
    rig.terminal.resize(page, 100, 30)                                       # its size
    await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
    await rig.settle()                                                       # the first ask
    return page                                                              # for the test


def pane(rig) -> tuple:
    """The pane's note and what a click on it does."""
    t = rig.hub.state()["terminal"]                                          # as pushed
    return t["note"], t["note_click"]                                        # both


def test_the_note_comes_and_goes_with_the_other_client_and_the_own_one_is_never_counted(tmp_path):
    # Catches: a second client never said (the small picture in a corner, unexplained), the note left after it went,
    # or the pane's own client counted as another (the note for ever).
    async def body():
        rig = PidRig(tmp_path, [entry(A), entry(B)])                         # two sessions
        await attached(rig, others=[9001])                                   # someone else attaches A
        assert pane(rig) == (NOTE, "redraw")                                 # said; a click redraws
        assert rig.adapters.clients.asked == [(A, f"made-up text {A}", 4242)]  # its id, its name, the own pid
        rig.adapters.clients.clients[A] = [4242]                             # only the pane's own client now
        await rig.clock.advance(10.0)                                        # the next ask
        assert pane(rig) == (None, None)                                     # taken back
        rig.adapters.clients.clients[A] = [9001]                             # back again
        await rig.clock.advance(10.0)                                        # the next ask
        assert pane(rig) == (NOTE, "redraw")                                 # said again
    asyncio.run(body())


def test_a_process_list_that_is_not_known_takes_nothing_back_and_says_nothing_new(tmp_path):
    # Catches: a list that was cut read as «nobody else»: the note taken back, and the size no longer told again on a
    # return, while the other terminal is still there; or a client made up where nobody was seen.
    async def body():
        rig = PidRig(tmp_path, [entry(A), entry(B)])                         # two sessions
        page = await attached(rig, others=[9001])                            # someone else attaches A
        rig.adapters.clients.clients[A] = None                               # from now on nobody can say
        await rig.clock.advance(10.0)                                        # the next ask
        assert len(rig.adapters.clients.asked) == 2 and pane(rig) == (NOTE, "redraw")  # asked; still said
        rig.terminal.report(page, "input", True)                             # a return
        assert rig.pty.sizes == [(100, 29)]                                  # the size told again
        rig.adapters.clients.clients[B] = None                               # nor for B
        await rig.table.call("select", {"session": B, "open": True}, PAGE_CALLER)  # attached
        await rig.settle()                                                   # its first ask
        assert rig.adapters.clients.asked[-1][0] == B and pane(rig) == (None, None)  # asked; nothing made up
    asyncio.run(body())


def test_a_return_tells_the_size_twice_the_second_time_at_the_pages_size_then(tmp_path):
    # Catches: a re-tell to the size as it was at the return (the page resized within the 60 ms), or no re-tell at
    # all when the person comes back to a pane drawn for the other client's size.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        page = await attached(rig, others=[9001])                            # someone else attaches A
        await rig.clock.advance(6.0)                                         # more than five seconds without input
        rig.terminal.report(page, "input", True)                             # the person types in the pane
        assert rig.pty.sizes == [(100, 29)]                                  # one row fewer, at once
        rig.terminal.resize(page, 120, 40)                                   # the window grew meanwhile
        await rig.clock.advance(0.06)                                        # 60 ms later
        assert rig.pty.sizes == [(100, 29), (120, 40), (120, 40)]            # the resize; then the size held then
        rig.terminal.report(page, "input", True)                             # typing on, under five seconds
        await rig.clock.advance(1.0)                                         # whatever time passes
        assert len(rig.pty.sizes) == 3                                       # not a return: nothing re-told
        rig.terminal.report(page, "visible", False)                          # the window hidden …
        rig.terminal.report(page, "visible", True)                           # … and shown again
        await rig.clock.advance(0.06)                                        # 60 ms later
        assert rig.pty.sizes[3:] == [(120, 39), (120, 40)]                   # told again
    asyncio.run(body())


def test_the_second_resize_never_reaches_another_pty_and_nothing_is_retold_with_no_other_client(tmp_path):
    # Catches: the late resize of a re-tell landing on the next session's pty, or re-tells with nobody else attached
    # (a resize at every return, for nothing).
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        page = await attached(rig, others=[9001])                            # someone else attaches A
        await rig.clock.advance(6.0)                                         # a return …
        rig.terminal.report(page, "input", True)                             # … the first resize
        old = rig.pty                                                        # A's pty
        await rig.table.call("select", {"session": B, "open": True}, PAGE_CALLER)  # B, within the 60 ms
        await rig.clock.advance(0.06)                                        # the second resize falls due
        assert old.sizes == [(100, 29)] and rig.pty.sizes == []              # never on B's pty
        await rig.clock.advance(6.0)                                         # B: nobody else attaches it
        rig.terminal.report(page, "input", True)                             # a return
        await rig.clock.advance(0.06)
        assert rig.pty.sizes == [] and pane(rig) == (None, None)             # nothing re-told, nothing said
    asyncio.run(body())


def test_redraw_retells_a_live_attach_and_is_refused_in_words_without_one(tmp_path):
    # Catches: `redraw` typing into the session (it only resizes), or answering «ok» with nothing attached.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        refused = await rig.table.call("redraw", {}, PAGE_CALLER)           # nothing attached
        assert refused == {"ok": False, "error": "redraw: no session is attached in the pane"}
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
        answer = await rig.table.call("redraw", {}, PAGE_CALLER)             # with nobody else attached
        await rig.clock.advance(0.06)                                        # both resizes
        assert answer["ok"] and rig.pty.sizes == [(120, 35), (120, 36)] and rig.pty.fed == []  # resized, never typed
    asyncio.run(body())


def test_the_ask_stops_with_the_attach(tmp_path):
    # Catches: a timer that outlives its attach (the process list read every ten seconds for nothing, and a note put
    # over another session's pane).
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B, pid=None, state="stopped")])  # B is asleep
        await attached(rig, others=[9001])                                   # asked once
        await rig.table.call("select", {"session": B}, PAGE_CALLER)          # an arrow onto B: A's pty closes
        asked = len(rig.adapters.clients.asked)                              # so far
        await rig.clock.advance(35.0)                                        # three intervals and more
        assert len(rig.adapters.clients.asked) == asked == 1                 # never asked again
        assert rig.hub.state()["terminal"]["card"]["kind"] == "asleep" and pane(rig) == (None, None)
    asyncio.run(body())
