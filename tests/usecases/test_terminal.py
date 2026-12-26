"""`usecases/terminal` beside `test_terminal_bytes.py`: the rest re-reads the list (a stale pid never restarts a session), a pty
exists only while a page is open, the frames each page is sent, the pane's notes, a launch closed by a selection,
and a person's start that ends with several new sessions, none, or after the person moved away.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a failing list
from ade.model.view import select                                            # the selection
from ade.usecases.lifecycle import UNLISTED                                  # a launch after which nothing is listed
from ade.usecases.terminal_types import NOTE_ENDED                           # the note beside an ended attach
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import JOIN_SIZE, Rig, Sink, entry                   # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

A = "0000000a"                                                               # a live session


def test_a_pid_gone_since_the_last_poll_is_never_attached_by_passing_over(tmp_path):
    # Catches: an attach on the strength of a pid read up to one poll ago: the process ended since, and attaching
    # would restart the session.
    async def body():
        a = entry(A)                                                         # live at the poll
        rig = Rig(tmp_path, [a])                                             # listed
        await rig.sessions.poll_once()                                       # the row has a pid
        rig.join()                                                           # a page
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # an arrow over it
        del a["pid"]                                                         # its process ended meanwhile
        await rig.clock.advance(0.4)                                         # the rest: the list is read again
        assert rig.ptys == [] and rig.hub.state()["terminal"]["card"]["kind"] == "asleep"  # its card
        a["pid"] = 4242                                                      # running again
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))
        rig.cli.list_error = CliError("made-up failure", CliResult(line, 1, "", ""))  # but the list fails
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # passing over again
        await rig.clock.advance(0.4)                                         # the rest
        assert rig.ptys == [] and rig.hub.state()["terminal"]["card"] == {  # never on a guess
            "kind": "unread", "title": "Not attached", "opens": True, "control": None,
            "lines": ["The list could not be read, so it was not attached."]}
        rig.cli.list_error = None                                            # it reads
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # and again
        await rig.clock.advance(0.39)                                        # not rested yet
        assert rig.ptys == []                                                # nothing opened
        await rig.clock.advance(0.01)                                        # rested
        assert rig.pty.opened.argv == ("claude", "attach", A)                # attached
    asyncio.run(body())


def test_a_pty_lives_only_while_a_page_is_open(tmp_path):
    """An attach with no page waits for one; the last page closing closes the pty and ends the switch; the next
    page attaches the same session again by the rule (rested, after a fresh read)."""
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        rig.hub.apply(lambda v: select(v, A))                                # selected
        await rig.terminal.attach(rig.row(A), explicit=True)                 # asked with no page open
        assert rig.ptys == []                                                # nothing opened
        sink = Sink()                                                        # a page opens
        page = rig.terminal.join(sink)                                       # its terminal socket
        rig.terminal.resize(page, *JOIN_SIZE)                                # its grid, fitted and told
        await rig.clock.advance(0.0)                                         # the waiting attach starts
        assert rig.ptys == []                                                # by the rule: it rests first
        await rig.clock.advance(0.4)                                         # rested, list read again
        assert rig.pty.opened.argv == ("claude", "attach", A) and sink.kinds() == ["owner", "size", "reset", "size", "reset"]
        assert sink.resets()[0] != sink.resets()[1]                          # the join's, then the new pty's number
        await rig.terminal.leave(page)                                       # the last page closes
        assert rig.ptys[0].closed and rig.hub.state()["terminal"]["kind"] is None
        again = rig.terminal.join(Sink())                                    # a page again
        rig.terminal.resize(again, *JOIN_SIZE)                               # its grid, told
        await rig.clock.advance(0.4)                                         # the rule again
        assert len(rig.ptys) == 2 and rig.ptys[1].opened.argv == ("claude", "attach", A)
    asyncio.run(body())


def test_frames_owner_output_and_the_end_of_an_attach(tmp_path):
    """Output goes to every page; the page that presses owns the size and the previous owner is told; only the
    owner's resize is taken; an ended attach is said in the pane."""
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        one, two = Sink(), Sink()                                            # two pages
        p1, p2 = rig.terminal.join(one), rig.terminal.join(two)              # both open
        await rig.terminal.attach(rig.row(A), explicit=True)                 # attached
        rig.pty.emit(b"made-up screen")                                      # the session draws
        assert one.out == two.out == [b"made-up screen"]                     # both pages draw it
        rig.terminal.report(p1, "input", True)                               # page 1 pressed
        rig.terminal.report(p2, "input", False)                              # then page 2
        assert one.frames[-1] == {"type": "owner", "owner": False} and two.frames[-1] == {"type": "owner", "owner": True}
        rig.terminal.resize(p1, 90, 20)                                      # not the owner now
        rig.terminal.resize(p2, 0, 20)                                       # a zero-size container
        rig.terminal.resize(p2, 80, 24)                                      # the owner's size
        assert rig.pty.sizes == [(80, 24)] and one.frames[-1] == {"type": "size", "cols": 80, "rows": 24}
        rig.pty.end(0)                                                       # the attach client ended
        state = rig.hub.state()["terminal"]                                  # what the pane says
        assert (state["alive"], state["exit_code"], state["note"], state["card"]) == (False, 0, NOTE_ENDED, None)
    asyncio.run(body())


