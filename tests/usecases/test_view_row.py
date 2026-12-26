"""The agent view's place in the list (`View.agents`, pushed as `view.agents`, kept in the layout): set when the view
opens, kept whenever the app closes the program, gone when the program ends by itself or the person removes it
(`agent-view-close`). In the real wiring over the fakes; nothing runs `claude`: the pty records its line.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # the cases of one rule

from ade.model import own as rules                                           # the real claim policy
from ade.model.driving import PtyKind                                        # the pane's kinds
from ade.model.view import select                                            # a selection moved with no attach
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page's caller; an outside one
from ade.usecases.sessions import Sessions                                   # its record, taken away for a case
from tests.start_choice import CHOICE                                        # a start's model and effort
from tests.usecases.rig import entry                                         # a made-up background entry
from tests.usecases.test_agents_pane import FOLDER, GONE, VIEW, ViewRig, attached, pane, shown, view  # the view's rig

A, B, C = "0000000a", "0000000b", "0000000c"                                 # background sessions
OUTSIDE = Caller(Via.CONTROL, "made-up-caller")                              # an outside caller
OTHER = "/home/user/project-2"                                               # a second folder on the fake disk
WORKING = {"state": "working", "status": "busy"}                             # a running row at work


def place(rig) -> "dict | None":
    """The place as pushed to every page."""
    return rig.hub.state()["view"]["agents"]                                 # None, or the row's values


def kept(rig) -> "dict | None":
    """The place as the layout file holds it."""
    return rig.store.layout.get("agents")                                    # what the next start reads


def pushed(folder: str = FOLDER, model: "str | None" = None, effort: "str | None" = None) -> dict:
    """A place as pushed: the folder, its last segment (as a row writes it), the model and the effort."""
    return {"folder": folder, "where": folder.rsplit("/", 1)[-1], "model": model, "effort": effort}


def saved(folder: str = FOLDER, model: "str | None" = None, effort: "str | None" = None) -> dict:
    """A place as the layout file holds it."""
    return {"folder": folder, "model": model, "effort": effort}             # no words: the next start derives them


async def close(rig, caller=PAGE_CALLER) -> dict:
    """`agent-view-close` sent, answered within a second."""
    return await asyncio.wait_for(rig.table.call("agent-view-close", {}, caller), 1.0)


def test_opening_the_view_sets_its_place_pushed_and_kept_in_the_layout(tmp_path):
    # Catches: the person's «when i open the claude code agent view it should appear on the left»: no place from the
    # view's first opening, a place pushed but not kept for the next start, the folder as typed through a link, or
    # the selection moved by it.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        assert place(rig) is None and kept(rig) is None                      # no place before the view
        await view(rig, model="opus", effort="high")                         # the panel's press, both chosen
        assert place(rig) == pushed(model="opus", effort="high") and kept(rig) == saved(model="opus", effort="high")
        assert rig.hub.view.selected == A and pane(rig)["kind"] == "agents"  # the selection stays
        rig.fs.add_dir("/var/home/user/real")                                # the real folder
        rig.fs.add_link("/home/user/linked", "/var/home/user/real")          # a link to it
        await view(rig, folder="/home/user/linked")                          # a second opening, through the link
        assert place(rig) == pushed("/var/home/user/real") and kept(rig) == saved("/var/home/user/real")  # one place
    asyncio.run(body())


async def arrow(rig, _page) -> None:
    """An arrow onto B."""
    await rig.table.call("select", {"session": B}, PAGE_CALLER)              # B selected, attached after the rest


async def enter(rig, _page) -> None:
    """↵ on A, the row the view opened over."""
    await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # A at once


async def start(rig, _page) -> None:
    """A person's start, which fails."""
    task = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))  # the launch
    await rig.settle()                                                       # it takes the pane
    rig.pty.end(1)                                                           # and fails
    await asyncio.wait_for(task, 1.0)                                        # its start ends


async def login(rig, _page) -> None:
    """Claude Code's login opened over the view."""
    assert (await rig.table.call("account-login", {}, PAGE_CALLER))["ok"] is True  # the Settings button


async def window(rig, page) -> None:
    """The last window closed, then one came back."""
    await rig.terminal.leave(page)                                           # no page
    rig.join()                                                               # a page again


@pytest.mark.parametrize("closer", [arrow, enter, start, login, window])
def test_the_app_closing_the_program_keeps_the_place(tmp_path, closer):
    # Catches: the person's «keep the row»: the place dropped when a session row is selected or opened, at a start,
    # under the login, or when the last window closes (each closes the view's program, none is its own end).
    async def body():
        rig, page = await attached(tmp_path)                                 # A attached
        before = await shown(rig)                                            # the view open, its pty
        await closer(rig, page)                                              # the app closes the program
        await rig.settle()                                                   # any end heard
        await rig.clock.advance(0.5)                                         # the rest, the list read again
        assert before.closed and place(rig) == pushed() and kept(rig) == saved()  # closed; the place kept
        return rig                                                           # for the case's own checks
    rig = asyncio.run(body())
    if closer is arrow:                                                      # the row selected
        assert rig.hub.view.selected == B and rig.pty.opened.argv == ("claude", "attach", B)  # B attached
    if closer is enter:                                                      # the row opened
        assert rig.hub.view.selected == A and rig.pty.opened.argv == ("claude", "attach", A)  # A attached


