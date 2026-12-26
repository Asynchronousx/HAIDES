"""«Working» (`filter-working`) through the real wiring over the fakes: the line's number, the rows it draws and its
place beside the folders; what it does with the selected row (kept once drawn or gone to, never drawn at rest before the
choice); what lets it go (the line closed, a folder, no row left after a whole read) and what keeps it (a failed read,
the selection moved). Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a failing list, as the adapter raises it
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.fakes.ready_store import FakeReadyStore                           # `ready.json` in memory
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.two_rig import both as two_lists, its, there             # a second list beside it

ASKS, WORKS, READY, REST, STILL = "0000000a", "0000000b", "0000000c", "0000000d", "0000000e"  # five rows
ONE, TWO = "/home/user/project-1", "/home/user/project-2"                    # their two folders
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # needs you
BUSY = {"state": "working", "status": "busy"}                                # works
NONE = "filter-working: no session is working, ready or needs you"           # the refusal


def listed(asks: dict = WAITS, works: dict = BUSY, rest: "dict | None" = None) -> list[dict]:
    """The five rows, newest last (the list draws them the other way round); three states a case changes."""
    return [entry(ASKS, **asks), entry(WORKS, **works), entry(READY, cwd=TWO), entry(REST, **(rest or {})),
            entry(STILL, state="stopped", pid=None, status=None)]            # not running


async def rig_of(tmp_path, *, asks: dict = WAITS, works: dict = BUSY, ready: tuple = (READY,)) -> Rig:
    """The rows read once, `READY` ready since the last run, a page that shows its pane."""
    store = FakeReadyStore()                                                 # in memory
    store.ready = list(ready)                                                # as the last run left it
    rig = Rig(tmp_path, listed(asks, works), ready=store)
    rig.join()                                                               # visible, its terminal on screen
    await rig.sessions.load_record()
    await rig.backend.ready.load()                                           # the kept mark
    await rig.sessions.poll_once()
    return rig


async def do(rig: Rig, name: str, **args) -> dict:
    """One command of the page, the re-roots it started done."""
    answer = await rig.table.call(name, args, PAGE_CALLER)
    await rig.settle()
    return answer


def found(rig: Rig) -> dict:
    """The filter's results as pushed."""
    return dict(rig.hub.state()["search"])


def test_the_line_says_how_many_and_chosen_it_draws_them_alone_with_the_words_literal_inside(tmp_path):
    # Catches: a number that is not what a press draws, a folder still offered beside it, the history under it, words
    # that stop being words inside it, `w` going outside it, a line closed that keeps it, any of it saved.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "hide", session=STILL)                                 # one in the history
        await do(rig, "filter", text="")                                     # opened, nothing typed
        offered = found(rig)
        answer = (await do(rig, "filter-working", on=True))["result"]        # chosen
        chosen = found(rig)
        await do(rig, "filter", text="ready")                                # a word inside it
        typed = found(rig)
        await do(rig, "filter", text="made-up")                              # every row's, and the hidden one's
        every = found(rig)
        layout = dict(rig.store.layout or {})                                # what the next start reads
        w = [await do(rig, "next-waiting") for _ in range(2)]                # the one that asks, then none
        await do(rig, "filter")                                              # closed
        return offered, answer, chosen, typed, every, layout, w, rig.hub.view, found(rig)
    offered, answer, chosen, typed, every, layout, w, view, closed = asyncio.run(body())
    assert offered["working"] == 3 and offered["count"] == "4 of 4" and [f["label"] for f in offered["folders"]] == [
        "project-1", "project-2"]
    assert (answer["filter"], answer["only_working"], answer["only_folder"]) == ("", True, None)
    assert chosen == {"text": "", "keys": [READY, WORKS, ASKS], "hidden": [], "count": "3 of 4",
                      "folders": [],
                      "folders_more": 0, "folder": None, "folders_rest": [], "working": 0, "leading": 0}
    assert typed["keys"] == [READY] and typed["count"] == "1 of 4"           # «ready» finds the word, not the group
    assert every["keys"] == [READY, WORKS, ASKS] and every["hidden"] == []   # the hidden one is not active
    assert w[0]["result"]["selected"] == ASKS and w[1] == {"ok": False, "error": "no other session needs you"}
    assert not {"only_working", "kept", "filter"} & set(layout)
    assert (view.filter, view.only_working, view.kept) == (None, False, None) and closed["keys"] == []


