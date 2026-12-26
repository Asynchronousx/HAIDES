"""One table and two ways in: every command answers the same through the page's route and through the
control endpoint, except these differences, each asserted here by its name: a person's start runs in
the pane and is never capped, a caller's runs without a pty under the cap; the person's commands are refused at the
control endpoint; a caller's command is noticed and logged; a caller's view change waits for the quiet period.
"""
import asyncio                                                               # the in-process servers
from dataclasses import replace                                              # a cap set for one test
from pathlib import Path                                                     # the fixtures' home

from ade.model.settings import Settings                                      # the defaults
from ade.usecases.commands import FAMILIES                                   # every family's specs
from ade.usecases.commands.table import PAGE_CALLER, QUIET, Caller, Via             # the two ways in
from tests.api.control_served import served_with_control                     # the page and the endpoint, one port
from tests.fakes.app import fake_adapters                                    # the fakes
from tests.usecases.rig import Rig, entry                                    # the real wiring, the table called directly
from tests.start_choice import CHOICE                                        # every start's model and effort

HOME = Path("/home/user")                                                    # the fixtures' made-up home
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller with no session
FOLDER = "/home/user/project-1"                                              # where a start runs
ARGS = {                                                                     # valid arguments for each command
    "diff": {"session": "00000001"}, "file-diff": {"session": "00000001", "path": "a.py"},
    "ls": {"session": "00000001"}, "file": {"session": "00000001", "path": "a.py"},
    "artifacts": {"session": "00000001"}, "subagents": {"session": "00000001"},
    "subagent-items": {"session": "00000001", "agent": "a1"}, "logs": {"session": "00000001"},
    "select": {"session": "00000002"}, "open-file": {"path": "a.py"}, "open-link": {"text": "./a.py"},
    "reveal-link": {"text": "./a.py"},                                       # a clicked path, in its folder
    "reveal-file": {"path": "a.py"}, "open-default": {"path": "a.py"},       # a Files row's two acts
    "wing": {"wing": "bar", "shown": True}, "collapse": {"section": "files", "collapsed": True},
    "palette": {"name": "dark"}, "font": {"family": "x"}, "size": {"px": 14}, "corners": {"value": "round"},
    "style": {"value": "minimal"},                                           # the signs as thin lines
    "edge-peek": {"value": "off"},                                           # the edge peek off
    "import-palette": {"source": "file", "value": "/x.json"}, "start": {"folder": "relative/x"},
    "stop": {"session": "00000001"}, "restart": {"session": "00000001"}, "delete": {"session": "00000001"},
    "tab": {"tab": "diff"}, "widths": {"file": 600},
    "diff-unfold": {"path": "a.py", "unfolded": True},                       # one file of the Diff tab
    "worktree": {"path": "/home/user/x"}, "worktrees": {"session": "00000001"},  # a worktree; the session's
    "hide": {"session": "00000003"}, "restore": {"session_id": "00000000-0000-4000-8000-0000000000ff"},  # by its id
    "forget": {"session_id": "00000000-0000-4000-8000-0000000000ff"},
    "rename": {"session": "00000002", "label": "made-up label"},             # the app's own label
    "pin": {"session": "00000002", "pinned": True},                          # on top of the list
    "move": {"session": "00000003", "before": "00000001"},                   # put by hand above another
    "filter-folder": {}, "filter-source": {}, "filter-working": {"on": False}, "filter-leading": {"on": False}, "filter-clis": {"on": False},  # every folder, account, session again
    "group": {"session": "00000003", "with": "00000001"}, "ungroup": {"group": "group:1"},  # the two in one; its end
    "group-move": {"group": "group:1", "before": "00000002"}, "group-set": {"group": "group:1", "folded": True},
    "adopt": {"session": "00000001"},                                        # taken as the app's own
    "end-shell": {"slot": 0},                                                # the drawer's ✕: no shell runs there
    "resumable": {"folder": "/home/user/project-1"},                         # the panel's past conversations
    "start-choice": {"folder": "/home/user/project-1"},                      # what a start begins with there
    "resume": {"session_id": "00000000-0000-4000-8000-0000000000ff", "folder": "relative/x"},  # refused at once
    "account": {}, "account-login": {},                                      # the account row's two, no argument
    "account-add": {"name": "made-up", "folder": "/home/user/.claude-made-up"},  # one more account
    "account-rename": {"source": "made-up", "name": "other"},                # called something else
    "account-default": {"source": "made-up"},                                # what a start of the person's runs on
    "account-cancel": {},                                                    # no sign-in runs: refused in words
    "account-forget": {"source": "made-up"},                                 # and it goes again
    "reference": {"path": "a.py", "first": 1},                               # a line of a file, for the input
    "dropped": {"paths": ["/home/user/a.png"]},                              # a file dropped on the session
    "file-formatted": {"session": "00000001", "path": "a.md"},               # a Markdown file (which one: the setting)
    "file-view": {"kind": "markdown", "value": "text"},                      # that kind's other view
    "file-picture": {"session": "00000001", "path": "a.png"},                # a picture
    "trust": {"session_id": "00000000-0000-4000-8000-0000000000ff", "folder": "relative/x"},  # refused at once
    "lead-on": {"session": "00000001"}, "lead-yes": {"session": "00000001", "kind": "account"}, "lead-no": {"session": "00000001", "kind": "account"},
    "lead-words": {"session": "00000001"},  # who leads; a yes to it
    "out": {"session": "00000001"}, "back": {"session": "00000001"},         # a session's own window
}
STATED = {"delete", "setting", "folders", "pick-folder", "bring", "carry", "forget", "forget-all", "shell", "open-shell",
          "lead-on", "lead-off", "lead-yes", "lead-no", "lead-words",                                 # who leads the others
          "out", "back",                                                     # a session's own window
          "end-shell", "resumable", "resume", "trust", "account", "account-login", "account-logout",  # a person's: refused at the
          "account-add", "account-rename", "account-forget", "account-default", "account-cancel",  # an account beside that one
          "agent-view-close", "open-default", "hide-all", "first-offer", "reference", "dropped"}  # endpoint (`forget` among them, the
                                                                             # agent view's row's trash, a Files
                                                                             # row's opener, the edit mode's
                                                                             # head control, the two texts for
                                                                             # the session's own input)


