"""The Shell tab's shells (`usecases/shell_tab`): one a session, started by a page's click on «Shell» only, a pty of
its own beside the drawer's, shown on every tab without a reset, ended as the drawer's are, its words per session.
On the fakes: the program is the fake environment's made-up path and is never run.
"""
import asyncio                                                               # one loop per test

from ade import launcher                                                     # the app's start and stop
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that cannot be read
from ade.model.shell_state import NO_SHELL_WORDS                             # the words where none runs
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.fakes.env import SHELL_PROGRAM                                    # the fake environment's program
from tests.fakes.pty_bridge import FakePty                                   # a pty that cannot start
from tests.usecases.rig import entry, interactive                            # list entries
from tests.usecases.tab_shell_rig import KEYS, TabShellRig                   # the rig with the tab's shells

OUTSIDE = Caller(Via.CONTROL, "made-up-caller")                              # an outside caller
ENDED = "shell: made-up-shell ended (exit code 0)"                           # an end, in the tab's words


def acked(rig, sink, page, tabs=True) -> None:
    """The page wrote the tail of the last reset it was sent and pressed a key in the widget: it may type now."""
    shells = rig.tabs if tabs else rig.shells                                # the tab's, or the drawer's
    shells.acknowledge(page, sink.frames("reset")[-1]["n"])                  # the tail written
    shells.report(page, "input", True)                                       # the owner


def after_last_reset(sink) -> "list[tuple[str, object]]":
    """What the page was sent after its last reset: the tail's bytes, if any, then the tail's end."""
    at = max(i for i, (what, m) in enumerate(sink.got) if what == "frame" and m.get("type") == "reset")  # the last
    return sink.got[at + 1:]                                                 # from there on


def test_a_click_on_shell_starts_one_login_shell_kept_across_the_tabs(tmp_path):
    # Catches: a shell run as something else than `<program> -l`, in another folder, with another environment; a
    # second one started each time the Shell tab is shown again; the start not logged, or logged with its folder.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows in project-1
        await rig.tab_shown(KEYS[0])                                         # the page's click on «Shell»
        for value in ("session", "shell", "diff", None, "shell", None):      # tabs clicked, the key pressed
            assert (await rig.tab(value))["ok"]                              # each answered
        started = [fields for kind, fields in rig.log.events if kind == "shell_tab.started"]  # its start, logged
        return rig.made_since(0), rig.adapters.env.pty_environment(), rig.part(), started
    ptys, environment, part, started = asyncio.run(body())                   # one run
    assert len(ptys) == 1 and ptys[0].closed is False                        # one, still running
    assert ptys[0].opened.argv == (SHELL_PROGRAM, "-l")                      # the program, as a login shell
    assert ptys[0].opened.cwd == "/home/user/project-1"                      # the folder Files shows
    assert ptys[0].opened.env == environment                                 # every pty's environment
    assert part == {"running": True, "session": KEYS[0], "scrollback": 5000, "words": None, "note": None}
    assert started == [{"session": KEYS[0], "name": "made-up-shell"}]        # no folder, no bytes


def test_the_drawers_shell_is_another_pty_and_each_page_types_into_its_own(tmp_path):
    # Catches: the tab showing the drawer's shell (or the reverse), a byte typed in one reaching the other's shell,
    # one shell's output drawn in the other's widget.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        tab_sink, tab_page = await rig.tab_joined()                          # the tab's socket
        drawer_sink, drawer_page = await rig.joined()                        # the drawer's
        await rig.tab_shown(KEYS[0], tab_sink)                               # the tab's shell
        await rig.shown(KEYS[0], drawer_sink)                                # then the drawer's
        tab, drawer = rig.made_since(0)                                      # in that order
        acked(rig, tab_sink, tab_page)                                       # each page may type in its own
        acked(rig, drawer_sink, drawer_page, tabs=False)
        rig.tabs.type_in(tab_page, b"made-up tab keys")                      # typed in the tab
        rig.shells.type_in(drawer_page, b"made-up drawer keys")              # typed in the drawer
        tab.emit(b"made-up tab output")                                      # each shell prints
        drawer.emit(b"made-up drawer output")
        return tab.fed, drawer.fed, tab_sink.text(), drawer_sink.text()
    tab_fed, drawer_fed, tab_text, drawer_text = asyncio.run(body())         # one run
    assert (tab_fed, drawer_fed) == ([b"made-up tab keys"], [b"made-up drawer keys"])  # each its own
    assert b"made-up tab output" in tab_text and b"made-up drawer output" not in tab_text
    assert b"made-up drawer output" in drawer_text and b"made-up tab output" not in drawer_text


