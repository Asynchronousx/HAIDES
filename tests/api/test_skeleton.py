"""The thin real path, in process, no browser: the state socket pushes the empty state, and a command
that is not built yet answers so, with the stage that builds it.
"""
import asyncio                                                               # the in-process server
import json                                                                  # the fixture
from pathlib import Path                                                     # its place

from ade.adapters.claude.source import SIGN                                  # the drawing that stands for Claude Code
from ade.model.cli_cells import cells_of                                     # as it is pushed
from ade.api.server import ANSWERED_AT                                       # the number a command's answer names
from ade.model.may import ONLY_LEAD                                          # what the page is told
from tests.api.served import served                                          # the served backend

EMPTY = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "state-empty.json").read_text(encoding="utf-8"))
EMPTY["sources"] = [{"id": "", "label": "Claude Code", "cli": "claude", "runs": "claude --bg", "account": "",
                     "name": "Claude Code", "sign": cells_of(SIGN), "line": SIGN,
                     "can": ["account", "agent_view", "carry", "delete", "leads", "logout", "pages", "told", "worktree"]}]


def test_empty_state_pushed(tmp_path):
    """A page that opens the state socket gets `{type: state, state, n}` at once: the fixture, and the CLI there is, whose
    sign stands on the first row that comes; the number of the tree with it."""
    async def body():
        async with served(tmp_path) as (backend, client):
            socket = await client.ws_connect(f"/{backend.access.secret}/state")  # as `js/api.openState` does
            frame = await asyncio.wait_for(socket.receive_json(), 5)         # the first frame, unasked
            assert frame == {"type": "state", "state": EMPTY, "n": backend.hub.pushed}  # the whole empty tree
            second = await client.ws_connect(f"/{backend.access.secret}/state")  # a second page
            assert (await asyncio.wait_for(second.receive_json(), 5))["state"] == EMPTY  # draws the same state
            await socket.close()                                             # the pages leave
            await second.close()
            await asyncio.sleep(0)                                           # the handlers see the close
    asyncio.run(body())


def test_an_answer_names_the_tree_it_was_given_at(tmp_path):
    """A command that changes what is drawn is answered with the number of the push that shows it; one that changes
    nothing, or is refused, with the number of the last one: the page knows then that it has drawn it already."""
    async def body():
        async with served(tmp_path) as (backend, client):
            socket = await client.ws_connect(f"/{backend.access.secret}/state")
            first = await asyncio.wait_for(socket.receive_json(), 5)         # as it is

            async def at(name: str, **args) -> int:
                """One command; the number its answer names."""
                answer = await client.post(f"/{backend.access.secret}/command", json={"name": name, "args": args})
                return int(answer.headers[ANSWERED_AT])

            assert await at("select", session="00000001") == first["n"]      # refused: nothing to wait for
            wide = await at("zoom", percent=140)                             # a push
            shown = await asyncio.wait_for(socket.receive_json(), 5)
            # Catches: a number that is not the one of the frame which shows the change: the page would wait, or not.
            assert (shown["n"], shown["state"]["settings"]["values"]["zoom"]) == (wide, 140) and wide > first["n"]
            assert await at("zoom", percent=140) == wide                     # the same again: no push, no new number
            await socket.close()
            await asyncio.sleep(0)                                           # the handler sees the close
    asyncio.run(body())


def test_unbuilt_command_answers_not_built(tmp_path):
    """A known command answers `not built: <name> (stage <n>)` with the stage that owns it; an unknown one and a
    malformed request are refused; all with the table's `{ok: false, error}` shape."""
    async def body():
        async with served(tmp_path) as (backend, client):
            url = f"/{backend.access.secret}/command"                        # where `js/api.sendCommand` posts

            async def call(payload):
                """One POST; its status and its JSON answer."""
                response = await client.post(url, json=payload)              # as the page sends it
                return response.status, await response.json()                # what the page reads

            assert await call({"name": "select", "args": {"session": "00000001"}}) == (  # its handler runs; no poll yet
                200, {"ok": False, "error": "no single session is named '00000001'"})
            assert await call({"name": "open-link", "args": {"text": "./a.py"}}) == (  # its handler runs; nothing selected
                200, {"ok": False, "error": "not opened: ./a.py names a file, and no session is selected"})
            assert await call({"name": "state"}) == (200, {"ok": True, "result": EMPTY})  # the empty state
            assert await call({"name": "corners", "args": {"value": "round"}}) == (  # its handler runs; after `state`: it pushes
                200, {"ok": True, "result": None})
            assert await call({"name": "diff", "args": {"session": "00000001"}}) == (  # its session is checked first
                200, {"ok": False, "error": "no single session is named '00000001'"})
            assert await call({"name": "no-such-command", "args": {}}) == (
                200, {"ok": False, "error": "unknown command: no-such-command"})
            assert await call({"args": {}}) == (400, {"ok": False, "error": "a command is {name, args} as JSON"})
            assert await call({"name": "select", "args": ["00000001"]}) == (
                400, {"ok": False, "error": "a command is {name, args} as JSON"})
            form = await client.post(url, data={"name": "select"})           # a form post from another page's form
            assert form.status == 400                                        # JSON only
    asyncio.run(body())


