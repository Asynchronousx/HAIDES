"""Claude Code's agent view in the pane (`usecases/agent_view`, the command `agent-view`): one pty running `claude
agents --settings <a start's>` in the folder, answered once it is open; the person's keys reach it; what leaves it
open and what closes it; its own end gives the pane back by the attach rule; a live launch refuses it; a folder that
cannot be opened is said. Nothing here runs `claude`: the CLI replays entries, the pty records what it was given.
"""
import asyncio                                                               # the use cases are async

from ade.model.driving import PtyKind                                        # the pane's kinds
from ade.model.view import select                                            # a selection moved with no attach
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from ade.usecases.terminal_types import NOTE_ENDED                           # the words of an ended attach
from tests.fakes.pty_bridge import FakePty                                   # records lines and bytes
from tests.start_choice import CHOICE                                        # a start's model and effort
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two live sessions
FOLDER, GONE = "/home/user/project-1", "/home/user/gone"                     # a folder on the fake disk; one no pty opens in
INLINE = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'           # a start's inline settings, dark palette
VIEW = ("claude", "agents", "--settings", INLINE)                            # the agent view's line, no flag given
NOTE = "Claude Code's agent view"                                            # the pane's note beside it


class GonePty(FakePty):
    """A fake pty that cannot start in `GONE`, as the real one raises when its folder is gone."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Refused in `GONE`; anywhere else, the fake's own open."""
        if cwd == GONE:                                                      # the folder is gone
            raise FileNotFoundError(2, "No such file or directory", GONE)    # as `create_subprocess_exec` raises
        await super().open(argv, cwd, env, cols, rows)                       # recorded


class ViewRig(Rig):
    """The rig, its ptys refused in `GONE`."""

    def _new_pty(self) -> FakePty:
        """One unopened pty, kept."""
        pty = GonePty()                                                      # refused in `GONE` only
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to the terminal


async def attached(tmp_path, chosen: "str | None" = A) -> "tuple[ViewRig, int]":
    """Two sessions listed, one page that owns the size, `chosen` opened in the pane (None: nothing selected)."""
    rig = ViewRig(tmp_path, [entry(A), entry(B)])                            # both live
    await rig.sessions.poll_once()                                           # listed
    page, _sink = rig.join()                                                 # one page, acknowledging
    rig.terminal.report(page, "input", True)                                 # it owns the size
    if chosen is not None:                                                   # a session in hand
        await rig.table.call("select", {"session": chosen, "open": True}, PAGE_CALLER)  # attached at once
    return rig, page                                                         # for the case


async def view(rig, **args) -> dict:
    """`agent-view` sent by the page, the panel's folder unless given; answered within a second or failed."""
    return await asyncio.wait_for(rig.table.call("agent-view", {"folder": FOLDER, **args}, PAGE_CALLER), 1.0)


def pane(rig) -> dict:
    """The pane's part of the pushed tree."""
    return rig.hub.state()["terminal"]                                       # as every page draws it


async def shown(rig) -> FakePty:
    """`agent-view` sent, the view open in the pane (asserted): its pty."""
    answer = await view(rig)                                                 # the panel's press
    assert answer["ok"] is True and pane(rig)["kind"] == "agents", answer    # open before the case goes on
    return rig.pty                                                           # the view's pty


def test_agent_view_opens_one_pty_in_the_folder_and_answers_once_it_is_open(tmp_path):
    # Catches: a line that is not `claude agents --settings <a start's>` (a prompt, `--cwd`, `--json`, a flag never
    # given), another folder, a second pty, a command that waits for the view's end, or a selection moved by it.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        answer = await view(rig)                                             # the panel's press
        assert answer == {"ok": True, "result": {"kind": "agents", "folder": FOLDER}}  # open, the child still runs
        assert len(rig.ptys) == 2 and rig.ptys[0].closed and rig.ptys[0].signalled  # A's attach client closed
        assert rig.pty.opened.argv == VIEW and rig.pty.opened.cwd == FOLDER and not rig.pty.closed  # the one view
        assert rig.pty.opened.env == rig.adapters.env.pty_environment()      # nothing added: it may start the service
        assert rig.terminal.kind is PtyKind.AGENTS and rig.hub.view.selected == A  # the selection stays
        assert (pane(rig)["kind"], pane(rig)["alive"], pane(rig)["note"]) == ("agents", True, NOTE)
        await view(rig, model="opus", effort="high")                         # the rows show both
        assert rig.pty.opened.argv == (*VIEW, "--model", "opus", "--effort", "high")  # each given, in that order
        await view(rig, effort="max")                                        # no model chosen
        assert rig.pty.opened.argv == (*VIEW, "--effort", "max") and len(rig.ptys) == 4  # one pty per press
    asyncio.run(body())


