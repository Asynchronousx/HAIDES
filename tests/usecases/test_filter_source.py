"""The accounts left out of the list (`filter-clis`, `filter-source`) through the real wiring over the fakes: the row
that says so, opened by a choice and closed with the choice kept, but not over a restart; an account left out, listed again or alone, beside
the filter's words, its folder and «Working»; what the list then counts, with the filter's line closed too; what lists
an account again (the selection on a session of its own, no session left after its own whole read, the account forgotten,
the last one listed gone) and what does not (its own read that failed, a list left empty by choice); every refusal in words. Every expected value is
written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a failing list, as the adapter raises it
from ade.model.view_state import view_state                                  # the view as pushed
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.accounts_rig import ID, add, done, lists, mine, rig_of, started  # accounts that come and go
from tests.usecases.two_rig import A, APPROVAL, B, OTHER, WORKING, both, entry, its, read, there  # two accounts

NAME = "Made-up CLI"                                                         # the other CLI, by its name
FAILED = CliError("made-up failure", CliResult(CommandLine(("made-up",), "/"), 1, "", ""))
HIDDEN = "00000000-0000-4000-8000-00000000000a"                              # the conversation of A
ONE, TWO = "/home/user/project-1", "/home/user/project-2"                    # the folder of A here; the other's own
EVERY = [B, its(B), A, its(A)]                                               # as listed: by their starts, the last first


async def two(tmp_path):
    """Two rows on each of two accounts, read once, a visible page."""
    rig, other = both(tmp_path, [entry(A, **APPROVAL), entry(B)], there(A), there(B, **WORKING))
    rig.join()
    await read(rig)
    return rig, other


async def do(rig, name: str, **args) -> dict:
    """One command of the page, the re-roots it started done."""
    answer = await rig.table.call(name, args, PAGE_CALLER)
    await rig.settle()
    return answer


def found(rig) -> dict:
    """The filter's results as pushed."""
    return dict(rig.hub.state()["search"])


def seen(rig) -> tuple:
    """The accounts left out and whether the row is open; the rows drawn and the head's count."""
    view, search = rig.hub.view, found(rig)
    return view.hidden_sources, view.cli_row, search["keys"], search["count"]


def test_an_account_left_out_takes_its_rows_along_with_the_line_closed_and_the_row_says_so(tmp_path):
    # Catches: a row of an account left out still drawn, a list narrowed with its row closed, a count of the rows drawn
    # alone, a history or an offer of a line that is not open, a choice that the next start reads.
    async def body():
        rig, _ = await two(tmp_path)
        before = view_state(rig.hub.view)
        steps = []
        for name, args in (("filter-source", {"source": OTHER, "shown": False}), ("filter-source", {"source": NAME, "shown": True}),
                           ("filter-source", {"source": ""}), ("filter-source", {}), ("filter-clis", {"on": False})):
            assert (await do(rig, name, **args))["ok"]
            steps.append(seen(rig))
        await do(rig, "filter-source", source="", shown=False)
        layout, line = dict(rig.store.layout or {}), found(rig)
        await do(rig, "filter-clis", on=True); kept = seen(rig)              # open already: as it was
        await do(rig, "filter-clis", on=False); shut = seen(rig)
        await read(rig); await do(rig, "select", session=its(A))             # a poll; a session that is listed
        still = seen(rig); await do(rig, "filter-source", source=OTHER, shown=True)
        return before, steps, layout, line, kept, (shut, still, seen(rig))
    before, steps, layout, line, kept, closed = asyncio.run(body())
    assert (before["hidden_sources"], before["cli_row"]) == ([], False)
    assert steps == [((OTHER,), True, [B, A], "2 of 4"), ((), True, [], ""), ((OTHER,), True, [B, A], "2 of 4"),
                     ((), True, [], ""), ((), False, [], "")]                # nothing narrows it: no results needed
    assert (line["text"], line["hidden"], line["folders"], line["working"]) == (None, [], [], 0)
    assert not any("source" in key or "cli" in key for key in layout)
    assert kept == (("",), True, [its(B), its(A)], "2 of 4") and closed == ((("",), False, [its(B), its(A)], "2 of 4"),) * 3
    # Catches: a choice that goes with its row, a row that a poll or a session listed already opens again.


def test_every_one_may_be_left_out_and_one_command_lists_them_all(tmp_path):
    # Catches: the last sign pressed that lists the others instead; a poll that brings back what was left out; a list
    # that stays empty.
    async def body():
        rig, _ = await two(tmp_path)
        await do(rig, "filter-source", source="", shown=False)
        await do(rig, "filter-source", source=OTHER, shown=False)
        none = seen(rig); await read(rig); polled = seen(rig)
        await do(rig, "filter-source")
        return none, polled, seen(rig)
    none = (("", OTHER), True, [], "0 of 4")
    assert asyncio.run(body()) == (none, none, ((), True, [], ""))           # the row stays open