def test_a_press_on_the_row_opens_the_view_with_the_kept_folder_model_and_effort(tmp_path):
    # Catches: a row whose press opens the view in another folder, or without the model and the effort it had.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await view(rig, folder=OTHER, model="sonnet", effort="low")          # the place: OTHER, both chosen
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # ↵ on A: the program closed
        again = place(rig)                                                   # what the row draws and sends
        args = {k: again[k] for k in ("folder", "model", "effort") if again[k] is not None}  # each left out when None
        assert (await rig.table.call("agent-view", args, PAGE_CALLER))["ok"] is True  # the row's press
        assert rig.pty.opened.argv == (*VIEW, "--model", "sonnet", "--effort", "low") and rig.pty.opened.cwd == OTHER
        assert place(rig) == pushed(OTHER, "sonnet", "low")                  # the same place
    asyncio.run(body())


@pytest.mark.parametrize("code", [0, 3])
def test_the_programs_own_end_clears_the_place_and_lands_as_before(tmp_path, code):
    # Catches: a row left in the list for a view the person quit (or that failed), or a landing changed by the place.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open over A
        rig.pty.end(code)                                                    # the program ends by itself
        await rig.settle()                                                   # the end heard
        await rig.clock.advance(0.5)                                         # the landing: the rule's rest, the read
        assert place(rig) is None and kept(rig) is None                      # the place gone
        assert rig.hub.view.selected == A and rig.pty.opened.argv == ("claude", "attach", A)  # the row it opened over
    asyncio.run(body())


def test_the_programs_own_end_lands_on_the_newest_dispatched_and_clears_the_place(tmp_path):
    # Catches: the place cleared only when nothing was dispatched (the landing's other case).
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # it owns the size
        await shown(rig)                                                     # the view open over none
        rig.cli.entries = [entry(A), entry(B), entry(C, **WORKING)]          # C dispatched from it
        await rig.sessions.poll_once()                                       # claimed
        rig.pty.end(0)                                                       # the person left the view
        await rig.settle()                                                   # the end's read and choice
        await rig.clock.advance(0.5)                                         # the rest, the list read again
        return place(rig), kept(rig), rig.hub.view.selected, rig.pty.opened.argv
    assert asyncio.run(body()) == (None, None, C, ("claude", "attach", C))   # gone; C selected and attached


def test_the_programs_own_end_with_no_record_clears_the_place(tmp_path, monkeypatch):
    # Catches: the place cleared only through the record's choice (a backend that keeps no record never clears it).
    monkeypatch.setattr(Sessions, "record", property(lambda self: None))     # this backend keeps no record

    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open over A
        rig.pty.end(0)                                                       # the program ends by itself
        await rig.settle()                                                   # the end heard
        await rig.clock.advance(0.5)                                         # the attach rule's rest, the read
        return place(rig), kept(rig), rig.pty.opened.argv
    assert asyncio.run(body()) == (None, None, ("claude", "attach", A))      # gone; A by the plain rule


async def poll(rig) -> None:
    """A poll that lists the selected row, between the program's end and the chooser's turn."""
    await rig.sessions.poll_once()                                           # re-attaches A: the chooser never runs


async def pressed(rig) -> None:
    """A person's press on B, between the program's end and the chooser's turn."""
    await rig.table.call("select", {"session": B, "now": True}, PAGE_CALLER)  # B: the chooser never runs


@pytest.mark.parametrize("between", [poll, pressed])
def test_the_place_is_cleared_when_something_lands_before_the_chooser(tmp_path, between):
    # Catches: the clear tied to the chooser's turn: a poll or a press in that turn re-attaches and the chooser never
    # runs, so the row of a view that ended by itself would stay for ever.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open over A
        rig.pty.end(0)                                                       # the program ends by itself
        await between(rig)                                                   # before the clock's next turn
        await rig.settle()                                                   # its close heard
        await rig.clock.advance(0.5)                                         # every turn after it
        return place(rig), kept(rig)
    assert asyncio.run(body()) == (None, None)                               # gone all the same


def test_agent_view_close_with_the_view_in_the_pane_gives_the_pane_to_the_selected_row(tmp_path):
    # Catches: a close that leaves the view's program running, a pane left empty, or the place kept.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        before = await shown(rig)                                            # the view open over A
        answer = await close(rig)                                            # the trash's second press
        assert answer == {"ok": True, "result": {"closed": True}} and before.closed  # closed by the app
        assert place(rig) is None and kept(rig) is None                      # the place gone
        await rig.clock.advance(0.5)                                         # the rule's rest, the read
        assert rig.pty.opened.argv == ("claude", "attach", A) and pane(rig)["kind"] == "attach"  # A attached
    asyncio.run(body())