def test_the_folder_is_resolved_as_a_start_resolves_it(tmp_path):
    # Catches: a view opened in the folder as typed through a link (Claude Code lists the resolved spelling), or a
    # relative folder taken against the backend's own folder.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        rig.fs.add_dir("/var/home/user/real")                                # the real folder
        rig.fs.add_link("/home/user/linked", "/var/home/user/real")          # a link to it
        await view(rig, folder="/home/user/linked")                          # typed through the link
        assert rig.pty.opened.cwd == "/var/home/user/real"                   # resolved
        answer = await rig.table.call("agent-view", {"folder": "relative/x"}, PAGE_CALLER)  # not absolute
        assert answer == {"ok": False, "error": "the folder must be an absolute path, not 'relative/x'"}
        assert len(rig.ptys) == 2 and rig.terminal.kind is PtyKind.AGENTS    # nothing opened for it
    asyncio.run(body())


def test_the_persons_keys_reach_the_view_and_the_app_types_nothing(tmp_path):
    # Catches: a view the person cannot drive (a kind check on the person's keys), or a byte of the app's own in it.
    async def body():
        rig, page = await attached(tmp_path)                                 # A attached
        await shown(rig)                                                     # the view open
        assert rig.pty.fed == []                                             # nothing typed by the app
        rig.terminal.send_input(page, b"\x1b[B\r")                           # the person's ↓ and ↵
        assert rig.pty.fed == [b"\x1b[B\r"]                                  # unchanged, in the view
    asyncio.run(body())


def test_a_poll_that_lists_the_selected_row_leaves_the_view_open(tmp_path):
    # Catches: the poll's attach rule closing the view within two seconds (the pane given no row, as a launch).
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open
        for _ in range(3):                                                   # three polls, each lists A
            await rig.sessions.poll_once()                                   # the selected row as listed
            await rig.clock.advance(0.5)                                     # past any rest
        assert len(rig.ptys) == 2 and not rig.pty.closed and pane(rig)["kind"] == "agents"  # untouched
    asyncio.run(body())


def test_a_poll_with_nothing_selected_leaves_the_view_open(tmp_path):
    # Catches: the card of nothing selected drawn over the view, or the view closed by a poll that lists no row.
    async def body():
        rig, _page = await attached(tmp_path, chosen=None)                   # nothing selected
        await shown(rig)                                                     # the view open
        await rig.sessions.poll_once()                                       # no selected row
        await rig.clock.advance(0.5)                                         # past any rest
        assert len(rig.ptys) == 1 and not rig.pty.closed                     # untouched
        assert (pane(rig)["kind"], pane(rig)["card"], pane(rig)["note"]) == ("agents", None, NOTE)
    asyncio.run(body())


def test_the_selection_moved_to_another_row_closes_the_view_and_attaches_that_row(tmp_path):
    # Catches: a view left over another row's selection, or a view hung up instead of signalled.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        before = await shown(rig)                                            # the view open, its pty
        await rig.table.call("select", {"session": B}, PAGE_CALLER)          # an arrow onto B
        assert before.closed and before.signalled                            # closed at once, as an attach is
        await rig.clock.advance(0.4)                                         # the rest, the list read again
        assert rig.pty.opened.argv == ("claude", "attach", B) and pane(rig)["kind"] == "attach"  # B attached
    asyncio.run(body())


def test_a_poll_that_lists_another_row_than_the_one_selected_at_the_open_closes_the_view(tmp_path):
    # Catches: a view kept by any poll, whichever row it lists (the selection moved with no attach asked).
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        before = await shown(rig)                                            # the view open over A, its pty
        rig.hub.apply(lambda v: select(v, B))                                # B selected with no attach asked
        await rig.sessions.poll_once()                                       # the poll lists B
        assert before.closed                                                 # the view closed
        await rig.clock.advance(0.4)                                         # the rest, the list read again
        assert rig.pty.opened.argv == ("claude", "attach", B)                # B by the rule
    asyncio.run(body())


def test_an_explicit_open_of_the_selected_row_closes_the_view(tmp_path):
    # Catches: ↵ on the selected row ignored while the view shows (the person could never get the session back).
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        before = await shown(rig)                                            # the view open over A, its pty
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # ↵ on A
        assert before.closed and rig.pty.opened.argv == ("claude", "attach", A)  # A at once
    asyncio.run(body())