def test_an_outside_caller_the_key_and_selections_start_no_shell(tmp_path):
    # Catches: an outside `tab shell`, the `tab` key passing over Shell, or arrows over rows on the Shell tab starting
    # the person's login shell; only a page's click names `shell` and opens one.
    async def body():
        rig = TabShellRig(tmp_path, rows=5)                                  # five rows
        sink, _ = await rig.tab_joined()                                     # a page
        await rig.selected(KEYS[0])                                          # selected
        outside = await rig.tab("shell", OUTSIDE)                            # shown from outside
        for _ in range(6):                                                   # the key, twice round
            await rig.tab(None)                                              # Session, Diff, Shell …
        await rig.tab("shell", OUTSIDE)                                      # the Shell tab, from outside again
        for key in KEYS[1:5]:                                                # rows passed over by the arrows
            assert (await rig.table.call("select", {"session": key}, PAGE_CALLER))["ok"]  # as `↓` sends it
            await rig.clock.advance(0)                                       # the shells' turn
        return outside["ok"], outside["result"]["tab"], rig.hub.view.tab.value, len(rig.made_since(0)), rig.part()
    ok, shown, tab, count, part = asyncio.run(body())                        # one run
    assert (ok, shown, tab) == (True, "shell", "session")                    # shown, as asked; a row never picked
    assert count == 0                                                        # no shell started
    assert part == {"running": False, "session": KEYS[4], "scrollback": 5000, "words": NO_SHELL_WORDS, "note": None}


def test_a_start_with_the_shell_tab_kept_starts_no_shell(tmp_path):
    # Catches: `View.tab` kept as `shell` starting a shell at the app's start, before any page.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        rig.store.layout = {"selected": KEYS[0], "tab": "shell"}             # left on the Shell tab
        rig.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        await launcher.start(rig.backend)                                    # the app's start
        await rig.clock.advance(1)                                           # the shells' turn, a poll
        tab, part = rig.hub.view.tab.value, rig.part()                       # restored; what the tab says
        await launcher.stop(rig.backend)                                     # ended
        return len(rig.made_since(0)), tab, part
    count, tab, part = asyncio.run(body())                                   # one run
    assert count == 0 and tab == "shell"                                     # none started; the tab kept
    assert part["running"] is False and part["words"] == NO_SHELL_WORDS      # its words


def test_a_tab_switch_never_resets_the_widget_and_a_selection_shows_its_own(tmp_path):
    # Catches: the history cut and a running htop half drawn again at every switch between tabs (a reset per switch);
    # another session's shell not shown, or the first not given back with its own tail.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        sink, _ = await rig.tab_joined()                                     # a page
        await rig.tab_shown(KEYS[0], sink)                                   # the first session's shell
        first = rig.made_since(0)[0]                                         # its pty
        first.emit(b"made-up first line\r\n")                                # it prints
        resets = len(sink.frames("reset"))                                   # so far
        for value in ("session", "diff", "shell", None, None, "session"):    # tabs clicked, the key pressed
            await rig.tab(value)                                             # switched
        switched = len(sink.frames("reset")) - resets                        # resets meanwhile
        await rig.tab_shown(KEYS[1], sink)                                   # another session, its own shell
        second = rig.made_since(1)[0]                                        # its pty
        second.emit(b"made-up second line\r\n")                              # it prints
        await rig.selected(KEYS[1])                                          # selected again: nothing moves
        again = len(sink.frames("reset"))                                    # resets so far
        await rig.selected(KEYS[0])                                          # back to the first
        return switched, again - resets, len(sink.frames("reset")) - again, after_last_reset(sink)
    switched, to_second, back, sent = asyncio.run(body())                    # one run
    assert switched == 0                                                     # no reset on a tab switch
    assert to_second == 2                                                    # the selection (none), its start
    assert back == 1 and sent == [("bytes", b"made-up first line\r\n"), ("frame", {"type": "tail"})]  # its tail