def test_same_answer_page_and_control(tmp_path):
    # Catches: a command whose handler differs by the way in (a second path for callers), a command the control
    # endpoint cannot reach, or a page that is answered differently from a caller for the same call.
    async def body():
        async with served_with_control(tmp_path / "p", fake_adapters(tmp_path / "p", home=HOME)) as (page_b, page), \
                served_with_control(tmp_path / "c", fake_adapters(tmp_path / "c", home=HOME)) as (control_b, control):
            await page_b.sessions.poll_once()                                # the fixture's three sessions …
            await control_b.sessions.poll_once()                             # … on both backends alike
            names = [spec["name"] for spec in page_b.table.listing()]        # the table, as it lists itself
            assert len(names) == 115 and STATED <= set(names)                 # the whole table
            order = ["state"] + [n for n in names if n != "state" and n not in STATED]  # the state before any notice
            bearer = {"Authorization": f"Bearer {control_b.access.token}"}   # the caller's token
            for name in order:                                               # each command, in the same order on both
                args = ARGS.get(name, {})                                    # valid arguments
                by_page = await (await page.post(f"/{page_b.access.secret}/command",
                                                 json={"name": name, "args": args})).json()  # as `js/api` sends it
                by_control = await (await control.post("/control", headers=bearer,
                                                       json={"command": name, "args": args, "caller": None})).json()
                assert by_page == by_control, (name, by_page, by_control)    # the same answer
            assert order[1:] == sorted(set(names) - STATED - {"state"})      # every other command was asked
    asyncio.run(body())


async def reads_done(rig, task) -> dict:
    """The answer of a start once its bounded reads of the list after the launch have run on the fake clock."""
    for _ in range(6):                                                       # the reads, one second apart
        await rig.settle()                                                   # one read
        await rig.clock.advance(1.0)                                         # a second
    return await task                                                        # done


def view_changers() -> list[str]:
    """The commands that change the shared view, by their specs: refused to a caller in the quiet period."""
    return sorted(s.name for f in FAMILIES for s in f.SPECS if s.changes_view)  # as the table reads them


