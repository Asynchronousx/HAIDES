"""The attach rule: `Terminal.attach(row, explicit)` alone decides, whoever selects. A session whose process
is not running is attached only by an explicit open (attaching restarts it); passing over a row attaches it only
after the selection rested. The four ways a selection happens: arrows, the rest timer, «as left» at start, and an
outside `select`.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the start sequence
from ade.model.command_line import CliError, CliResult, CommandLine          # a list read that fails
from ade.model.driving import PtyKind                                        # a launch in the pane
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page, and an outside caller
from tests.usecases.rig import JOIN_SIZE, Rig, Sink, entry                   # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

A, STOPPED, C = "0000000a", "0000000b", "0000000c"                           # two live sessions, one not running
ASLEEP = {"kind": "asleep", "title": "Asleep", "opens": True, "control": None,  # the card of a row passed over
          "lines": ["↵ or a click wakes it. Its conversation is kept; a process starts again."]}  # its words
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller


def attaches(rig) -> list[str]:
    """The ids each pty was attached to, in order (`claude attach <id>`)."""
    return [p.opened.argv[2] for p in rig.ptys if p.opened and p.opened.argv[1] == "attach"]  # every attach


def says_something(rig) -> dict:
    """The pane's part of the tree, checked: a pty, or the backend's card where it shows none.
    Never a selected row with no pty and no words."""
    pane = rig.hub.state()["terminal"]                                       # as pushed
    assert pane["kind"] is not None or pane["card"], (rig.hub.view.selected, pane)  # never blank
    return pane                                                              # for the test's own checks


async def runs(rig, times: int = 4) -> None:
    """Let the fake clock run `times` × 2 s, and what it starts: the rest, and the polls once `sessions.start` ran
    (2 s apart, a visible page) with their listeners."""
    for _ in range(times):                                                   # 2 s each
        await rig.clock.advance(2.0)                                         # the poll's interval
        await rig.settle()                                                   # its listeners and their rests


def test_no_attach_without_pid_unless_explicit_open(tmp_path):
    # Catches: a session that is not running restarted by passing over its row (arrows, a rest, the view left
    # selected at the last start, a caller's select), or any attach before the selection rested.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(STOPPED, pid=None, state="stopped"), entry(C)])  # three sessions
        rig.store.layout = {"selected": STOPPED}                             # «as left»: the stopped one
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        await launcher.start(rig.backend)                                    # the start sequence
        rig.terminal.join(Sink())                                            # the first page opens
        await rig.clock.advance(1.0)                                         # well past the rest
        assert attaches(rig) == [] and rig.hub.state()["terminal"]["card"] == ASLEEP  # «as left»: its card only
        for key in (A, STOPPED, C, STOPPED):                                 # arrows: ↓ ↓ ↓ ↑, quickly
            await rig.table.call("select", {"session": key}, PAGE_CALLER)    # each selected at once
            await rig.clock.advance(0.1)                                     # less than the rest
        assert attaches(rig) == []                                           # nothing attached while moving
        await rig.clock.advance(1.0)                                         # resting on the stopped one
        assert attaches(rig) == [] and rig.hub.state()["terminal"]["card"] == ASLEEP
        await rig.table.call("select", {"session": C}, PAGE_CALLER)          # an arrow to a live one
        await rig.clock.advance(0.39)                                        # not rested yet
        assert attaches(rig) == []                                           # the rest timer runs
        await rig.clock.advance(0.01)                                        # rested
        assert attaches(rig) == [C]                                          # attached after the rest
        await rig.clock.advance(5.0)                                         # (no person pressed anything: no quiet)
        await rig.table.call("select", {"session": STOPPED}, CALLER)         # an outside select, no open
        await rig.clock.advance(1.0)                                         # rested
        assert attaches(rig) == [C] and rig.ptys[-1].closed                  # C's pty closed; nothing restarted
        await rig.table.call("select", {"session": STOPPED, "open": True}, CALLER)  # an explicit open from outside
        assert attaches(rig) == [C, STOPPED]                                 # at once: the caller asked (it restarts)
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # the person moves on
        await rig.table.call("select", {"session": STOPPED, "open": True}, PAGE_CALLER)  # ↵ on the note
        assert attaches(rig) == [C, STOPPED, STOPPED]                        # the person's explicit open
    asyncio.run(body())


def test_as_left_attaches_a_running_session_when_the_first_page_opens(tmp_path):
    """The positive case of «as left»: a running session left selected is attached by the rule once a page
    is open (never before: no page, no pty)."""
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one live session
        rig.store.layout = {"selected": A}                                   # left selected
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        await launcher.start(rig.backend)                                    # the start sequence
        await rig.clock.advance(1.0)                                         # no page yet
        assert attaches(rig) == []                                           # no pty without a page
        first = rig.terminal.join(Sink())                                    # the first page
        rig.terminal.resize(first, *JOIN_SIZE)                               # its grid, fitted and told
        await rig.clock.advance(0.0)                                         # the waiting attach starts
        await rig.clock.advance(0.4)                                         # rested, the list read again
        assert attaches(rig) == [A]                                          # attached
        await launcher.stop(rig.backend)                                     # the backend ends
        assert rig.ptys[-1].closed and ("stop", "/home/user/project-1") not in rig.cli.calls  # no session stopped
    asyncio.run(body())


def test_a_click_attaches_at_once_and_wakes_a_session_that_is_not_running_an_arrow_never_does(tmp_path):
    # Catches («at once on ↵ or a click»): a click
    # on a row waiting the rest like an arrow, a click on a session that is not running giving a card instead of a
    # terminal, or an arrow onto it restarting it.
    async def body():
        a = entry(A)                                                         # live at the poll
        rig = Rig(tmp_path, [a, entry(STOPPED, pid=None, state="stopped")])  # one live, one not running
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        await rig.table.call("select", {"session": A, "now": True}, PAGE_CALLER)  # a click on A
        assert attaches(rig) == [A]                                          # at once: no rest, no clock moved
        await rig.table.call("select", {"session": STOPPED}, PAGE_CALLER)    # an arrow onto the stopped one
        await rig.clock.advance(1.0)                                         # whatever time passes
        assert attaches(rig) == [A] and rig.hub.state()["terminal"]["card"] == ASLEEP  # never restarted by it
        await rig.table.call("select", {"session": STOPPED, "now": True}, PAGE_CALLER)  # a click on it
        assert attaches(rig) == [A, STOPPED] and rig.hub.state()["terminal"]["card"]["kind"] == "attaching"  # woken
        rig.pty.emit(b"\x1b[0m")                                             # its first bytes
        assert rig.hub.state()["terminal"]["card"] is None                   # the widget, at once
        del a["pid"]                                                       # A's process ended since the poll
        await rig.table.call("select", {"session": A, "now": True}, PAGE_CALLER)  # a click on A again
        assert attaches(rig) == [A, STOPPED, A]                              # the fresh read lists it: woken too
    asyncio.run(body())


def test_the_pane_always_says_something_the_backend_wrote(tmp_path):
    # Catches: a pane with no pty and no words from the backend (a stale «as left» selection,
    # nothing selected), which the page filled with its own «attaching…» although nothing would attach.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        rig.store.layout = {"selected": "0000dead"}                          # left selected, gone since
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        await launcher.start(rig.backend)                                    # the start
        rig.join()                                                           # a page
        await rig.clock.advance(5.0)                                         # nothing will attach
        assert rig.hub.state()["terminal"]["card"]["title"] == "0000dead, left selected, is not listed now"
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # passing over A: a rest begins
        assert rig.hub.state()["terminal"]["card"]["title"] == "Attaching…"  # said until it is attached (its own text)
        await rig.clock.advance(1.0)                                         # past the rest
        assert attaches(rig) == [A] and rig.hub.state()["terminal"]["card"]["title"] == "Attaching…"  # until its bytes
        rig.pty.emit(b"\x1b[0m")                                             # its first bytes
        assert rig.hub.state()["terminal"]["card"] is None                   # attached: the words go
        rig2 =Rig(tmp_path / "two", [entry(A)])                             # a start with nothing selected
        await launcher.start(rig2.backend)                                   # the start
        assert rig2.hub.state()["terminal"]["card"] == {"kind": "none", "title": "No session selected",
                                                        "lines": [], "opens": False,
                                                        "control": None}  # no control
    asyncio.run(body())


def test_a_first_list_read_that_failed_is_said_and_the_rule_attaches_once_the_list_reads(tmp_path):
    # Catches: the first list read fails at start, and the pane said of the row left selected
    # that it «is not listed now», for good: the next polls listed it running and the bar showed it, but the attach
    # rule never ran for it (nothing had been seen of it, which did not count as a change).
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # A runs
        rig.store.layout = {"selected": A}                                   # left selected
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the first read fails
        await launcher.start(rig.backend)                                    # the start
        note = says_something(rig)["card"]["title"]                          # what the pane says of A
        assert "could not be read" in note and "not listed" not in note, note  # unread, never «not listed»
        rig.cli.list_error = None                                            # the list reads from now on
        rig.join()                                                           # a page
        await runs(rig)                                                      # the next polls list A, running
        pane = says_something(rig)                                           # attached by the rule
        assert attaches(rig) == [A] and pane["kind"] == "attach" and pane["note"] is None, (attaches(rig), pane)
    asyncio.run(body())


def test_a_launch_closed_with_the_last_page_leaves_words_and_the_next_page_attaches_the_selection(tmp_path):
    # Catches (the pane always says something): the only page closed during a person's launch, then a page opened again:
    # A still selected, no pty and no words in the pane, and nothing attached.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # A runs
        await rig.sessions.poll_once()                                       # listed
        page, _ = rig.join()                                                 # the only page
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a person's start
        await rig.settle()                                                   # its launch runs in the pane
        assert rig.terminal.kind is PtyKind.LAUNCH                           # the pane shows it
        await rig.terminal.leave(page)                                       # the only page closes
        assert says_something(rig)["card"]["kind"] == "attaching"            # A, for the next page: the rule's words
        await start                                                          # the start reads its end
        assert says_something(rig)["card"]["kind"] == "attaching"            # still
        rig.join()                                                           # a page opens again
        await runs(rig)                                                      # the rest
        pane = says_something(rig)                                           # A, by the rule
        assert attaches(rig) == [A, A] and pane["kind"] == "attach" and pane["session"] == A, (attaches(rig), pane)
    asyncio.run(body())


def test_a_launch_not_started_then_a_reload_leaves_words_and_attaches_the_selection(tmp_path):
    # Catches (the pane always says something): a launch that ended «not started», then the page reloaded: A still
    # selected, no pty and no words in the pane, and nothing attached.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # A runs
        await rig.sessions.poll_once()                                       # listed
        page, _ = rig.join()                                                 # the only page
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a person's start
        await rig.settle()                                                   # its launch runs in the pane
        rig.pty.end(1)                                                       # it fails
        await start                                                          # «not started», under its output
        assert "not started" in says_something(rig)["note"]                  # said
        await rig.terminal.leave(page)                                       # the page reloads: it closes
        pane = says_something(rig)                                           # the pane still speaks: of A
        assert (pane["session"], pane["card"]["kind"]) == (A, "attaching"), pane  # the rule's words, for the next page
        rig.join()                                                           # and opens again
        says_something(rig)                                                  # at once
        await runs(rig)                                                      # the rest
        pane = says_something(rig)                                           # A, by the rule
        assert attaches(rig) == [A, A] and pane["kind"] == "attach" and pane["session"] == A, (attaches(rig), pane)
    asyncio.run(body())


def test_a_launch_closed_with_the_last_page_while_the_list_is_unread_says_so_then_attaches(tmp_path):
    # Catches (the pane always says something): a launch whose end could not be read (the list failing), then the
    # page reloaded: no row to come back to, and the pane said nothing, or «no session selected», or «not listed»,
    # while A was selected; once the list reads, A is attached by the rule.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # A runs
        await rig.sessions.poll_once()                                       # listed
        page, _ = rig.join()                                                 # the only page
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # attached
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a person's start
        await rig.settle()                                                   # its launch runs in the pane
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the list fails now
        rig.pty.end(1)                                                       # the launch fails
        await start                                                          # its end read with the list failing
        assert "not known" in says_something(rig)["note"]                    # said under its output
        await rig.terminal.leave(page)                                       # the page reloads: it closes
        pane = says_something(rig)                                           # of A, and why it is not attached
        assert pane["session"] == A and "could not be read" in pane["card"]["title"], pane  # unread: never «not listed»
        rig.cli.list_error = None                                            # the list reads again
        rig.join()                                                           # and the page opens again
        says_something(rig)                                                  # at once
        await rig.sessions.poll_once()                                       # a poll lists A: the rule runs
        await runs(rig)                                                      # the rest
        pane = says_something(rig)                                           # A, by the rule
        assert attaches(rig) == [A, A] and pane["kind"] == "attach" and pane["session"] == A, (attaches(rig), pane)
    asyncio.run(body())


def test_a_session_left_selected_waits_for_a_list_that_is_late_and_then_opens(tmp_path):
    # Catches: the selection of the last run let go, or told as «not listed», because `claude` was slow at the start; a
    # list that comes later and leaves the pane as it was.
    async def body():
        rig = Rig(tmp_path, [entry(A)])
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left
        rig.store.layout = {"selected": A}                                   # as the last run left it
        rig.join()                                                           # a page
        read, gate = rig.cli.list_raw, asyncio.Event()

        async def slow(*args, **more):
            await gate.wait()                                                # as a `claude` that hangs
            return await read(*args, **more)
        rig.cli.list_raw = slow
        starting = asyncio.ensure_future(launcher.start(rig.backend))
        while not starting.done():
            await rig.clock.advance(0.1)
            await asyncio.sleep(0.001)
        early = rig.hub.state()["terminal"]["card"]["kind"], rig.hub.view.selected
        gate.set()
        await rig.settle()
        await rig.clock.advance(1)                                           # the attach rule's rest
        late = [pty.opened.argv for pty in rig.ptys if pty.opened], rig.hub.view.selected
        await launcher.stop(rig.backend)
        return early, late
    early, (opened, selected) = asyncio.run(body())
    assert early == ("not_read", A) and selected == A and len(opened) == 1
