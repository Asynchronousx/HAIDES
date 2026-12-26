"""`filter` through the table over the fakes: the results are a
state part of their own, put at every `filter` and at every read of the list; the drawn rows that match, then the
hidden entries that match; `n of m`; `w` goes over the rows drawn; the selection is left alone; the text is never in
the layout. `filter-folder`: the folders offered with nothing typed, one folder's rows alone (and its history), what
lets it go (the line closed, the selection moved to another folder, no row left after a whole read) and what keeps
it (a failed read, a move inside the folder, a poll). Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a failing list, as the adapter raises it
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three rows
ONE, TWO = "/home/user/project-1", "/home/user/project-2"                    # their two folders
NONE_CHOSEN = {"folders": [], "folders_more": 0, "folder": None, "folders_rest": [],
               "working": 0, "leading": 0}  # no offer, no folder
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # needs you


async def rig_of(tmp_path) -> Rig:
    """A in project-1 and B in project-2, both waiting; C calm in project-1; the record loaded."""
    rig = Rig(tmp_path, [entry(A, **WAITS), entry(B, cwd="/home/user/project-2", **WAITS), entry(C)])
    await rig.sessions.load_record()
    await rig.sessions.poll_once()
    return rig


def test_the_results_follow_the_text_and_a_new_poll_and_the_text_never_reaches_the_layout(tmp_path):
    # Catches: results computed once and stale at the next poll, a closed line that still narrows the
    # list, the text written to `layout.json` (written at each apply, never with the text), a wrong count.
    async def body():
        rig = await rig_of(tmp_path)
        closed = rig.hub.state()["search"]                                   # nothing while closed
        await rig.table.call("filter", {"text": ""}, PAGE_CALLER)            # the line opened, nothing typed
        empty = dict(rig.hub.state()["search"])
        await rig.table.call("filter", {"text": "project-1"}, PAGE_CALLER)   # typed
        typed = dict(rig.hub.state()["search"])
        rig.cli.entries = [entry(A, **WAITS), entry(B, cwd="/home/user/project-2", **WAITS), entry(C),
                           entry("0000000d")]                                # a new row in project-1
        await rig.sessions.poll_once()
        polled = dict(rig.hub.state()["search"])
        layout = dict(rig.store.layout or {})                                # what the next start reads
        await rig.table.call("filter", {}, PAGE_CALLER)                      # closed
        return closed, empty, typed, polled, layout, rig.hub.state()["search"], rig.hub.state()["view"]["filter"]
    closed, empty, typed, polled, layout, after, text = asyncio.run(body())
    assert closed == {"text": None, "keys": [], "hidden": [], "count": "", **NONE_CHOSEN} and after == closed
    assert text is None                                                      # closed
    assert empty == {"text": "", "keys": [C, B, A], "hidden": [], "count": "3 of 3", "folder": None, "folders_more": 0,
                     "folders_rest": [], "working": 2, "leading": 0,  # A and B wait, C is calm
                                                              # one account
                     "folders": [{"path": ONE, "label": "project-1", "sessions": 2},  # most sessions first
                                 {"path": TWO, "label": "project-2", "sessions": 1}]}
    assert typed == {"text": "project-1", "keys": [C, A], "hidden": [], "count": "2 of 3", **NONE_CHOSEN}
    assert polled["keys"] == ["0000000d", C, A] and polled["count"] == "3 of 4"
    assert "filter" not in layout


def test_hidden_entries_that_match_follow_the_rows_and_the_selection_is_left_alone(tmp_path):
    # Catches: the history left out of the results, a selection moved when its row stops matching.
    async def body():
        rig = await rig_of(tmp_path)
        await rig.table.call("select", {"session": B}, PAGE_CALLER)
        await rig.table.call("hide", {"session": A}, PAGE_CALLER)            # A hidden (stopped, still listed)
        await rig.table.call("filter", {"text": "project-1"}, PAGE_CALLER)   # B does not match
        return rig.hub.state()["search"], rig.hub.view.selected
    found, selected = asyncio.run(body())
    assert found["keys"] == [C] and [h["session_id"] for h in found["hidden"]] == [
        "00000000-0000-4000-8000-00000000000a"] and found["hidden"][0]["name"] == "made-up text 0000000a"
    assert selected == B                                                     # left alone


def test_w_goes_over_the_rows_the_open_filter_draws_then_leaves_it_for_the_others(tmp_path):
    """The head counts every session that needs the person: `w` never says that nobody does while one is out of the
    list by the words typed. Where it goes is in the list: the filter is closed on the way."""
    # Catches: `w` selecting a row the filter does not draw; «no session needs you» under a head that says «1 needs you».
    async def body():
        rig = await rig_of(tmp_path)
        await rig.table.call("select", {"session": C}, PAGE_CALLER)
        await rig.table.call("filter", {"text": "project-2"}, PAGE_CALLER)   # only B drawn
        seen = []
        for _ in range(3):
            answer = await rig.table.call("next-waiting", {}, PAGE_CALLER)
            seen.append((answer["result"]["selected"], answer["result"]["filter"]))
        rig.cli.entries = [entry(A), entry(B, cwd=TWO), entry(C), entry("0000000d")]  # each answered
        await rig.sessions.poll_once()
        await rig.table.call("filter", {"text": "project-2"}, PAGE_CALLER)
        return seen, await rig.table.call("next-waiting", {}, PAGE_CALLER), rig.hub.view.filter
    seen, none, filter = asyncio.run(body())
    assert seen[0] == (B, "project-2") and seen[1][0] != B and seen[1][1] is None and seen[2][1] is None
    assert none == {"ok": False, "error": "no session needs you"} and filter == "project-2"  # truly nobody: left open



def test_a_folder_chosen_draws_its_rows_and_history_alone_and_the_words_stay_inside(tmp_path):
    # Catches: a folder that narrows nothing, words that reach outside it, its history mixed with another's, `w` first
    # going over rows the folder does not draw, «n need you» narrowed by it, a closed line keeping it.
    async def body():
        rig = await rig_of(tmp_path)
        await rig.table.call("select", {"session": C}, PAGE_CALLER)
        await rig.table.call("hide", {"session": A}, PAGE_CALLER)            # A in the history, of project-1
        rig.cli.entries = [entry(A, **WAITS), entry(B, cwd=TWO, **WAITS), entry(C), entry("0000000d", **WAITS)]
        await rig.sessions.poll_once()                                       # D waits in project-1
        opened = (await rig.table.call("filter-folder", {"folder": ONE}, PAGE_CALLER))["result"]  # the line closed
        chosen = dict(rig.hub.state()["search"])                             # its rows alone
        await rig.table.call("filter", {"text": "made-up"}, PAGE_CALLER)     # words inside it
        typed = dict(rig.hub.state()["search"])
        w = [(await rig.table.call("next-waiting", {}, PAGE_CALLER))["result"] for _ in range(2)]  # D, then B
        need = rig.hub.state()["need_you"]                                   # every listed row, by design
        await rig.table.call("filter-folder", {"folder": ONE}, PAGE_CALLER)  # chosen again
        await rig.table.call("filter", {}, PAGE_CALLER)                      # closed: the folder goes too
        return opened, chosen, typed, w, need, rig.hub.view
    opened, chosen, typed, w, need, view = asyncio.run(body())
    assert (opened["filter"], opened["only_folder"]) == ("", ONE)                # opened; the rig reads it as written
    assert chosen == {"text": "", "keys": ["0000000d", C], "hidden": [], "count": "2 of 3", 
                      "folders": [],
                      "folders_more": 0, "folder": {"path": ONE, "label": "project-1"},
                      "folders_rest": [], "working": 0, "leading": 0}  # no offer with a folder
    assert typed["keys"] == ["0000000d", C] and [h["session_id"] for h in typed["hidden"]] == [
        "00000000-0000-4000-8000-00000000000a"] and typed["count"] == "2 of 3"  # B's folder never drawn
    assert [(one["selected"], one["only_folder"]) for one in w] == [("0000000d", ONE), (B, None)]  # inside it first
    assert need == 2 and (view.filter, view.only_folder) == (None, None)     # B and D; closed, all gone


def test_a_folder_no_row_runs_in_is_refused_and_left_out_lets_it_go(tmp_path):
    # Catches: a folder of no row drawn as an empty list, a let-go that closes the line or drops its words.
    async def body():
        rig = await rig_of(tmp_path)
        gone = await rig.table.call("filter-folder", {"folder": "/home/user/elsewhere"}, PAGE_CALLER)
        before = rig.hub.view                                                # nothing changed
        await rig.table.call("filter", {"text": "made-up"}, PAGE_CALLER)
        await rig.table.call("filter-folder", {"folder": TWO}, PAGE_CALLER)
        await rig.table.call("filter-folder", {}, PAGE_CALLER)               # every folder again
        return gone, before, rig.hub.view, rig.hub.state()["search"]["keys"]
    gone, before, after, keys = asyncio.run(body())
    assert gone == {"ok": False, "error": "filter-folder: no session in the list runs in /home/user/elsewhere"}
    assert (before.filter, before.only_folder) == (None, None)
    assert (after.filter, after.only_folder) == ("made-up", None) and keys == [C, B, A]


def test_the_selection_moved_to_another_folder_lets_it_go_and_a_poll_never_does(tmp_path):
    # Catches: a folder let go at a poll while the selected row is elsewhere, kept when the selection (a press, the
    # switcher, a start, a notification: each a `select`) goes to a row of another folder, dropped by a move inside.
    async def body():
        rig = await rig_of(tmp_path)
        await rig.table.call("select", {"session": B}, PAGE_CALLER)
        await rig.sessions.follow()                                          # the move, told
        await rig.table.call("filter-folder", {"folder": ONE}, PAGE_CALLER)  # B selected, in project-2
        await rig.sessions.poll_once()                                       # a poll: kept
        polled = rig.hub.view.only_folder
        await rig.table.call("select", {"session": C}, PAGE_CALLER)
        await rig.sessions.follow()                                          # inside the folder: kept
        inside = rig.hub.view.only_folder
        await rig.table.call("select", {"session": B}, PAGE_CALLER)
        await rig.sessions.follow()                                          # to project-2: let go
        return polled, inside, rig.hub.view, rig.hub.state()["search"]
    polled, inside, view, found = asyncio.run(body())
    assert polled == inside == ONE
    assert (view.filter, view.only_folder) == ("", None) and found["folder"] is None and len(found["folders"]) == 2


def test_no_row_left_lets_it_go_after_a_whole_read_only(tmp_path):
    # Catches: a failed read (no rows published) taken for an empty folder; the last row hidden keeping the folder.
    async def body():
        rig = await rig_of(tmp_path)
        await rig.table.call("filter-folder", {"folder": TWO}, PAGE_CALLER)
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the next read fails
        await rig.sessions.poll_once()
        failed = rig.hub.view.only_folder                                    # kept
        rig.cli.list_error = None                                            # whole again
        await rig.sessions.poll_once()                                       # B listed again: kept
        await rig.table.call("hide", {"session": B}, PAGE_CALLER)            # its last row hidden
        await rig.sessions.poll_once()
        return failed, rig.hub.view
    failed, view = asyncio.run(body())
    assert failed == TWO and (view.filter, view.only_folder) == ("", None)  # the line stays open


def test_hide_all_with_a_folder_chosen_hides_its_rows_only(tmp_path):
    # Catches: `hide-all` reading every row, not the rows the folder draws.
    async def body():
        rig = await rig_of(tmp_path)
        await rig.table.call("filter-folder", {"folder": ONE}, PAGE_CALLER)
        await rig.table.call("hide-all", {}, PAGE_CALLER)
        return [r.key for r in rig.sessions.shown_rows()]
    assert asyncio.run(body()) == [B]                                        # project-2's row stays


def test_the_last_frame_of_an_opening_offers_the_folders_and_of_a_close_none(tmp_path):
    # Catches: an opening whose last frame pushed lacks the offer, a close whose last frame keeps it (the page draws
    # from the last frame it gets; a first frame of the two is transient and allowed).
    async def body():
        rig = await rig_of(tmp_path)
        frames: list = []                                                    # every frame pushed from here on
        rig.hub.subscribe(lambda state: frames.append((state["view"]["filter"], len(state["search"]["folders"]))))
        frames.clear()                                                       # the subscription's own first frame
        await rig.table.call("filter", {"text": ""}, PAGE_CALLER)            # opened, nothing typed
        opened = list(frames); frames.clear()                                # its frames
        await rig.table.call("filter", {}, PAGE_CALLER)                      # closed
        return opened, list(frames)
    opened, closed = asyncio.run(body())
    assert opened[-1] == ("", 2) and closed[-1] == (None, 0)


def test_the_folders_beyond_the_six_come_beside_them(tmp_path):
    # Catches: the rest left out, drawn from the six, or counted apart from `folders_more`; a rest that stays closed.
    async def body():
        rig = Rig(tmp_path, [entry(f"0000001{n}", cwd=f"/home/user/made-up-{n}") for n in range(8)])  # eight folders
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        await rig.table.call("filter", {"text": ""}, PAGE_CALLER)            # opened, nothing typed
        opened = dict(rig.hub.state()["search"])
        await rig.table.call("filter", {}, PAGE_CALLER)                      # closed
        return opened, rig.hub.state()["search"]
    opened, closed = asyncio.run(body())
    assert [f["label"] for f in opened["folders"]] == [f"made-up-{n}" for n in range(6)] and opened["folders_more"] == 2
    assert opened["folders_rest"] == [{"path": f"/home/user/made-up-{n}", "label": f"made-up-{n}", "sessions": 1}
                                      for n in (6, 7)]
    assert closed["folders_rest"] == []
