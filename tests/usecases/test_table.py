"""`Table.call`: its checks in their written order (`usecases/commands/table.py`), the record of an outside command (the
notice and one log line, never the arguments), and handlers that answer with their use case's own text.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the two ways in
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller with no session


def test_checks_in_order_arguments_person_quiet(tmp_path):
    """Arguments first (even for a person's command, even inside the quiet period), then a person's command at
    the control endpoint, then the quiet period."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        page = rig.terminal.join(Sink())                                     # a page
        rig.terminal.report(page, "input", True)                             # the person is typing
        assert await rig.table.call("shell", {"shown": "yes"}, CALLER) == {
            "ok": False, "error": "shell: argument 'shown' must be true or false, not 'yes'"}
        assert await rig.table.call("delete", {"session": "0000000a"}, CALLER) == {
            "ok": False, "error": "delete: only the person does this, in HAIDES's window"}
        assert await rig.table.call("setting", {"name": "cap", "value": "3"}, CALLER) == {
            "ok": False, "error": "setting: only the person does this, in HAIDES's window"}
        assert await rig.table.call("tab", {"tab": "nope"}, CALLER) == {
            "ok": False, "error": "tab: argument 'tab' must be one of the choices ['session', 'diff', 'shell'], not 'nope'"}
        assert await rig.table.call("tab", {}, CALLER) == {
            "ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"}
        assert (await rig.table.call("delete", {"session": "0000000a"}, PAGE_CALLER))["error"].startswith("`claude rm")  # it ran
    asyncio.run(body())


def test_an_outside_command_is_noticed_and_logged_without_its_arguments(tmp_path):
    """A command that ran shows the notice with its caller; every outside call is one log line of name, caller,
    kind and outcome; the page's own commands are neither."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        await rig.table.call("tab", {"tab": "diff"}, PAGE_CALLER)            # the person's own: not recorded
        assert rig.hub.state()["driving"]["outside"] is None and rig.log.events == []
        await rig.table.call("tab", {"tab": "session"}, CALLER)              # from outside: ran
        await rig.table.call("open-file", {"path": "../secret"}, CALLER)     # ran, refused by its handler
        await rig.table.call("delete", {"session": "0000000a"}, CALLER)      # refused before any handler
        assert rig.hub.state()["driving"]["outside"] == {"command": "open-file", "caller": "a script",
                                                         "at": 1_800_000_000.0}  # the last that ran
        assert [e for e in rig.log.events if e[0] == "command"] == [
            ("command", {"command": "tab", "caller": "a script", "command_kind": "open", "outcome": "ok"}),
            ("command", {"command": "open-file", "caller": "a script", "command_kind": "open", "outcome": "refused"}),
            ("command", {"command": "delete", "caller": "a script", "command_kind": "person", "outcome": "refused"})]
    asyncio.run(body())


def test_handlers_answer_their_use_cases_text(tmp_path):
    """An unknown session lists the candidates; stop does not apply to a session with no process; a refused
    delete answers Claude Code's message as written and runs nothing further; open-file stays in the checkout."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a", name="made-up twin"), entry("0000000b", name="made-up twin"),
                             entry("0000000c", pid=None)])                   # two of one name; one not running
        await rig.sessions.poll_once()                                       # listed
        assert await rig.table.call("stop", {"session": "made-up twin"}, PAGE_CALLER) == {
            "ok": False, "error": "no single session is named 'made-up twin': candidates 0000000b, 0000000a"}
        assert await rig.table.call("stop", {"session": "0000000c"}, PAGE_CALLER) == {
            "ok": False, "error": "made-up text 0000000c is not running, so nothing is left to stop: open it to go "
                                  "on, or hide it"}
        rig.cli.outcomes["remove"] = (1, "", "made-up refusal\n")            # `claude rm` refuses
        before = len(rig.cli.calls)                                          # what ran so far
        assert await rig.table.call("delete", {"session": "0000000c"}, PAGE_CALLER) == {
            "ok": False, "error": "made-up refusal"}                         # as written
        assert [n for n, _c in rig.cli.calls[before:]] == ["remove", "list_raw"]  # nothing further
        assert await rig.table.call("open-file", {"path": "/etc/passwd"}, PAGE_CALLER) == {
            "ok": False, "error": "open-file takes a path inside the selected session's checkout, not '/etc/passwd'"}
        answer = await rig.table.call("open-file", {"path": "src/./a.py"}, PAGE_CALLER)  # inside
        assert answer["ok"] and answer["result"]["file"] == "src/a.py"       # one spelling
        assert rig.hub.state()["panels"]["file"] == {"path": "src/a.py", "mode": "text", "note": None, "file_kind": "code"}
    asyncio.run(body())