def test_with_none_active_it_is_not_offered_and_is_refused_and_nothing_changes(tmp_path):
    # Catches: a press, or a caller, that draws an empty list; the line opened by a refusal.
    async def body():
        rig = await rig_of(tmp_path, asks={}, works={}, ready=())            # every row at rest
        refused = await do(rig, "filter-working", on=True)
        before = rig.hub.view
        await do(rig, "filter", text="")
        return refused, before, found(rig)
    refused, before, offered = asyncio.run(body())
    assert refused == {"ok": False, "error": NONE} and (before.filter, before.only_working) == (None, False)
    assert offered["working"] == 0 and len(offered["folders"]) == 2          # the folders stay offered


def test_a_ready_row_opened_never_leaves_the_list_and_goes_when_the_selection_moves(tmp_path):
    # Catches: the row that turns grey at the press taken from under the pointer (at once, or at the next read), or
    # kept for ever.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "filter-working", on=True)
        frames: list = []                                                    # every frame's rows from the press on
        rig.hub.subscribe(lambda state: frames.append((state["view"]["selected"], tuple(state["search"]["keys"]))))
        frames.clear()                                                       # the subscription's own first frame
        await do(rig, "select", session=READY, open=True)                    # pressed: looked at
        tone = next(r["tone"] for r in rig.hub.state()["rows"] if r["key"] == READY)
        await rig.sessions.poll_once()                                       # the next read
        opened = [keys for selected, keys in frames if selected == READY]
        await do(rig, "select", session=WORKS)                               # another row
        return tone, opened, found(rig)["keys"], rig.hub.view.kept
    tone, opened, after, kept = asyncio.run(body())
    assert tone == "dim" and opened and all(READY in keys for keys in opened)  # grey, and there in every frame
    assert after == [WORKS, ASKS] and kept == WORKS


def test_a_row_at_rest_is_drawn_when_gone_to_and_not_when_it_was_selected_before(tmp_path):
    # Catches: a selected row at rest in a list whose line said how many are active; a row the person goes to (the
    # switcher, a new session) that the list does not draw.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "select", session=REST)                                # at rest, selected first
        await do(rig, "filter-working", on=True)
        before = found(rig)
        await rig.sessions.poll_once()                                       # and at the next read
        polled = found(rig)["keys"]
        await do(rig, "select", session=STILL)                               # gone to, at rest
        gone_to = found(rig)
        await do(rig, "filter-working", on=True)                             # chosen again (a caller): still drawn
        again = found(rig)["keys"]
        await do(rig, "select", session=ASKS)                                # and left
        return before, polled, gone_to, again, found(rig)["keys"]
    before, polled, gone_to, again, left = asyncio.run(body())
    assert before["keys"] == polled == [READY, WORKS, ASKS] and before["count"] == "3 of 5"
    assert gone_to["keys"] == again == [STILL, READY, WORKS, ASKS] and gone_to["count"] == "4 of 5"
    assert left == [READY, WORKS, ASKS]