def test_it_stands_beside_the_lines_words_its_folder_and_working_only(tmp_path):
    # Catches: a choice of one that lets the other go, an offer or a history that counts an account left out, a line
    # closed that lists it again.
    async def body():
        rig, _ = await two(tmp_path)
        await do(rig, "hide", session=its(A)); await do(rig, "hide", session=B)  # one in each history
        await do(rig, "filter-source", source="", shown=False)               # Claude Code's left out
        await do(rig, "filter", text="")
        offered = found(rig)
        await do(rig, "filter", text="made-up")                              # in every session's name
        typed = found(rig)
        refused = await do(rig, "filter-folder", folder=ONE)                 # only the account left out runs there
        steps = []
        for name, args in (("filter-folder", {"folder": TWO}), ("filter-working", {"on": True}), ("filter", {})):
            assert (await do(rig, name, **args))["ok"]
            view = rig.hub.view
            steps.append((view.only_folder, view.only_working, view.filter, view.hidden_sources, found(rig)["keys"]))
        return offered, typed, refused, steps
    offered, typed, refused, steps = asyncio.run(body())
    assert (offered["count"], offered["keys"], offered["folders"]) == ("1 of 2", [its(B)], [])  # one folder of its own
    assert typed["keys"] == [its(B)] and [e["session_id"] for e in typed["hidden"]] == [its(HIDDEN)]
    assert not refused["ok"] and refused["error"].startswith("filter-folder: no session in the list runs in")
    assert steps == [(TWO, False, "made-up", ("",), [its(B)]), (None, True, "made-up", ("",), [its(B)]),
                     (None, False, None, ("",), [its(B)])]                   # the line closed: still left out


def test_a_folder_or_working_only_with_no_session_left_by_the_choice_is_let_go(tmp_path):
    # Catches: an empty list that a sign made, under the name of a folder or of «Working».
    async def body(name: str, **args) -> tuple:
        rig, _ = await two(tmp_path / name)
        await do(rig, "select", session=B)                                   # nothing in the pane of the two at work
        await do(rig, name, **args)
        before = found(rig)["keys"]
        await do(rig, "filter-source", source=OTHER, shown=False)
        view = rig.hub.view
        return before, view.only_folder, view.only_working, view.filter, found(rig)["keys"]
    assert asyncio.run(body("filter-folder", folder=TWO)) == ([its(B), its(A)], None, False, "", [B, A])
    active = asyncio.run(body("filter-working", on=True))
    assert active == ([its(B), A], None, True, "", [A])                      # one of them is active still: it stays


def test_a_selection_on_a_session_left_out_lists_its_account_and_a_poll_never_does(tmp_path):
    # Catches: a selected row that the list does not draw; an account listed again because the list was read; the others
    # left out listed with it; `w` that finds nobody because the one that waits is left out.
    async def body():
        rig, _ = await two(tmp_path)
        await do(rig, "select", session=B)
        await do(rig, "filter-source", source=OTHER)                         # the selected row is left out itself
        steps = [seen(rig)[0]]
        await read(rig); steps.append(seen(rig)[0])
        await do(rig, "select", session=its(A)); steps.append(seen(rig)[0])  # its own
        waits = await do(rig, "next-waiting")                                # A, of the account left out
        return steps, waits["ok"], rig.hub.view.selected, seen(rig)
    steps, went, selected, after = asyncio.run(body())
    assert steps == [("",)] * 3 and went and selected == A and after == ((), True, [], "")


def test_an_account_whose_sessions_are_gone_is_left_out_no_more_once_its_own_list_was_read(tmp_path):
    # Catches: an account with no sign in the row that hides the next session it starts; one listed because its CLI
    # failed once; an empty list when the only account listed loses its last session.
    async def body(out: str) -> list:
        rig, other = await two(tmp_path / (out or "first"))
        await do(rig, "filter-source", source=out, shown=False)
        other.error = FAILED                                                 # it proves nothing
        await read(rig); steps = [seen(rig)[0]]
        other.error, other.rows = None, ()                                   # its sessions are gone
        await read(rig); steps.append(seen(rig)[0])
        return steps
    assert asyncio.run(body(OTHER)) == [(OTHER,), ()]                        # the one left out
    assert asyncio.run(body("")) == [("",), ()]                              # the one listed: nothing else would be