ARGS = {                                                                     # valid arguments for each command
    "diff": {"session": "00000001"}, "file-diff": {"session": "00000001", "path": "a.py"},
    "ls": {"session": "00000001"}, "file": {"session": "00000001", "path": "a.py"},
    "artifacts": {"session": "00000001"}, "subagents": {"session": "00000001"},
    "subagent-items": {"session": "00000001", "agent": "a1"}, "logs": {"session": "00000001"},
    "select": {"session": "00000001"}, "open-file": {"path": "a.py"}, "open-link": {"text": "./a.py"},
    "reveal-link": {"text": "./a.py"},                                       # a clicked path, in its folder
    "reveal-file": {"path": "a.py"}, "open-default": {"path": "a.py"},       # a Files row's two acts
    "link": {"text": "./a.py"},                                              # a clicked link's text
    "wing": {"wing": "bar", "shown": True}, "collapse": {"section": "files", "collapsed": True},
    "palette": {"name": "dark"}, "font": {"family": "x"}, "size": {"px": 14}, "corners": {"value": "round"},
    "style": {"value": "minimal"},                                           # the signs as thin lines
    "edge-peek": {"value": "off"},                                           # the edge peek off
    "zoom": {"percent": 110},                                                # a percent of the range
    "import-palette": {"source": "file", "value": "/x.json"}, "start": {"folder": "relative/x"},
    "stop": {"session": "00000001"}, "restart": {"session": "00000001"}, "delete": {"session": "00000001"},
    "setting": {"name": "cap", "value": ""},
    "folders": {"typed": "~/"},                                              # the folders under the home
    "start-choice": {"folder": "/home/user/project-1"},                      # what a start begins with there
    "pick-folder": {},                                                       # the system's folder dialog
    "carry": {"session": "00000001", "source": ""},                          # the account it is on
    "bring": {"session": "00000001"},                                        # a background row
    "shell": {"shown": True},                                                # no shell socket open
    "end-shell": {"slot": 1},                                                # the drawer's ✕ of the second place
    "diff-unfold": {"path": "a.py", "unfolded": True},                       # one file of the Diff tab
    "worktree": {"path": "/home/user/x"}, "worktrees": {"session": "00000001"},  # a worktree; the session's
    "hide": {"session": "00000003"},                                         # hidden (no later command names it)
    "restore": {"session_id": "00000000-0000-4000-8000-0000000000ff"},       # names no hidden entry
    "forget": {"session_id": "00000000-0000-4000-8000-0000000000ff"},        # the same
    "rename": {"session": "00000002", "label": "made-up label"},             # a label kept
    "pin": {"session": "00000002"},                                          # pinned: the other way
    "group": {"session": "00000003", "with": "00000001"}, "ungroup": {"group": "group:1"},  # the two in one; its end
    "group-move": {"group": "group:1", "before": "00000002"}, "group-set": {"group": "group:1", "folded": True},
    "move": {"session": "00000001", "after": "00000002"},                    # put by hand under another
    "filter-folder": {"folder": "/made-up/none"},                            # no session runs there: refused
    "filter-clis": {"on": False},                                            # every account listed
    "filter-source": {"source": "Claude Code"},                              # no session of its own: refused
    "filter-leading": {"on": False}, "filter-working": {"on": False},                                         # every session again
    "first-offer": {"answer": "not-now"},                                    # not a first start (the fakes)
    "adopt": {"session": "00000001"},                                        # own already (the fakes' policy)
    "resumable": {"folder": "/home/user/project-1"},                         # no transcript: no row
    "resume": {"session_id": "00000000-0000-4000-8000-0000000000ff", "folder": "relative/x"},  # refused at once
    "trust": {"session_id": "00000000-0000-4000-8000-0000000000ff", "folder": "relative/x"},  # refused at once
    "agent-view": {"folder": "relative/x"},                                  # refused at once: no pty opens
    "reference": {"path": "a.py", "first": 1},                               # a line of a file, for the input
    "dropped": {"paths": ["/home/user/a.png"]},                              # a file dropped on the session
    "file-formatted": {"session": "00000001", "path": "a.md"},               # a Markdown file
    "file-view": {"kind": "markdown"},                                       # that kind's other view
    "file-picture": {"session": "00000001", "path": "a.png"},                # a picture
    "account-add": {"name": "made-up", "folder": "/home/user/.claude-made-up"},  # one more account
    "lead-on": {"session": "00000001"}, "lead-yes": {"session": "00000001", "kind": "account"}, "lead-no": {"session": "00000001", "kind": "account"},
    "lead-words": {"session": "00000001"},  # no session leads there
    "out": {"session": "00000001"},                                          # a browser has no such window
    "back": {"session": "00000001"},                                         # it is in none
    "account-default": {"source": "made-up"},                                # what a start of the person's runs on
    "account-cancel": {},                                                    # no sign-in runs: refused in words
    "account-forget": {"source": "made-up"},                                 # and it goes again
}
LAST = ("hide-all",)                                                         # called after every other command: it
                                                                             # hides the two rows `hide` leaves