def test_its_own_end_is_said_on_its_session_only_and_a_start_clears_it(tmp_path):
    # Catches: one note for every session (an end said on another session's tab), an end not said, a note left
    # after a new start.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        sink, _ = await rig.tab_joined()                                     # a page
        await rig.tab_shown(KEYS[0], sink)                                   # two sessions' shells
        await rig.tab_shown(KEYS[1], sink)
        rig.made_since(0)[1].end(0)                                          # the second's `exit`, at once
        await rig.clock.advance(5)                                           # the shells' turn
        ended = rig.part()                                                   # said there
        await rig.selected(KEYS[0])                                          # the first session
        other = rig.part()                                                   # said nothing there
        await rig.selected(KEYS[1])                                          # back
        kept = rig.part()["note"]                                            # still said
        await rig.tab("shell")                                               # ↵ on the words: another
        logged = [kind for kind, fields in rig.log.events if kind.startswith("shell_tab.")]  # its log
        return ended, other, kept, rig.part(), logged
    ended, other, kept, started, logged = asyncio.run(body())                # one run
    assert ended == {"running": False, "session": KEYS[1], "scrollback": 5000, "words": NO_SHELL_WORDS,
                     "note": ENDED}                                          # said on its session
    assert other["running"] is True and other["note"] is None                # not on the other's
    assert kept == ENDED                                                     # kept until a start
    assert started["running"] is True and started["note"] is None            # cleared by the start
    assert logged == ["shell_tab.started", "shell_tab.started", "shell_tab.ended", "shell_tab.started"]


def test_what_ends_it_and_what_does_not(tmp_path):
    # Catches: a list that times out hanging up the shell; a row hidden that keeps it; a row that changes its key
    # losing it (and the job in it); the app's stop leaving it running.
    sid_a = "00000000-0000-4000-8000-0000000000a1"                           # a conversation that moves
    async def body():
        rig = TabShellRig(tmp_path, entries=[interactive(sessionId=sid_a, cwd="/home/user/project-1"),
                                             entry(KEYS[1]), entry(KEYS[2])])  # three rows
        sink, _ = await rig.tab_joined()                                     # a page
        await rig.tab_shown(f"sid:{sid_a}", sink)                            # the interactive row's shell
        await rig.tab_shown(KEYS[1], sink)                                   # a background row's
        moving, hidden = rig.made_since(0)                                   # their ptys
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up timeout", CliResult(line, 1, "", ""))  # the next read fails
        await rig.sessions.poll_once()                                       # a read with a problem
        failed = (moving.closed, hidden.closed)                              # both kept
        rig.cli.list_error = None                                            # whole again: the first moved to a key
        rig.cli.entries = [entry("000000a1", sessionId=sid_a), entry(KEYS[2])]  # the second row gone
        await rig.sessions.poll_once()                                       # a whole read
        await rig.clock.advance(0)                                           # the shells' turn
        read = (moving.closed, hidden.closed)                                # the moved one kept, the other ended
        await rig.selected("000000a1")                                       # the moved row, under its new key
        followed = rig.part()                                                # its shell there
        await launcher.stop(rig.backend)                                     # the app's stop
        return failed, read, followed["running"], (moving.closed, moving.signalled)  # `Pty.close`: hang-up, signals
    failed, read, followed, stopped = asyncio.run(body())                    # one run
    assert failed == (False, False)                                          # a read with a problem ends nothing
    assert read == (False, True)                                             # followed; the hidden row's ended
    assert followed is True                                                  # under the row's new key
    assert stopped == (True, True)                                           # closed at the stop, as the drawer's


