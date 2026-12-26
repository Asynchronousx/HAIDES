"""An outside command that changes the shared view is refused inside the quiet period and
accepted after it; reads, stop, restart, delete and a start that does not select never are. The checks
live in `Table.call`; a press reaches the backend as the `input` report of a page's terminal socket.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the two ways in
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

QUIET = "the person is at the keys of HAIDES now: try again in a few seconds"                      # `model.driving.Refusal.QUIET`
CALLER = Caller(Via.CONTROL, None, "made-up caller")                 # the person's own terminal
VIEW_COMMANDS = {                                                            # the twelve that change the view, and their arguments
    "select": {"session": "0000000b"}, "tab": {"tab": "diff"}, "open-file": {"path": "a.py"},
    "open-link": {"text": "./a.py"}, "close-file": {}, "wing": {"wing": "bar", "shown": True}, "fold": {},
    "unfold": {}, "collapse": {"section": "files", "collapsed": True}, "show-subagent": {"agent": "a1"},
    "toggle-branch": {}, "widths": {"bar": 300},
}
REFUSED_TOO = {"start": {"folder": "/home/user/project-1", "select": True}}  # a start that selects


async def pressed(tmp_path):
    """A rig with A selected, one page open, and the person's press in that page just now."""
    rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b")])              # two sessions
    await rig.sessions.poll_once()                                           # listed
    page = rig.terminal.join(Sink())                                         # one page
    await rig.table.call("select", {"session": "0000000a"}, PAGE_CALLER)     # the person selected A
    rig.terminal.report(page, "input", False)                                # a key pressed in the bar
    return rig                                                               # inside the quiet period now


def test_view_commands_refused_inside(tmp_path):
    # Catches: an outside command moving the selection, the tab, a wing or a panel while the person is typing,
    # so that keys meant for one session land in another.
    async def body():
        rig = await pressed(tmp_path)                                        # the person just pressed a key
        view, lines = rig.hub.view, list(rig.cli.lines)                      # the view and the commands run so far
        for name, args in {**VIEW_COMMANDS, **REFUSED_TOO}.items():          # every one of them
            answer = await rig.table.call(name, args, CALLER)                # from outside
            assert answer == {"ok": False, "error": QUIET}, (name, answer)   # refused, with the reason
        assert rig.hub.view == view and rig.cli.lines == lines               # nothing moved, nothing ran
        assert rig.hub.state()["driving"]["outside"] is None                 # no notice: nothing reached a handler
        for name, args in VIEW_COMMANDS.items():                             # the person's own commands
            answer = await rig.table.call(name, args, PAGE_CALLER)           # are never refused by it
            assert answer.get("error") != QUIET, (name, answer)              # whatever their own answer
    asyncio.run(body())


def test_accepted_after(tmp_path):
    # Catches: a quiet period that never ends, or ends late: outside callers locked out after the person stopped.
    async def body():
        rig = await pressed(tmp_path)                                        # the person just pressed a key
        await rig.clock.advance(4.99)                                        # not yet five seconds
        assert (await rig.table.call("tab", {"tab": "diff"}, CALLER)) == {"ok": False, "error": QUIET}
        await rig.clock.advance(0.01)                                        # exactly five: over
        for name, args in {**VIEW_COMMANDS, **REFUSED_TOO}.items():          # every one of them
            if name == "start":                                              # a launch would wait for its entry
                continue                                                     # its own path is tested elsewhere
            answer = await rig.table.call(name, args, CALLER)                # from outside
            assert answer.get("error") != QUIET, (name, answer)              # not the quiet period's refusal
        assert rig.hub.view.selected == "0000000b"                           # the outside select ran
        assert rig.hub.state()["driving"]["outside"]["caller"] == "made-up caller"  # and the notice says who
    asyncio.run(body())


def test_reads_never_refused(tmp_path):
    # Catches: a quiet period that also blocks reads or the session commands that change no view: a script could not
    # see the state, or stop a runaway session, while the person types.
    async def body():
        rig = await pressed(tmp_path)                                        # the person just pressed a key
        never = {"state": {}, "commands": {}, "artifacts": {"session": "0000000b"},
                 "subagents": {"session": "0000000b"}, "logs": {"session": "0000000b"},
                 "stop": {"session": "0000000b"}, "restart": {"session": "0000000b"},
                 "delete": {"session": "0000000b"}}                          # reads and session commands
        for name, args in never.items():                                     # inside the quiet period
            answer = await rig.table.call(name, args, CALLER)                # from outside
            assert answer.get("error") != QUIET, (name, answer)              # never refused by it
        assert (await rig.table.call("state", {}, CALLER))["ok"] is True     # the state was read
        rig.cli.outcomes["run_launch"] = (1, "", "made-up: not trusted\n")  # a start that does not select
        answer = await rig.table.call("start", {"folder": "/home/user/project-1", **CHOICE}, CALLER)
        assert answer == {"ok": False, "error": "made-up: not trusted\n".strip()}  # ran: its own answer
    asyncio.run(body())


def test_a_callers_start_that_selects_never_moves_the_selection_inside_the_quiet_period(tmp_path):
    # Catches: a caller's `start --select` accepted outside the quiet period whose launch ends
    # while the person is typing: the selection moved to the new session 0 s after a press, and the person's next
    # keys went there.
    async def body():
        rig = await pressed(tmp_path)                                        # the person pressed a key, A selected
        await rig.clock.advance(6.0)                                         # paused: the call is accepted
        gate, original = asyncio.Event(), rig.cli.run_launch                 # a launch that takes its time

        async def run_launch(line):
            """The launch, then its session listed."""
            result = await original(line)                                    # recorded
            await gate.wait()                                                # slow
            rig.cli.entries = rig.cli.entries + [entry("0000000c")]          # listed
            return result                                                    # code 0
        rig.cli.run_launch = run_launch                                      # used by the caller's start
        call = asyncio.create_task(rig.table.call("start", {"folder": "/home/user/project-1", "select": True, **CHOICE}, CALLER))
        await rig.settle()                                                   # accepted, launching
        await rig.clock.advance(20.0)                                        # slow
        rig.terminal.report(1, "input", True)                                # the person types again, in A
        gate.set()                                                           # the launch ends now
        answer = await call                                                  # the start's answer
        assert rig.hub.view.selected == "0000000a"                           # the person's row stays selected
        assert answer["ok"] and answer["result"]["key"] == "0000000c"        # it started
        assert answer["result"]["selected"] is False and "typing" in answer["result"]["note"]  # and said why
    asyncio.run(body())