NOT_BUILT: dict[str, str] = {}  # command → the stage that builds it: none left, every command is built
ERRORS = {"account-cancel": "no sign-in runs in the pane",                   # nothing to end
          "out": "a session gets a window of its own in the HAIDES window, not in a browser",
          "back": "it is not in a window of its own",
          "lead": f"lead: {ONLY_LEAD}",  # the page leads nothing
          "tell": f"tell: {ONLY_LEAD}",
          "read": f"read: {ONLY_LEAD}",
          "lead-on": "a session is given control only while Settings allows it: turn it on there first",  # it is off
          "lead-off": "no session leads the others now",
          "lead-yes": "no session leads the others now",
          "lead-no": "no session leads the others now", "lead-words": "no session is selected",
          "subagent-items": "00000001 has no subagent 'a1'",                 # reached their handlers, and said why
          "start": "the folder must be an absolute path, not 'relative/x'",
          "delete": "`claude rm 00000001` ended with exit code 0",           # the fake still lists it: not deleted
          "import-palette": "/x.json: no such file",                         # the store's words
          "open-link": "not opened: ./a.py names a file, and no session is selected",  # its handler runs: nothing selected
          "reveal-link": "not shown: ./a.py names a file, and no session is selected",  # the same: nothing selected
          "reveal-file": "not shown: a.py names a file, and no session is selected",  # a Files row's: the same
          "open-default": "not opened: a.py names a file, and no session is selected",  # the same
          "file": "a.py: no such file or folder in the checkout",            # the tree over `Changes`: the app's words, no raw error
          "file-formatted": "a.md: no such file or folder in the checkout",  # the same reader, the same words
          "file-picture": "a.png: no such file or folder in the checkout",   # and here
          "ls": "the session's folder: no such file or folder in the checkout",  # not on the fake disk
          "centre": "no file is open: the session is hidden only beside an open file",  # nothing open
          "redraw": "redraw: no session is attached in the pane",            # nothing attached
          "pick-folder": "no folder dialog here: type a path",               # the fakes have none
          "next-waiting": "no session needs you",                            # no orange row, said why
          "carry": "Claude Code is no other account of Claude Code: choose one of the accounts under the name at the top right",  # nothing is stopped
          "bring": "made-up text 1 is not open in another terminal: nothing was done",  # a background row
          "diff-unfold": "no session is selected: the Diff tab unfolds the selected session's files",  # none selected
          "worktree": "worktree: /home/user/x is not a worktree of this session's repository: nothing changed",  # not one
          "restore": "restore: no hidden session has the id 00000000-0000-4000-8000-0000000000ff",  # none hidden
          "forget": "forget: no hidden session has the id 00000000-0000-4000-8000-0000000000ff",  # none hidden
          "filter-folder": "filter-folder: no session in the list runs in /made-up/none",  # nothing to show
          "filter-source": "filter-source: every session in the list is on that account",  # nothing to leave out
          "shell": "shell: no page is open: a shell starts from a window",   # never by itself
          "end-shell": "shell: no session is selected",                      # called before `select`, by name
          "open-shell": "shell: no session is selected",                     # called before `select`, by name
          "reference": "no session is selected",                             # called before `select`, by name
          "dropped": "no session is selected",                               # called before `select`, by name
          "adopt": "adopt: made-up text 1 is in the list already: nothing was done",  # every fake row is own
          "first-offer": "first-offer: nothing is offered now: nothing was done",  # no line stands
          "resume": "the folder must be an absolute path, not 'relative/x'",  # the folder checked first
          "trust": "the folder must be an absolute path, not 'relative/x'",  # before the pane is touched
          "agent-view": "the folder must be an absolute path, not 'relative/x'"}  # before the pane is touched


def test_every_command_is_reachable_and_says_its_stage(tmp_path):
    """Each of the 115 names reaches its handler through the page's route with valid arguments: every command
    answers from its use case; one whose use case is not built says which stage builds it. `hide-all` is called last
    (it hides every row the list draws, which the later commands of the name order would name)."""
    async def body():
        async with served(tmp_path) as (backend, client):
            await backend.sessions.poll_once()                               # the fixture's three sessions
            names = [entry["name"] for entry in backend.table.listing()]     # the table's own listing
            assert len(names) == 115 and names == sorted(names)               # every command, by name
            for name in [n for n in names if n not in LAST] + list(LAST):    # each through the real route
                payload = {"name": name, "args": ARGS.get(name, {})}         # as the page sends it
                answer = await (await client.post(f"/{backend.access.secret}/command", json=payload)).json()
                if name in NOT_BUILT:                                        # a use case not built
                    assert answer == {"ok": False, "error": f"not built: {name} (stage {NOT_BUILT[name]})"}, answer
                elif name in ERRORS:                                         # refused by its own handler
                    assert answer == {"ok": False, "error": ERRORS[name]}, answer
                else:                                                        # built: it answered
                    assert answer["ok"] is True, (name, answer)              # from its use case
    asyncio.run(body())