def test_the_views_own_end_gives_the_pane_back_by_the_attach_rule(tmp_path):
    # Catches: «the attach ended: ↵ attaches again» said of a view, a pane left on the ended view, or a session
    # attached at once without the rule's rest and fresh read.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open over A
        rig.pty.end(0)                                                       # the person left it
        assert pane(rig)["note"] != NOTE_ENDED                               # never an attach's end
        await rig.clock.advance(0.0)                                         # the scheduled attach rule
        assert len(rig.ptys) == 2 and pane(rig)["card"]["kind"] == "attaching"  # A, by the rule: it rests first
        await rig.clock.advance(0.4)                                         # rested, the list read again
        assert rig.pty.opened.argv == ("claude", "attach", A) and pane(rig)["note"] != NOTE_ENDED
    asyncio.run(body())


def test_the_views_own_end_with_nothing_selected_gives_the_card_of_nothing_selected(tmp_path):
    # Catches: the ended view's screen left in the pane, or «the attach ended» said with nothing selected.
    async def body():
        rig, _page = await attached(tmp_path, chosen=None)                   # nothing selected
        await shown(rig)                                                     # the view open
        rig.pty.end(0)                                                       # the person left it
        await rig.clock.advance(0.5)                                         # the scheduled rule
        assert (pane(rig)["kind"], pane(rig)["card"]["kind"], pane(rig)["note"]) == (None, "none", None)
        assert len(rig.ptys) == 1                                            # nothing attached
    asyncio.run(body())


def test_a_start_while_the_view_is_open_closes_it_and_the_start_goes_on(tmp_path):
    # Catches: a start refused or lost because the view held the pane, or a view left running under the launch.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        before = await shown(rig)                                            # the view open, its pty
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch takes the pane
        assert before.closed and before.signalled and rig.pty.opened.argv[:2] == ("claude", "--bg")  # launched
        assert pane(rig)["kind"] == "launch"                                 # what the panel waits for
        rig.pty.end(1)                                                       # the launch fails
        answer = await asyncio.wait_for(start, 1.0)                          # the start ends
        assert answer["ok"] is False and len(rig.ptys) == 3                  # its own words; nothing else opened
    asyncio.run(body())


def test_a_second_agent_view_closes_the_first_and_opens_anew(tmp_path):
    # Catches: two views at once, or a second press refused while the first runs.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        first = await shown(rig)                                             # the first, its pty
        assert (await view(rig))["ok"] is True                               # the second
        assert first.closed and first.signalled and not rig.pty.closed and rig.pty is not first
        assert rig.pty.opened.argv == VIEW and pane(rig)["kind"] == "agents"  # open anew
    asyncio.run(body())


def test_a_live_launch_refuses_the_view_in_words_and_is_untouched(tmp_path):
    # Catches: a person's start hung up by the view (its trust dialog lost), or a refusal with no words.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch runs in the pane
        launch = rig.pty                                                     # its pty
        answer = await view(rig)                                             # the view asked meanwhile
        assert answer == {"ok": False, "error": "a session is starting in the pane"}  # said
        assert rig.pty is launch and not launch.closed and not launch.hung_up and pane(rig)["kind"] == "launch"
        launch.end(1)                                                        # the launch ends
        await asyncio.wait_for(start, 1.0)                                   # its start ends
    asyncio.run(body())


def test_a_failed_launchs_kept_screen_does_not_refuse_the_view(tmp_path):
    # Catches: a refusal decided from `terminal.kind` alone, which still reads `launch` after the launch ended.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch runs
        rig.pty.end(1)                                                       # and fails: its screen stays
        await asyncio.wait_for(start, 1.0)                                   # «not started»
        assert pane(rig)["kind"] == "launch" and pane(rig)["alive"] is False  # the kept screen
        assert (await view(rig))["ok"] is True and rig.pty.opened.argv == VIEW  # not refused
    asyncio.run(body())


def test_a_folder_that_cannot_be_opened_is_said_and_nothing_is_left_open(tmp_path):
    # Catches: an OSError's raw text, a view half open, or a pane left with no pty and no words.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        answer = await view(rig, folder=GONE)                                # its pty cannot start
        assert answer == {"ok": False, "error": f"the agent view could not open in {GONE}: No such file or "
                                                "directory; nothing was opened"}
        assert rig.ptys[0].closed and rig.ptys[1].opened is None and rig.terminal.kind is None  # nothing open
        await rig.clock.advance(0.4)                                         # the pane given back by the rule
        assert rig.pty.opened.argv == ("claude", "attach", A) and pane(rig)["kind"] == "attach"
    asyncio.run(body())