def test_stated_differences_hold(tmp_path):
    # Catches: a caller's start run in the pane or past the cap, a person's start capped, a person's command that
    # a caller can run, an outside command that leaves no notice or log line (or a page's that does), and a caller
    # moving the view while the person is pressing keys.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b")])           # two live sessions
        await rig.sessions.poll_once()                                       # listed
        page, _sink = rig.join()                                             # one page open
        rig.settings.get = lambda: replace(Settings(), cap=1)                # the person set a cap of one
        # `start`: a caller's is refused by the cap and runs nothing; a person's is never capped and runs in the pane
        capped = await rig.table.call("start", {"folder": FOLDER, **CHOICE}, CALLER)
        assert capped == {"ok": False, "error": "the cap of 1 live background sessions is reached: nothing was started"}
        assert rig.ptys == [] and "run_launch" not in [n for n, _cwd in rig.cli.calls]  # nothing ran
        person = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch is in the pane
        assert rig.pty.opened.argv[:2] == ("claude", "--bg") and rig.pty.opened.cwd == FOLDER  # a pty, the same line
        rig.pty.end(0)                                                       # it ends (no new session: said)
        assert (await reads_done(rig, person))["error"] == "not started (exit code 0)"  # past the cap, in the pane
        rig.settings.get = lambda: Settings()                                # no cap
        await reads_done(rig, asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, CALLER)))  # uncapped
        assert ("run_launch", FOLDER) in rig.cli.calls and len(rig.ptys) == 1  # run without a pty
        # `delete`, `setting`: the person's, refused to a caller before any handler
        for name, args in (("delete", {"session": "0000000b"}), ("setting", {"name": "cap", "value": "2"})):
            assert await rig.table.call(name, args, CALLER) == {
                "ok": False, "error": f"{name}: only the person does this, in HAIDES's window"}
        # the notice and the log: a caller's command, never a page's
        rig.log.events.clear()                                               # from here on
        before = rig.hub.state()["driving"]["outside"]                       # the caller's start, noticed
        assert (before["command"], before["caller"]) == ("start", "a script")  # with its caller
        await rig.table.call("tab", {"tab": "diff"}, PAGE_CALLER)            # the person's
        assert rig.hub.state()["driving"]["outside"] == before and rig.log.events == []  # neither noticed nor logged
        await rig.table.call("tab", {"tab": "session"}, CALLER)              # a caller's
        assert rig.hub.state()["driving"]["outside"]["command"] == "tab"     # noticed
        assert [e[1]["command"] for e in rig.log.events if e[0] == "command"] == ["tab"]  # one line
        # the quiet period: a caller's view change waits; the page's, reads and a start do not
        rig.terminal.report(page, "input", False)                            # the person pressed a key
        quiet = {"ok": False, "error": QUIET}                  # the refusal's words
        assert view_changers() == ["account-cancel", "account-forget", "account-login", "account-logout", "adopt", "back", "centre", "close-file", "collapse", "diff-unfold", "dropped", "end-shell", "filter",
                                   "filter-clis", "filter-folder",           # the row of the CLIs' signs; its one folder
                                   "filter-leading", "filter-source",        # its «Leading»; the accounts left out
                                   "filter-working",                         # the filter's «Working»
                                   "fold", "group", "group-move", "group-set", "hide", "hide-all", "lead-words", "move",
                                   "next-waiting",
                                   "open-file", "open-link", "open-shell", "open-window", "out", "pin", "reference", "rename", "restore", "resume",
                                   "reveal-file", "reveal-link",
                                   "select", "shell", "show-subagent", "tab", "toggle-branch", "trust", "unfold", "ungroup", "widths",
                                   "wing", "worktree"]                       # as specified: every command that
                                                                             # changes what the page shows, in
                                                                             # the order of their names
        for name in view_changers():                                         # each by its name
            args = ARGS.get(name, {})                                        # valid arguments
            person = {"ok": False, "error": f"{name}: only the person does this, in HAIDES's window"}  # its words
            assert await rig.table.call(name, args, CALLER) == (person if name in STATED else quiet), name  # a caller
                                                                             # waits; a person's command never runs
            assert await rig.table.call(name, args, PAGE_CALLER) != quiet, name  # the person does not
        assert await rig.table.call("start", {"folder": "relative/x", "select": True, **CHOICE}, CALLER) == quiet  # selects
        for name in ("state", "diff", "logs", "stop", "restart", "start"):   # never asked
            assert await rig.table.call(name, ARGS.get(name, {}), CALLER) != quiet, name
    asyncio.run(body())
