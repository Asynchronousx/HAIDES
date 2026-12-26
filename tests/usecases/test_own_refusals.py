"""A session that is not the app's own, named to a command, in the real wiring over the
fakes with the real claim policy: every command of the table that takes a session refuses it in the same words, by its
id, a prefix or its exact name, and nothing is typed into, stopped, restarted, deleted, brought or attached for it, by
any path; `hide` refuses it before any stop. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case per command

from ade.model import own as rules                                           # the real policy
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from ade.usecases.hiding import Hiding                                       # the use case behind `hide`
from ade.usecases.own import NotOwn                                          # its refusal
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

A, B = "0000000a", "000000b7"                                                # the app's own; a stranger
WORDS = "made-up text 000000b7 runs outside the app: `adopt` it first, or open it from the new-session panel"
PLAIN = ("sid:00000000-0000-4000-8000-0000000000b1 runs outside the app: `adopt` it first, or open it from the "
         "new-session panel")                                                # a plain terminal's session, no name
EXTRA = {"file-diff": {"path": "a.txt"}, "file": {"path": "a.txt"}, "subagent-items": {"agent": "a1"},
         "file-formatted": {"path": "a.md"}, "file-picture": {"path": "a.png"},
         "dropped": {"paths": ["/a.png"]}, **{name: {"text": "a.txt"} for name in ("link", "open-link", "reveal-link")},
         "carry": {"source": ""}, "move": {"before": A}, "group-move": {"group": "group:1"}}  # the other arguments
NAMES_IT = {"group-move": "before"}                                          # the argument that names a session, not `session`
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller


async def ready(tmp_path) -> Rig:
    """A own (marked, as a launch marks it), B and a plain terminal's session listed outside the app; a page."""
    rig = Rig(tmp_path, [entry(A), entry(B, pid=4343), interactive()], claim=rules.claimed)
    rig.settings.load()                                                      # the defaults, pushed
    rig.join()                                                               # a page shows the pane
    await rig.sessions.load_record()
    await rig.sessions.poll_once()
    await rig.backend.sessions.record.mark([rig.row(A)])                     # the app's own
    await rig.sessions.poll_once()
    return rig


def session_commands(rig) -> list[str]:
    """Every command of the table with an argument of the type `session`, but `adopt` (its own)."""
    return sorted(c["name"] for c in rig.table.listing() if c["name"] != "adopt"
                  and any(a["type"] == "session" for a in c["args"]))        # read from the table itself


def test_the_commands_that_take_a_session_are_the_ones_this_check_names(tmp_path):
    # Catches: a command added later that takes a session and is not checked below (the list is the table's own).
    assert session_commands(Rig(tmp_path)) == sorted([
        "artifacts", "back", "bring", "carry", "delete", "diff", "file", "file-diff", "file-formatted", "file-picture", "group", "group-move", "hide", "logs", "ls",
        "lead-on", "lead-yes", "lead-no", "lead-words", "tell",              # a key that is asked about; the one that leads
        "dropped", "link", "open-link", "out", "redraw", "reveal-link",      # a session's own window's
        "move", "pin", "rename", "restart", "select", "stop", "subagent-items", "subagents", "ungroup", "worktrees"])


@pytest.mark.parametrize("command", ["artifacts", "bring", "out", "delete", "diff", "file", "file-diff", "file-formatted", "file-picture",
                                     "group", "group-move", "ungroup", "hide", "lead-on",
                                     "logs", "ls", "move", "pin", "rename", "restart", "select", "stop", "subagent-items",
                                     "subagents", "worktrees"])
def test_every_command_refuses_a_session_outside_the_app_and_runs_nothing_for_it(tmp_path, command):
    # Catches: a command that types into, stops, restarts, deletes, brings, attaches or reads a session the person
    # never opened in the app; or one that refuses it in words that do not say why nor the way in.
    async def body():
        rig = await ready(tmp_path)
        before = (list(rig.cli.calls), len(rig.ptys), rig.hub.view.selected)
        answer = await rig.table.call(command, {NAMES_IT.get(command, "session"): B, **EXTRA.get(command, {})}, PAGE_CALLER)
        plain = await rig.table.call(command, {NAMES_IT.get(command, "session"): "sid:00000000-0000-4000-8000-0000000000b1",
                                               **EXTRA.get(command, {})}, PAGE_CALLER)
        after = (list(rig.cli.calls), len(rig.ptys), rig.hub.view.selected)
        return answer, plain, before, after
    answer, plain, before, after = asyncio.run(body())
    assert answer == {"ok": False, "error": WORDS} and plain == {"ok": False, "error": PLAIN}
    assert after == before                                                   # nothing run, attached or selected


@pytest.mark.parametrize("command", ["back", "dropped", "link", "open-link", "redraw", "reveal-link"])
def test_what_a_sessions_own_window_asks_is_refused_for_one_that_is_in_none(tmp_path, command):
    # Catches: a page that names a session which is not in a window, a stranger say, and reads or types there.
    async def body():
        rig = await ready(tmp_path)
        before = (list(rig.cli.calls), len(rig.ptys), rig.hub.view.selected)
        answer = await rig.table.call(command, {"session": B, **EXTRA.get(command, {})}, PAGE_CALLER)
        return answer, before == (list(rig.cli.calls), len(rig.ptys), rig.hub.view.selected)
    answer, same = asyncio.run(body())
    assert not answer["ok"] and answer["error"].endswith("it is not in a window of its own") and same


@pytest.mark.parametrize("name", ["000000b7", "000000b", "made-up text 000000b7"], ids=["id", "prefix", "name"])
def test_a_stranger_is_refused_by_its_id_a_prefix_or_its_exact_name_from_either_way_in(tmp_path, name):
    # Catches: a prefix or a name that slips past the check (it would reach `claude stop` for a stranger), or an
    # outside caller let through where the page is not.
    async def body():
        rig = await ready(tmp_path)
        return [await rig.table.call("stop", {"session": name}, c) for c in (PAGE_CALLER, CALLER)], rig.cli.calls
    answers, calls = asyncio.run(body())
    assert answers == [{"ok": False, "error": WORDS}] * 2 and "stop" not in [n for n, _ in calls]


def test_an_own_row_is_still_named_and_acted_on(tmp_path):
    # Catches: the check refusing the app's own sessions too (every command dead).
    async def body():
        rig = await ready(tmp_path)
        return await rig.table.call("stop", {"session": A}, PAGE_CALLER), rig.cli.calls
    answer, calls = asyncio.run(body())
    assert answer["ok"] is True and ("stop", "/home/user/project-1") in calls


def test_hide_refuses_a_row_that_is_not_own_before_any_stop(tmp_path):
    # Catches: the hide use case stopping a stranger before finding it has no entry (the record's take
    # back then fails on `None`), whatever path reaches it.
    async def body():
        rig = await ready(tmp_path)
        hiding = Hiding(rig.sessions, rig.lifecycle, rig.terminal, rig.hub, None)
        with pytest.raises(NotOwn) as refused:
            await hiding.hide(rig.row(B))                                    # a live background row
        return str(refused.value), rig.cli.calls
    words, calls = asyncio.run(body())
    assert words == WORDS and "stop" not in [n for n, _ in calls]
