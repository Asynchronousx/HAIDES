"""The account row's use case (`usecases/account.Account`) through its two commands, `account` and `account-login`, on
the fakes: the status read in the person's home and reduced for the row; the switch opens `claude auth login` in the
pane as a pty of its own kind (`login`), in the person's home, over the selection or over none, and shows the Session
tab; while it runs a poll leaves it open, a press on any row ends it and opens that row (the note beside it says so,
while there is a row), its own end gives the pane back; a live launch refuses it in words, and so does a pty that
cannot open. No `claude` is run (the fake answers what the test scripted) and no shell of the person is started (every
pty is the fake one, which records its line).
"""
import asyncio                                                               # one loop per test
from dataclasses import replace                                              # another tab shown

from ade.model.driving import PtyKind                                        # the pane's kinds
from ade.model.view import Tab                                               # the tab shown
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.start_choice import CHOICE                                        # a start's model and effort
from tests.usecases.rig import entry                                         # a made-up background entry
from tests.usecases.tab_shell_rig import TabShellRig                         # the backend with the tab's shells
from tests.usecases.test_agents_pane import FOLDER, ViewRig, attached, pane  # the pane's rig, A attached; the pane

MADE_UP = "made-up@example.org"                                              # an address of no one
OUTSIDE = Caller(Via.CONTROL, "made-up-caller")                              # an outside caller
LOGIN = ("claude", "auth", "login")                                          # the documented command
NOTE = "Claude Code login · esc cancel"                                     # the pane's note beside it: the way out
A, B = "0000000a", "0000000b"                                                # the two live sessions of `attached`
VIEWS = [                                                                    # a scripted status → the row's dict
    ({"loggedIn": True, "authMethod": "claude.ai", "email": MADE_UP},
     {"state": "in", "who": MADE_UP, "method": "claude.ai", "expires": None, "plan": None, "shown": MADE_UP}),
    ({"loggedIn": True, "authMethod": "api_key"},
     {"state": "in", "who": None, "method": None, "expires": None, "plan": None, "shown": "signed in with an API key"}),
    ({"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"},
     {"state": "out", "who": None, "method": None, "expires": None, "plan": None, "shown": "signed out"}),
    (None, {"state": "unknown", "who": None, "method": None, "expires": None, "plan": None, "shown": "unknown"}),
]


class HomeGoneRig(ViewRig):
    """The view's rig, whose ptys cannot start the login (its home gone, as the real pty raises)."""

    def _new_pty(self):
        """One unopened pty that refuses the login's line."""
        pty = super()._new_pty()                                             # kept in order
        opened = pty.open                                                    # the fake's own

        async def refused(argv, cwd, env, cols, rows) -> None:
            """The login's line refused; any other opened as the fake opens it."""
            if tuple(argv) == LOGIN:                                         # the login
                raise FileNotFoundError(2, "No such file or directory", cwd)  # as `create_subprocess_exec` raises
            await opened(argv, cwd, env, cols, rows)                         # recorded

        pty.open = refused                                                   # this pty's open
        return pty                                                           # to the terminal


def logins(rig) -> list:
    """The ptys opened on the login line, in order."""
    return [p for p in rig.ptys if p.opened is not None and p.opened.argv == LOGIN]  # by their line


async def login(rig) -> dict:
    """`account-login` sent by the page, answered within a second or failed."""
    return await asyncio.wait_for(rig.table.call("account-login", {}, PAGE_CALLER), 1.0)  # the button