def test_agent_view_close_with_nothing_selected_shows_the_card_of_nothing_selected(tmp_path):
    # Catches: the ended view's screen left in the pane after the close.
    async def body():
        rig, _page = await attached(tmp_path, chosen=None)                   # nothing selected
        await shown(rig)                                                     # the view open over none
        assert (await close(rig))["result"] == {"closed": True}              # closed
        await rig.clock.advance(0.5)                                         # any rest
        return place(rig), pane(rig)["kind"], pane(rig)["card"]["kind"], len(rig.ptys)
    assert asyncio.run(body()) == (None, None, "none", 1)                    # the card; nothing attached


def test_agent_view_close_of_a_view_that_ended_gives_the_pane_back(tmp_path):
    # Catches: a close refused or ignored while the ended view's screen still shows.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open over A
        rig.pty.end(0)                                                       # the program ends by itself
        assert pane(rig)["kind"] == "agents" and pane(rig)["alive"] is False  # before its landing's turn
        assert (await close(rig))["result"] == {"closed": True}              # closed
        await rig.clock.advance(0.5)                                         # the rule's rest, the read
        return place(rig), rig.pty.opened.argv
    assert asyncio.run(body()) == (None, ("claude", "attach", A))            # gone; A attached


def test_agent_view_close_with_another_program_in_the_pane_only_clears_the_place(tmp_path):
    # Catches: a close that closes the session the pane shows (or a login) instead of only removing the row.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open, the place set
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # ↵ on A: the place kept
        attach = rig.pty                                                     # A's attach
        assert (await close(rig))["result"] == {"closed": True}              # the row removed
        assert place(rig) is None and kept(rig) is None                      # the place gone
        assert rig.pty is attach and not attach.closed and pane(rig)["kind"] == "attach"  # the pane untouched
    asyncio.run(body())


def test_agent_view_close_with_no_place_answers_and_changes_nothing(tmp_path):
    # Catches: an error for a close with nothing to close, or a pane closed by it.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached, no place
        attach, layout = rig.pty, dict(rig.store.layout)                     # as it is
        answer = await close(rig)                                            # nothing to close
        return answer, rig.pty is attach and not attach.closed, rig.store.layout == layout
    assert asyncio.run(body()) == ({"ok": True, "result": {"closed": False}}, True, True)


def test_agent_view_close_is_a_persons_command(tmp_path):
    # Catches: an outside caller able to close the view the person drives, or to remove its row.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open
        answer = await close(rig, OUTSIDE)                                   # from the control endpoint
        return answer, place(rig), pane(rig)["kind"]
    assert asyncio.run(body()) == ({"ok": False, "error": "agent-view-close: only the person does this, in "
                                    "HAIDES's window: tell them what you need, and why"}, pushed(), "agents")  # refused; nothing changed


async def held_by_a_launch(rig, folder: str) -> dict:
    """`agent-view` in `folder` while a person's start holds the pane; the start then ends."""
    task = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))  # the launch
    await rig.settle()                                                       # it holds the pane
    answer = await view(rig, folder=folder)                                  # refused
    rig.pty.end(1)                                                           # the launch fails
    await asyncio.wait_for(task, 1.0)                                        # its start ends
    return answer                                                            # the refusal


@pytest.mark.parametrize("before", [None, OTHER])
def test_a_refused_or_failed_opening_leaves_the_place_as_it_was(tmp_path, before):
    # Catches: a place set before the view's pty opened (a row for a view that never ran), or an older place lost.
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        if before is not None:                                               # a place set by an earlier opening
            await view(rig, folder=before)                                   # opened in OTHER
            await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # then closed by the app
        expected = None if before is None else pushed(before)                # the place before the presses
        assert (await held_by_a_launch(rig, FOLDER))["ok"] is False          # refused: a launch holds the pane
        assert place(rig) == expected                                        # as it was
        assert (await view(rig, folder=GONE))["ok"] is False                 # failed: its folder is gone
        assert place(rig) == expected and rig.terminal.kind is not PtyKind.AGENTS  # as it was
    asyncio.run(body())


def test_a_selection_made_without_an_attach_keeps_the_place(tmp_path):
    # Catches: a place dropped by a view transition other than its own (`select` and the rest leave it untouched).
    async def body():
        rig, _page = await attached(tmp_path)                                # A attached
        await shown(rig)                                                     # the view open, the place set
        rig.hub.apply(lambda v: select(v, B))                                # B selected, nothing asked of the pane
        return place(rig), kept(rig)
    assert asyncio.run(body()) == (pushed(), saved())                        # untouched