def test_a_row_that_works_and_comes_to_rest_stays_while_it_is_selected_and_leaves_otherwise(tmp_path):
    # Catches: the session the person watches gone from the list as its turn ends (one active at the choice, or one that
    # began to work after it); one that ended elsewhere kept.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "select", session=REST, open=True)                     # at rest at the choice: not drawn
        await do(rig, "filter-working", on=True)
        began = []                                                           # as it works, and once its turn ends
        for state in (BUSY, {}):                                             # the person gave it a prompt
            rig.cli.entries = listed(rest=state)
            await rig.sessions.poll_once()
            began.append(found(rig)["keys"])
        await do(rig, "select", session=WORKS, open=True)                    # watched
        rig.cli.entries = listed(works={})                                   # its turn ends
        await rig.sessions.poll_once()
        watched = found(rig)["keys"]
        rig.cli.entries = listed(asks={}, works={})                          # so does the other's
        await rig.sessions.poll_once()                                       # unseen: ready
        await do(rig, "select", session=ASKS, open=True)                     # looked at, then left
        await do(rig, "select", session=READY, open=True)
        return began, watched, found(rig)["keys"]
    began, watched, after = asyncio.run(body())
    assert began == [[REST, READY, WORKS, ASKS]] * 2 and watched == [READY, WORKS, ASKS] and after == [READY]


def test_no_row_left_lets_it_go_after_a_whole_read_only_and_the_line_stays_open(tmp_path):
    # Catches: an empty list with nothing to press; a failed read (no rows published) taken for one.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "filter-working", on=True)
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the next read fails
        await rig.sessions.poll_once()
        failed = rig.hub.view.only_working                                   # kept
        rig.cli.list_error, rig.cli.entries = None, [entry(REST), entry(STILL, state="stopped", pid=None)]  # none active
        await rig.sessions.poll_once()
        return failed, rig.hub.view, found(rig)
    failed, view, after = asyncio.run(body())
    assert failed is True and (view.filter, view.only_working, view.kept) == ("", False, None)
    assert after["keys"] == [STILL, REST] and after["working"] == 0


def test_a_second_list_that_cannot_be_read_keeps_it_when_its_sessions_were_the_active_ones(tmp_path):
    # Catches: «Working» let go because the default list was read whole with nobody active in it, while the one list
    # that has active sessions could not be read (its rows are not published: nobody is known to have come to rest).
    async def body():
        rig, other = two_lists(tmp_path, [entry(REST)], there(WORKS, **BUSY))  # one at rest here, one working there
        await rig.sessions.poll_once(); await rig.sessions.poll_once(its(WORKS))  # each list read
        await do(rig, "filter-working", on=True)
        chosen = found(rig)["keys"]
        other.error = CliError("made-up list failure", CliResult(CommandLine(("made-up",), "/"), 1, "", ""))
        await rig.sessions.poll_once(its(WORKS)); await rig.sessions.poll_once()  # it fails; the other reads whole
        failed = rig.hub.view.only_working                                   # kept
        other.error, other.rows = None, (there(WORKS, state="stopped", pid=None, status=None),)  # read again: at rest
        await rig.sessions.poll_once(its(WORKS))
        return chosen, failed, rig.hub.view.only_working
    assert asyncio.run(body()) == ([its(WORKS)], True, False)


def test_it_takes_a_folder_s_place_and_gives_it_back_and_hide_all_hides_what_it_draws(tmp_path):
    # Catches: a folder and «Working» narrowing the list together, `hide-all` reading the rows it does not draw.
    async def body():
        rig = await rig_of(tmp_path)
        await do(rig, "filter-folder", folder=ONE)                           # one folder
        await do(rig, "filter-working", on=True)                             # instead of it
        both = [(rig.hub.view.only_folder, found(rig)["keys"])]
        await do(rig, "filter-folder", folder=ONE)                           # and back
        both.append((rig.hub.view.only_working, found(rig)["keys"]))
        await do(rig, "filter-working", on=True)
        await do(rig, "filter-working", on=False)                            # let go: the offer again
        offered = found(rig)
        await do(rig, "filter-working", on=True)
        await do(rig, "hide-all")
        return both, offered, [r.key for r in rig.sessions.shown_rows()]
    both, offered, left = asyncio.run(body())
    assert both == [(None, [READY, WORKS, ASKS]), (False, [STILL, REST, WORKS, ASKS])]
    assert offered["working"] == 3 and len(offered["folders"]) == 2 and offered["count"] == "5 of 5"
    assert left == [STILL, REST]
