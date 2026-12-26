"""Starting: the new session is the entry that is new in the list for its folder; launches in one folder
run one at a time; several new entries select none. The fake CLI's launch adds the entries a supervisor would.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

FOLDER = "/home/user/project-1"                                              # where the sessions run


def launches_add(rig, *batches, gate: "asyncio.Event | None" = None):
    """Make each launch (with or without a pty) add the next batch of entries to the list, as the supervisor
    does; with `gate`, a caller's launch waits for it first (a launch that takes its time)."""
    queue = list(batches)                                                    # one batch per launch, in order
    original_run = rig.cli.run_launch                                        # recorded by the fake

    async def run_launch(line):
        """A caller's launch: recorded, then its entries appear."""
        result = await original_run(line)                                    # the fake records the line
        if gate is not None:                                                 # held until the test releases it
            await gate.wait()                                                # the launch is still running
        rig.cli.entries = rig.cli.entries + list(queue.pop(0))               # the new sessions are listed
        return result                                                        # as scripted

    rig.cli.run_launch = run_launch                                          # used by `start_for_caller`
    return queue                                                             # what is left to add


def test_new_session_found_by_difference(tmp_path):
    # Catches: a start that takes an older session of the folder, one of another folder, or an interactive one
    # for the new session (`claude --bg` ignores --session-id, so the difference is the only rule).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b", cwd="/home/user/project-2")])  # already there
        launches_add(rig, [entry("0000000c", cwd="/home/user/project-2"),    # another folder, same moment
                           {"pid": 77, "cwd": FOLDER, "kind": "interactive", "startedAt": 1794509000000,
                            "sessionId": "00000000-0000-4000-8000-0000000000c1"},  # an interactive one there
                           entry("0000000d")])                               # the new one
        started = await rig.lifecycle.start_for_caller(FOLDER + "/", None, select=False, caller="made-up caller", **CHOICE)
        assert started.row.key == "0000000d" and started.several == () and started.error is None
        assert started.row.caller == "made-up caller"                        # the answer names its caller
        await rig.sessions.poll_once()                                       # the next poll
        assert rig.row("0000000d").caller == "made-up caller"                # the window shows it too
        assert rig.hub.view.selected is None and rig.ptys == []              # not asked to select: nothing moved
        assert rig.lifecycle.find_new_session(rig.sessions.rows(), rig.sessions.rows(), FOLDER) == ()  # nothing new
    asyncio.run(body())


def test_same_folder_launches_one_at_a_time(tmp_path):
    # Catches: two launches in one folder overlapping, so that each sees both new entries and neither can tell
    # its own session apart (or each takes the other's).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        gate = asyncio.Event()                                               # the first launch takes its time
        launches_add(rig, [entry("0000000c")], [entry("0000000d")], gate=gate)  # one new entry per launch
        first = asyncio.create_task(rig.lifecycle.start_for_caller(FOLDER, None, False, "made-up one", **CHOICE))
        second = asyncio.create_task(rig.lifecycle.start_for_caller(FOLDER, None, False, "made-up two", **CHOICE))
        await rig.settle()                                                   # both started; the first is launching
        assert [n for n, _cwd in rig.cli.calls].count("run_launch") == 1     # the second waits for the folder
        gate.set()                                                           # the first launch ends
        one, two = await first, await second                                 # both done
        assert (one.row.key, two.row.key) == ("0000000c", "0000000d")        # each found its own
        assert [n for n, _cwd in rig.cli.calls].count("run_launch") == 2     # one after the other
    asyncio.run(body())


def test_several_new_entries_select_none(tmp_path):
    # Catches: a start that selects (and attaches to) one of several sessions that appeared at once in its
    # folder: one of them was started by someone else, and keys would then go to the wrong session.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        launches_add(rig, [entry("0000000c"), entry("0000000d")])            # two appear at once
        started = await rig.lifecycle.start_for_caller(FOLDER, None, select=True, caller="made-up caller", **CHOICE)
        assert started.row is None and [r.key for r in started.several] == ["0000000d", "0000000c"]
        assert rig.hub.view.selected is None and rig.ptys == []              # nothing selected, nothing attached
        assert rig.hub.state()["terminal"]["note"] is None                   # a caller's start writes nothing in the pane
    asyncio.run(body())