def test_a_failed_or_silent_stop_or_restart_is_an_error_with_its_own_text(tmp_path):
    # Catches: `restart` refused by Claude Code (exit 1, «Workspace not trusted…») or a `stop`
    # that never answered (code None) answered `ok: true`, so the page says nothing and the row stays as it was.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one live session
        await rig.sessions.poll_once()                                       # listed
        rig.cli.outcomes["respawn"] = (1, "", "Workspace not trusted when dispatching a background session\n")
        rig.cli.outcomes["stop"] = (None, "", "")                            # timed out
        assert await rig.table.call("restart", {"session": "0000000a"}, PAGE_CALLER) == {
            "ok": False, "error": "Workspace not trusted when dispatching a background session"}  # as written
        assert await rig.table.call("stop", {"session": "0000000a"}, PAGE_CALLER) == {
            "ok": False, "error": "`claude stop 0000000a` did not answer in time"}  # said, not ok
        rig.cli.outcomes["stop"] = (0, "", "")                               # it works now
        assert (await rig.table.call("stop", {"session": "0000000a"}, PAGE_CALLER))["ok"] is True
    asyncio.run(body())


def test_a_handler_gets_the_checked_arguments(tmp_path):
    # Catches: a handler given the arguments as sent rather than as checked: a null that
    # means «left out» would reach the use case as a value (`tab: null` is «the other tab», not an error).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        answer = await rig.table.call("tab", {"tab": None}, PAGE_CALLER)     # null: left out
        assert answer["ok"] and answer["result"]["tab"] == "diff"            # the other tab
    asyncio.run(body())


def test_an_internal_error_is_answered_and_logged_and_an_unknown_outside_command_is_logged(tmp_path):
    # Catches: a bug in a handler (an AttributeError) answered like a refusal and
    # leaving no trace; an unknown command from outside leaving no log line.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed

        async def broken(row, explicit=False):
            """A bug in the terminal."""
            raise AttributeError("'NoneType' object has no attribute 'id'")  # not a refusal
        rig.terminal.attach = broken                                         # called by `select`
        answer = await rig.table.call("select", {"session": "0000000a"}, PAGE_CALLER)
        assert answer == {"ok": False, "error": "'NoneType' object has no attribute 'id'"}  # answered
        assert ("command.error", {"command": "select", "caller": "the person",
                                  "error": "AttributeError: 'NoneType' object has no attribute 'id'"}) in rig.log.events
        await rig.table.call("stop", {"session": "nobody"}, PAGE_CALLER)     # a refusal: not an internal error
        assert [e for e in rig.log.events if e[0] == "command.error"] == [  # only the bug
            ("command.error", {"command": "select", "caller": "the person",
                               "error": "AttributeError: 'NoneType' object has no attribute 'id'"})]
        assert await rig.table.call("no-such", {}, CALLER) == {"ok": False, "error": "unknown command: no-such"}
        assert ("command", {"command": "no-such", "caller": "a script", "command_kind": "unknown",
                            "outcome": "refused"}) in rig.log.events          # an outside call, logged
    asyncio.run(body())


def test_open_window_does_not_hold_the_loop(tmp_path):
    # Catches: `open-window` running the browser's installed-check (up to 5 s) on the event loop, so
    # that every page, poll and pty waits behind it.
    async def body():
        import time                                                          # a blocking browser, made up
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        ticks = []                                                           # what the loop did meanwhile

        def slow_open(url):
            """A browser check that blocks for a moment."""
            time.sleep(0.3)                                                  # blocking, as `flatpak info` is
        rig.browser.open_window = slow_open                                  # the backend's browser

        async def ticker():
            """The loop's other work."""
            for _ in range(5):                                               # a few turns
                ticks.append(1)                                              # one
                await asyncio.sleep(0.02)                                    # a pause
        task = asyncio.create_task(ticker())                                 # beside the command
        rig.backend.access.port = 1234                                       # as after the bind
        assert (await rig.table.call("open-window", {}, PAGE_CALLER))["ok"]  # opened
        assert len(ticks) >= 3                                               # the loop went on meanwhile
        await task                                                           # done
    asyncio.run(body())