def test_an_account_forgotten_is_left_out_no_more_and_the_only_one_left_is_listed(tmp_path):
    # Catches: a list narrowed to nobody until the next read; an account left out listed because another one left.
    async def body(out: tuple, left: tuple) -> list:
        rig = await started(rig_of(tmp_path / "-".join((*out, "x", *left)), A, work=lists(there(B)),
                                   home=lists(there(A))))
        await add(rig); await add(rig, "home", "/home/user/.claude-home")
        rig.join()
        for name in out:
            await done(rig, "filter-source", source=name, shown=False)
        steps = []
        for name in left:
            await done(rig, "account-forget", source=name)                   # with no read since
            steps.append(rig.hub.view.hidden_sources)
        return steps
    assert asyncio.run(body(("work",), ("work",))) == [()]                   # its own
    assert asyncio.run(body(("",), ("work", "home"))) == [("",), ()]         # another's: kept, until it would be alone
    assert mine(B) == f"{ID}/{B}"                                            # whose the row that left was


def test_every_refusal_says_why_and_changes_nothing(tmp_path):
    # Catches: a list emptied by a name nobody has, or by an account that has no session.
    async def body():
        rig, other = await two(tmp_path)
        await do(rig, "filter-source", source="nobody", shown=False)
        unknown = await do(rig, "filter-source", source="nobody")
        other.rows = ()
        await read(rig)
        answers = [await do(rig, "filter-source", source=OTHER, **more) for more in ({}, {"shown": False}, {"shown": True})]
        only = [await do(rig, "filter-source", source="", **more) for more in ({}, {"shown": False}, {"shown": True})]
        return unknown, answers, only, seen(rig)
    unknown, answers, only, after = asyncio.run(body())
    assert not unknown["ok"] and "nobody" in unknown["error"]
    assert answers == [{"ok": False, "error": "filter-source: that account has no session in the list"}] * 3
    assert only[0] == {"ok": False, "error": "filter-source: every session in the list is on that account"}
    assert only[1]["ok"] and only[2]["ok"] and after == ((), True, [], "")   # one alone is left out too, and back


def test_a_typed_word_finds_the_sessions_of_a_cli_and_only_those_listed(tmp_path):
    # Catches: a CLI's name that finds nothing in the list or in the history, or that finds what is left out; the CLIs
    # offered as lines of the filter.
    async def body():
        rig, _ = await two(tmp_path)
        await do(rig, "filter", text="")
        offered = set(found(rig))
        await do(rig, "hide", session=its(A))
        await do(rig, "filter", text=NAME)
        typed = found(rig)
        await do(rig, "filter-source", source=OTHER, shown=False)            # its name finds nothing listed now
        return offered, typed, found(rig)
    offered, typed, out = asyncio.run(body())
    assert "sources" not in offered
    assert typed["keys"] == [its(B)] and [e["session_id"] for e in typed["hidden"]] == [its(HIDDEN)]
    assert typed["count"] == "1 of 3" and (out["keys"], out["hidden"], out["count"]) == ([], [], "0 of 3")


def test_a_session_moved_with_a_cli_left_out_lands_beside_the_one_that_is_seen(tmp_path):
    # Catches: a move refused, or one that overtakes a session nobody sees, which then follows another.
    async def body(by_cli):
        rig, _ = await two(tmp_path)
        if by_cli:
            await rig.table.call("setting", {"name": "by_cli", "value": "on"}, PAGE_CALLER)
        await do(rig, "filter-source", source=OTHER, shown=False); await do(rig, "filter-clis", on=False)
        answer = await do(rig, "move", session=A, before=B)
        first = [row["key"] for row in rig.hub.state()["rows"]]
        await do(rig, "move", session=A, after=B)                            # and back under it
        last = [row["key"] for row in rig.hub.state()["rows"]]
        await do(rig, "filter-source"); await rig.table.call("setting", {"name": "by_cli", "value": "off"}, PAGE_CALLER)
        return answer["ok"], first, last, [row["key"] for row in rig.hub.state()["rows"]]
    whole = [B, its(B), its(A), A]                                           # the one order, as the hand left it
    for by_cli, last in ((False, whole), (True, [B, A, its(B), its(A)])):    # by CLI each stands under its heading
        assert asyncio.run(body(by_cli)) == (True, [A, B, its(B), its(A)], last, whole)


def test_a_move_says_its_place_among_the_sessions_that_are_listed(tmp_path):
    # Catches: «place 3 of 4» heard in a list of two, for a session or for a group.
    async def body():
        rig, _ = await two(tmp_path)
        whole = await do(rig, "move", session=A, before=B)                   # B, its(B), A, its(A) so far
        await do(rig, "filter-source", source="", shown=False)               # its(B) and its(A) stay
        alone = await do(rig, "move", session=its(A), before=its(B))
        made = await rig.table.call("group", {"session": its(B), "name": "Shop"}, PAGE_CALLER)  # alone
        line = await do(rig, "group-move", group="Shop", before=its(A))
        return whole, alone, made, line
    said = asyncio.run(body())
    assert [(one["result"]["place"], one["result"]["of"]) for one in said] == [(1, 4), (1, 2), (2, 2), (1, 2)], said