def test_a_persons_start_never_takes_the_pane_back_from_the_person(tmp_path):
    # Catches: the person's start selecting and attaching its new session after the
    # person went back to work (↵ on the row they were on, the same key): their next keystrokes land in the new
    # session. And «not started» written over that row's live pane.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # the session in hand
        await rig.sessions.poll_once()                                       # listed
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # this page owns the size
        await rig.table.call("select", {"session": "0000000a", "open": True}, PAGE_CALLER)  # working in it
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, "prompt": "made-up", **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch runs in the pane
        rig.pty.end(0)                                                       # it ended; no entry listed yet
        await rig.settle()                                                   # the start reads the list
        await rig.table.call("select", {"session": "0000000a", "open": True}, PAGE_CALLER)  # ↵ on it again
        rig.terminal.send_input(page, b"for A, part 1 ")                     # back to work
        rig.cli.entries = rig.cli.entries + [entry("0000000c")]              # the new session is listed now
        await rig.clock.advance(1.0)                                         # the start's next read finds it
        answer = await start                                                 # the start ends
        rig.terminal.send_input(page, b"part 2\r")                           # the person goes on typing
        assert answer["ok"] and answer["result"]["key"] == "0000000c"        # it did start
        assert rig.hub.view.selected == "0000000a"                           # the person's row stays selected
        assert rig.ptys[-1].opened.argv == ("claude", "attach", "0000000a")  # and in the pane
        assert rig.ptys[-1].fed == [b"for A, part 1 ", b"part 2\r"]          # every byte reached A
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))  # one more start
        await rig.settle()                                                   # launching
        await rig.table.call("select", {"session": "0000000a", "open": True}, PAGE_CALLER)  # back to A at once
        await start                                                          # no new session listed: «not started»
        t = rig.hub.state()["terminal"]                                      # A's pane
        assert (t["kind"], t["alive"], t["note"]) == ("attach", True, None)  # no note written over it
    asyncio.run(body())


def test_a_folder_typed_through_a_link_is_resolved_found_and_said_started(tmp_path):
    # Catches: a start whose folder is typed through a link (`/home` → `/var/home`
    # on this machine) answered «not started» while its session runs unseen, and `link/..` collapsed lexically.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", cwd="/var/home/user/project-1")])  # listed under the real path
        rig.fs.add_dir("/var/home/user/project-1")                           # the real folder
        rig.fs.add_dir("/var/home/other/y")                                  # where `link/../y` really is
        rig.fs.links["/home"] = "/var/home"                                  # this machine's link
        rig.fs.add_link("/var/home/user/link", "/var/home/other/deep")       # a link inside it
        launches_add(rig, [entry("0000000c", cwd="/var/home/user/project-1")], [])  # listed there; then nothing
        started = await rig.lifecycle.start_for_caller("/home/user/project-1", None, False, "made-up caller", **CHOICE)
        assert started.row.key == "0000000c" and started.row.caller == "made-up caller"  # found, with its caller
        launched = next(line for line in rig.cli.lines if line.argv[1] == "--bg")  # the launch line
        assert launched.cwd == "/var/home/user/project-1"                    # run in the folder as resolved
        rig.join()                                                           # a page
        start = asyncio.create_task(rig.lifecycle.start_for_person("//home/user/project-1", **CHOICE))  # two slashes
        await rig.settle()                                                   # launching
        assert rig.pty.opened.cwd == "/var/home/user/project-1"              # resolved, one spelling
        rig.cli.entries = rig.cli.entries + [entry("0000000d", cwd="/var/home/user/project-1")]  # listed
        rig.pty.end(0)                                                       # the launch ends
        assert (await start).row.key == "0000000d" and rig.hub.view.selected == "0000000d"  # found and selected
        rig.cli.outcomes["run_launch"] = (1, "", "made-up refusal\n")        # the next launch fails at once
        await rig.lifecycle.start_for_caller("/home/user/link/../y", None, False, "made-up caller", **CHOICE)
        launched = [line for line in rig.cli.lines if line.argv[1] == "--bg"][-1]  # its line
        assert launched.cwd == "/var/home/other/y"                           # `..` after the link, as the system does
    asyncio.run(body())