class _Refused(FakePty):
    """A pty whose program is not there: the system's refusal at open."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Refused as the system refuses a missing program."""
        raise FileNotFoundError(2, "No such file or directory")              # as `execvp` reports it


def test_a_refusal_is_its_sessions_note_and_the_tab_is_still_shown(tmp_path):
    # Catches: a click answered with an error and the tab not shown, a refusal not said, a shell started with no
    # page, in a folder gone, past the bound, or a program that cannot start taken for a running shell.
    rows = [entry(k) for k in KEYS[:13]] + [entry("0000000e", cwd="/home/user/made-up-gone")]  # a folder gone
    async def body():
        rig = TabShellRig(tmp_path, entries=rows)                            # fourteen rows
        notes = {}                                                           # each refusal, as said
        await rig.selected(KEYS[0])                                          # selected, no page joined
        answer = await rig.tab("shell")                                      # the click
        notes["page"] = (answer["ok"], answer["result"]["tab"], rig.part()["note"])
        sink, _ = await rig.tab_joined()                                     # a page now
        await rig.tab_shown("0000000e", sink)                                # the row whose folder is gone
        notes["gone"] = rig.part()["note"]
        rig.next_pty = _Refused                                              # the program is not there
        await rig.tab_shown(KEYS[0], sink)
        notes["program"] = (rig.part()["note"], rig.part()["running"])
        for key in KEYS[:12]:                                                # twelve shells
            await rig.tab_shown(key, sink)                                   # each started
        await rig.tab_shown(KEYS[12], sink)                                  # the thirteenth
        notes["bound"] = rig.part()["note"]
        return notes, len([p for p in rig.made_since(0) if p.opened is not None])
    notes, count = asyncio.run(body())                                       # one run
    assert notes["page"] == (True, "shell", "shell: no page is open: a shell starts from a window")
    assert notes["gone"] == "shell: the folder /home/user/made-up-gone is gone: no shell started"
    said, running = notes["program"]
    assert said.startswith("shell: /usr/bin/made-up-shell could not start in ") and "it was not found. " in said
    assert running is False
    assert notes["bound"] == "shell: 12 shells run in Shell tabs already: `exit` in one, or hide its session, to free one"
    assert count == 12                                                       # the bound


def test_a_page_types_only_once_it_owns_the_size_and_wrote_the_tail(tmp_path):
    # Catches: bytes of a page that never acknowledged the tail (the widget's answers to its queries typed into the
    # shell), or of a page that does not own the size, reaching the shell.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        one, page_one = await rig.tab_joined()                               # two pages
        two, page_two = await rig.tab_joined()
        await rig.tab_shown(KEYS[0], one)                                    # a shell
        shell = rig.made_since(0)[0]                                         # its pty
        rig.tabs.report(page_one, "input", True)                             # the first owns it, not acknowledged
        rig.tabs.type_in(page_one, b"made-up answer to a query")             # dropped
        rig.tabs.acknowledge(page_one, one.frames("reset")[-1]["n"])         # its tail written
        rig.tabs.type_in(page_one, b"made-up keys")                          # reaches it
        rig.tabs.acknowledge(page_two, two.frames("reset")[-1]["n"])         # the second wrote it, owns nothing
        rig.tabs.type_in(page_two, b"made-up other page")                    # dropped
        rig.tabs.type_in(99, b"made-up unknown page")                        # dropped
        return shell.fed
    assert asyncio.run(body()) == [b"made-up keys"]                          # the owner's, acknowledged