def test_the_status_is_read_in_the_home_and_reduced_and_no_address_reaches_the_log(tmp_path):
    # Catches: a row that shows another key than the address, a signed-out row showing «none», a check run in a
    # session's folder, or the address written into the app's log.
    async def body():
        rig, answers = TabShellRig(tmp_path), []                             # three rows
        for status, _view in VIEWS:                                          # each scripted answer
            rig.cli.outcomes["auth_status"] = status                         # what `claude auth status` gives
            answers.append(await rig.table.call("account", {}, PAGE_CALLER))  # the page's read
        return rig, answers
    rig, answers = asyncio.run(body())                                       # one run
    assert answers == [{"ok": True, "result": view} for _status, view in VIEWS]  # the row's facts and words
    home = str(rig.adapters.env.app_dirs().home)                             # the person's home
    assert [c for c in rig.cli.checks if c[0] == "auth_status"] == [("auth_status", home)] * len(VIEWS)  # once each
    assert MADE_UP not in repr(rig.log.events)                               # never logged


def test_with_nothing_selected_the_switch_opens_the_login_in_the_pane(tmp_path):
    # Catches: the old refusal «select a session first», a login run without a pty (no prompt to answer), in another
    # folder or environment, typed into by the app, or left behind another tab.
    async def body():
        rig, _page = await attached(tmp_path, chosen=None)                   # nothing selected
        rig.hub.apply(lambda v: replace(v, tab=Tab.DIFF))                    # another tab shown
        answer = await login(rig)                                            # the button
        return rig, answer
    rig, answer = asyncio.run(body())                                        # one run
    opened = logins(rig)                                                     # the login's pty
    assert answer["ok"] is True and len(opened) == 1 and opened[0].fed == []  # one, nothing typed by the app
    assert opened[0].opened.cwd == str(rig.adapters.env.app_dirs().home)     # the person's home
    assert opened[0].opened.env == rig.adapters.env.pty_environment()        # every pty's environment
    assert rig.terminal.kind is PtyKind.LOGIN and rig.hub.view.tab == Tab.SESSION  # in the pane, shown
    assert (pane(rig)["kind"], pane(rig)["alive"], pane(rig)["note"]) == ("login", True, NOTE)


def test_with_no_session_listed_the_note_says_the_same_way_out(tmp_path):
    # Catches: a first login, before any session, with no way out.
    async def body():
        rig = ViewRig(tmp_path, [])                                          # none
        await rig.sessions.poll_once()                                       # read, empty
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # it owns the size
        return (await login(rig))["ok"], pane(rig)                           # the button
    ok, seen = asyncio.run(body())                                           # one run
    assert ok is True and (seen["kind"], seen["note"]) == ("login", NOTE)  # Esc needs no session


def test_with_a_row_selected_the_login_opens_over_it_and_a_poll_leaves_it_open(tmp_path):
    # Catches: the selection moved by the login, or the first poll that lists the selected row closing the login (it
    # fell through to the attach rule).
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        before = rig.pty                                                     # A's attach client
        assert (await login(rig))["ok"] is True                              # the button
        for _ in range(3):                                                   # three polls, each lists A
            await rig.sessions.poll_once()                                   # the selected row as listed
            await rig.clock.advance(0.5)                                     # past any rest
        return rig, before
    rig, before = asyncio.run(body())                                        # one run
    assert before.closed and logins(rig) == [rig.pty] and not rig.pty.closed  # the login alone, open
    assert rig.hub.view.selected == A and pane(rig)["kind"] == "login"       # the selection stays (drawn as none)


def test_a_press_on_the_selected_row_ends_the_login_and_attaches_it(tmp_path):
    # Catches: the person's «when i switch back i cant click it and it remains stuck»: a press on the row the login
    # opened over ignored, or the login left running under it.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await login(rig)                                                     # the login over A
        held = rig.pty                                                       # its pty
        answer = await rig.table.call("select", {"session": A, "now": True}, PAGE_CALLER)  # a press on A
        await rig.settle()                                                   # the fresh read, the attach
        return rig, held, answer
    rig, held, answer = asyncio.run(body())                                  # one run
    assert answer["ok"] is True and held.closed and held.signalled           # the login closed
    assert rig.pty.opened.argv == ("claude", "attach", A) and pane(rig)["kind"] == "attach"  # A attached