def test_a_list_that_cannot_be_read_after_the_launch_is_not_known_rather_than_not_started(tmp_path):
    # Catches: a launch that ended with code 0, after which every read of the list failed,
    # answered «not started» although the list was never read.
    async def body():
        from ade.model.command_line import CliError, CliResult, CommandLine  # a failing list
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        start = asyncio.create_task(rig.lifecycle.start_for_person(FOLDER, **CHOICE))  # a person's start
        await rig.settle()                                                   # launching
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # every read fails now
        rig.pty.end(0)                                                       # the launch ended well
        for _ in range(6):                                                   # the bounded reads
            await rig.settle()                                               # one read
            await rig.clock.advance(1.0)                                     # a second
        started = await start                                                # done
        assert started.row is None and started.error.startswith("not known whether a session started")
        assert "made-up list failure" in started.error                       # with the list's own words
        assert rig.hub.state()["terminal"]["note"].startswith("not known whether a session started")
    asyncio.run(body())


def test_a_persons_launch_and_a_callers_in_one_folder_run_one_at_a_time(tmp_path):
    # Catches: a person's launch and a caller's in the same folder running at
    # once (each would take the other's new session), the folder spelled two ways or one.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", cwd="/var/home/user/p")])     # one session there
        rig.fs.add_dir("/var/home/user/p")                                   # the real folder
        rig.fs.links["/home"] = "/var/home"                                  # this machine's link
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        person = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/p", **CHOICE))  # a person's, through the link
        await rig.settle()                                                   # its launch runs in the pane
        caller = asyncio.create_task(rig.lifecycle.start_for_caller("/var/home/user/p", None, False, "c", **CHOICE))  # the same
        await rig.settle()                                                   # the caller waits for the folder
        assert [n for n, _c in rig.cli.calls].count("run_launch") == 0       # not launched meanwhile
        rig.cli.outcomes["run_launch"] = (1, "", "made-up refusal\n")        # (its own launch fails at once)
        rig.pty.end(1)                                                       # the person's launch ends
        await person                                                         # its start is over
        await caller                                                         # then the caller's ran
        assert [n for n, _c in rig.cli.calls].count("run_launch") == 1       # one after the other
    asyncio.run(body())


def test_a_second_start_in_the_pane_is_refused_and_callers_elsewhere_are_not_held(tmp_path):
    # Catches: a second start queued silently behind a launch that waits on its dialog, then
    # firing later and closing the row the person had opened; and callers' starts in other folders held behind it.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        first = asyncio.create_task(rig.lifecycle.start_for_person(FOLDER, **CHOICE))  # its launch waits on a dialog
        await rig.settle()                                                   # in the pane
        try:
            await rig.lifecycle.start_for_person("/home/user/project-2", **CHOICE)     # a second one
        except RuntimeError as error:                                        # refused at once
            assert "a launch is running in the pane" in str(error)           # said why
        else:
            raise AssertionError("a second start was queued behind the first")
        rig.cli.outcomes["run_launch"] = (1, "", "made-up refusal\n")        # callers' launches end at once
        same = asyncio.create_task(rig.lifecycle.start_for_caller(FOLDER, None, False, "one", **CHOICE))  # the same folder
        await rig.settle()                                                   # it waits on the person's folder now
        other = asyncio.create_task(rig.lifecycle.start_for_caller("/home/user/project-3", None, False, "two", **CHOICE))
        try:                                                                 # another folder: never held by `same`
            done = await asyncio.wait_for(other, 2.0)                        # bounded: a failure, not a hang
        except TimeoutError:                                                 # held behind the waiting caller
            raise AssertionError("a caller's start in another folder was held behind one waiting on its folder")
        assert done.error == "made-up refusal" and not same.done()           # elsewhere: run; here: waits
        assert [cwd for name, cwd in rig.cli.calls if name == "run_launch"] == ["/home/user/project-3"]  # one ran
        rig.pty.end(1)                                                       # the first launch ends
        await first                                                          # its start is over
        await same                                                           # then the same folder's
    asyncio.run(body())


def test_a_callers_start_that_selects_attaches_by_the_rest_never_at_once(tmp_path):
    # Catches: a caller's selected session attached explicitly (no rest, and a session not
    # running at that moment would be restarted); a caller's select follows the attach rule.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.join()                                                           # a page
        launches_add(rig, [entry("0000000c")])                               # the new session
        started = await rig.lifecycle.start_for_caller(FOLDER, None, select=True, caller="made-up caller", **CHOICE)
        assert started.selected and rig.hub.view.selected == "0000000c"      # selected
        assert rig.ptys == []                                                # not attached at once
        await rig.clock.advance(0.4)                                         # the rest, a fresh read
        assert rig.pty.opened.argv == ("claude", "attach", "0000000c")       # then attached
    asyncio.run(body())