def test_a_launch_closed_by_a_selection_ends_and_keeps_the_new_selection(tmp_path):
    """Moving to another row during a person's launch closes its pane; the start ends with the close's code and
    leaves the person's selection and pane alone."""
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        rig.terminal.join(Sink())                                            # a page
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))
        await rig.settle()                                                   # launching
        rig.cli.entries = rig.cli.entries + [entry("0000000c")]              # it got far enough to list a session
        rig.hub.apply(lambda v: select(v, A))                                # the person moves to A
        await rig.terminal.attach(rig.row(A), explicit=True)                 # which closes the launch
        started = await start                                                # the start ends
        assert started.row.key == "0000000c" and rig.hub.view.selected == A  # found, but A stays selected
        assert rig.ptys[0].closed and rig.pty.opened.argv == ("claude", "attach", A)  # A's attach stays
        assert rig.hub.state()["terminal"]["note"] is None                   # nothing written over A's pane
    asyncio.run(body())


def test_a_persons_start_with_several_new_sessions_or_none(tmp_path):
    """Several new entries: none selected, said in the pane. None: «not started», the launch's output kept."""
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        rig.terminal.join(Sink())                                            # a page
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))
        await rig.settle()                                                   # launching
        rig.cli.entries = rig.cli.entries + [entry("0000000c"), entry("0000000d")]  # two at once
        rig.pty.end(0)                                                       # the launch ends
        started = await start                                                # done
        assert started.row is None and len(started.several) == 2 and rig.hub.view.selected is None
        assert rig.hub.state()["terminal"]["note"] == "2 new sessions in /home/user/project-1: none was selected"
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))
        await rig.settle()                                                   # launching again
        rig.pty.end(1)                                                       # it failed: nothing new
        started = await start                                                # one read, no wait
        assert (started.row, started.error) == (None, "not started (exit code 1)")
        state = rig.hub.state()["terminal"]                                  # the launch's output stays
        assert (state["kind"], state["note"]) == ("launch", UNLISTED.format(cwd="/home/user/project-1"))
    asyncio.run(body())


def test_the_rest_attaches_the_row_as_listed_at_its_end(tmp_path):
    # Catches: the rest attaching the row held at the selection rather than the row the
    # list shows at the rest's end: a session that moved (`/cd`) attached in its old folder.
    async def body():
        a = entry(A)                                                         # in project-1
        rig = Rig(tmp_path, [a])                                             # one session
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # passing over it
        a["cwd"] = "/home/user/project-9"                                    # it moved meanwhile
        await rig.clock.advance(0.4)                                         # the rest, the list read again
        assert (rig.pty.opened.argv, rig.pty.opened.cwd) == (("claude", "attach", A), "/home/user/project-9")
    asyncio.run(body())