def test_a_press_on_another_row_ends_the_login_and_opens_that_row(tmp_path):
    # Catches: a press rule for the selected row only.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await login(rig)                                                     # the login over A
        held = rig.pty                                                       # its pty
        await rig.table.call("select", {"session": B, "now": True}, PAGE_CALLER)  # a press on B
        await rig.settle()                                                   # the fresh read, the attach
        return rig, held
    rig, held = asyncio.run(body())                                          # one run
    assert held.closed and rig.hub.view.selected == B and rig.pty.opened.argv == ("claude", "attach", B)


def test_the_logins_own_end_gives_the_pane_back_by_the_attach_rule(tmp_path):
    # Catches: a pane left on the ended login, «the attach ended» said of it, or nothing given back with nothing selected.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await login(rig)                                                     # the login over A
        rig.pty.end(0)                                                       # the person signed in
        await rig.clock.advance(0.0)                                         # the scheduled rule
        await rig.clock.advance(0.4)                                         # rested, the list read again
        given = rig.pty.opened.argv                                          # A again
        none, _page2 = await attached(tmp_path / "none", chosen=None)        # nothing selected
        await login(none)                                                    # the login over none
        none.pty.end(0)                                                      # signed in
        await none.clock.advance(0.5)                                        # the scheduled rule
        return given, pane(none)
    (tmp_path / "none").mkdir()                                              # the second rig's folder
    given, other = asyncio.run(body())                                       # one run
    assert given == ("claude", "attach", A)                                  # the row it opened over
    assert (other["kind"], other["card"]["kind"], other["note"]) == (None, "none", None)  # the card of none


def test_a_live_launch_refuses_the_login_in_words_and_is_untouched(tmp_path):
    # Catches: a person's start hung up by the login (its trust dialog lost), or a refusal with no words.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch runs in the pane
        launch = rig.pty                                                     # its pty
        answer = await login(rig)                                            # the button meanwhile
        assert rig.pty is launch and not launch.closed and pane(rig)["kind"] == "launch"  # untouched
        launch.end(1)                                                        # the launch ends
        await asyncio.wait_for(start, 1.0)                                   # its start ends
        return rig, answer
    rig, answer = asyncio.run(body())                                        # one run
    assert answer == {"ok": False, "error": "account-login: a session is starting in the pane"}  # said
    assert logins(rig) == []                                                 # nothing opened


def test_a_login_that_cannot_open_is_said_and_the_pane_given_back(tmp_path):
    # Catches: an OSError's raw text, a login half open, or a pane left with no pty and no words.
    async def body():
        rig = HomeGoneRig(tmp_path, [entry(A)])                              # A listed
        await rig.sessions.poll_once()                                       # listed
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # it owns the size
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # A attached
        answer = await login(rig)                                            # the button
        await rig.clock.advance(0.4)                                         # the rule's rest, the list read again
        return rig, answer
    rig, answer = asyncio.run(body())                                        # one run
    home = str(rig.adapters.env.app_dirs().home)                             # the person's home
    assert answer == {"ok": False, "error": f"account-login: the login could not open in {home}: No such file or "
                                            "directory; nothing was opened"}  # in words
    assert rig.pty.opened.argv == ("claude", "attach", A) and pane(rig)["kind"] == "attach"  # given back


def test_both_commands_are_refused_to_an_outside_caller(tmp_path):
    # Catches: another session reading the person's address or starting a login on the person's screen.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        return rig, [await rig.table.call(name, {}, OUTSIDE) for name in ("account", "account-login")]
    rig, answers = asyncio.run(body())                                       # one run
    assert answers == [{"ok": False, "error": f"{name}: only the person does this, in HAIDES's window: tell them what you need, and why"}
                       for name in ("account", "account-login")]             # refused before any handler, both
    assert [c for c in rig.cli.checks if c[0] == "auth_status"] == [] and logins(rig) == []  # nothing ran
