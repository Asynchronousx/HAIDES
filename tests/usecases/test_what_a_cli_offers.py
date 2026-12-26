"""What a CLI does not offer is refused before anything is run, and is on no card and in no row. One ability is taken
away at a time, from Claude Code or from a second source beside it. Would catch: a line of another shape run because
nobody asked first, a pane left waiting for something that cannot happen, a way out offered that leads nowhere, a
session of one CLI spoken of in the name of another.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # one ability less

import pytest                                                                # one case an ability

import ade.adapters.claude.source as claude                                  # what Claude Code declares
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a page's command; an outside caller's
from tests.usecases.rig import Rig                                           # the real wiring over the fakes
from tests.usecases.test_notes_words import GONE, GoneRig                    # a folder no terminal opens in
from tests.usecases.test_two_records import begun, do, history, refused, sid   # one command; a start's reads
from tests.usecases.test_two_records_start import last_run, on_the_clock     # two starts; time that passes
from tests.usecases.two_rig import (A, ALL, B, HERE, OTHER, beside, both, drawn, elsewhere, entry, its,  # two lists
                                    read, there)

SCRIPT = Caller(Via.CONTROL, None, "made-up caller")                 # a script of the person\'s
VERSIONS = "/home/user/.local/share/claude/versions"                         # where each version is a file (made up)


def without(monkeypatch, **changes) -> None:
    """Claude Code with these abilities changed, for every backend built from now on."""
    monkeypatch.setattr(claude, "CAN", replace(claude.CAN, **changes))       # read as the source is built


def ran(rig) -> "list[str]":
    """Everything asked of `claude` but the list, and every line a pane opened."""
    return [name for name, _ in rig.cli.calls if name != "list_raw"] + [pty.opened.argv[1] for pty in rig.ptys]


START = {"folder": HERE, "model": "auto", "effort": "auto"}                  # a start with no choice of one
PAST = {"session_id": "00000000-0000-4000-8000-000000000a09", "folder": HERE}  # a conversation nothing lists


@pytest.mark.parametrize("ability, command, args, caller, words", [
    ("start", "start", START, PAGE_CALLER, "Claude Code does not offer this: start"),
    ("start", "start", START, SCRIPT, "Claude Code does not offer this: start"),
    ("resume", "resume", PAST, PAGE_CALLER, "Claude Code does not offer this: resume"),
    ("resume", "trust", PAST, PAGE_CALLER, "Claude Code does not offer this: resume"),
    ("agent_view", "agent-view", {"folder": HERE}, PAGE_CALLER, "Claude Code does not offer this: agent view"),
    ("account", "account", {}, PAGE_CALLER, "Claude Code does not offer this: account"),
    ("account", "account-login", {}, PAGE_CALLER, "account-login: Claude Code does not offer this: account")])
def test_what_is_not_offered_is_refused_in_words_and_nothing_runs(tmp_path, monkeypatch, ability, command, args, caller,
                                                                  words):
    """Asked before the folder, the list or the pane is touched; never found out from a line that failed."""
    none = () if ability in ("start", "resume") else False                   # nowhere to run one; or simply not there
    without(monkeypatch, **{ability: none}, **({"bring": False} if ability == "resume" else {}))

    async def case():
        rig = Rig(tmp_path, [entry(A)])
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        rig.join()
        answer = await rig.table.call(command, args, caller)
        return answer, ran(rig), [event for event in rig.log.events if event[0] == "command.error"]
    answer, lines, bugs = asyncio.run(case())
    assert (answer["ok"], answer["error"]) == (False, words) and lines == [] and bugs == []  # a refusal, no fault


def test_a_page_is_told_who_there_is_and_each_row_whose_it_is(tmp_path):
    """Two sources: each by name with what it offers; a row of the second one says so, with the acts it can take."""
    async def case():
        rig, _other = both(tmp_path, [entry(A)], there(B), can=replace(ALL, acts=frozenset({"stop"})))
        await read(rig)
        state = rig.hub.state()
        return state["sources"], {row["key"]: (row.get("source"), row["actions"]) for row in state["rows"]}
    sources, rows = asyncio.run(case())
    assert [(one["id"], one["label"], one["can"]) for one in sources] == [
        ("", "Claude Code", ["account", "agent_view", "carry", "delete", "leads", "logout", "pages", "told", "worktree"]), (OTHER, "Made-up CLI", [])]
    assert rows[A] == (None, ["select", "logs", "stop", "restart", "delete", "hide", "rename"])
    assert rows[its(B)] == (OTHER, ["select", "stop", "hide", "rename"])


def test_a_session_open_elsewhere_that_nothing_can_bring_says_only_that(tmp_path):
    """Its card has no way out that is another CLI's (`/bg`), and no control; the command is refused."""
    async def case():
        rig, other = both(tmp_path, [], elsewhere(pid=6161))
        await read(rig)
        rig.join()
        key = drawn(rig)[0]
        await do(rig, "select", session=key, now=True)                       # a click
        await rig.settle()
        return rig.hub.state()["terminal"]["card"], await refused(rig, "bring", session=key), other.lines
    card, words, lines = asyncio.run(case())
    assert (card["kind"], card["lines"], card["control"], card["opens"]) == (
        "elsewhere", ["Its files and diff are shown here."], None, False)
    assert "which cannot be brought here: end it there first" in words and lines == []


@pytest.mark.parametrize("how", [{"now": True}, {"open": True}])
def test_a_click_on_a_lost_session_that_nothing_takes_up_again_only_selects_it(tmp_path, how):
    """The machine was restarted; its CLI resumes nothing. The card says what still works, and the pane never waits."""
    async def case():
        store = await last_run(tmp_path)
        rig, other = both(tmp_path, [], can=replace(ALL, resume=()), record=store)
        await begun(rig)
        rig.join()
        await do(rig, "select", session=its(A), **how)                       # a click, or ↵
        await on_the_clock(rig)
        return rig.hub.view.selected, rig.hub.state()["terminal"]["card"], other.lines, ran(rig)
    selected, card, lines, here = asyncio.run(case())
    assert selected == its(A) and (card["kind"], card["opens"]) == ("asleep", False)
    assert card["lines"] == ["It can be forgotten from the list: hide it, then forget it in the history."]
    assert lines == [] and here == []                                        # no resume, by either


def test_what_was_put_away_comes_back_though_nothing_takes_it_up_again(tmp_path):
    """The history's own way back: its row again, selected, and nothing run."""
    async def case():
        store = await last_run(tmp_path)
        rig, other = both(tmp_path, [], can=replace(ALL, resume=()), record=store)
        await begun(rig)
        rig.join()
        await do(rig, "hide", session=its(A))
        away, entries = drawn(rig), await do(rig, "history")
        await do(rig, "restore", session_id=its(sid(A)))
        await on_the_clock(rig)
        return away, [(row["session_id"], row.get("source")) for row in entries], drawn(rig), rig, other, \
            await history(rig)
    away, entries, back, rig, other, after = asyncio.run(case())
    assert away == [A] and entries == [(its(sid(A)), OTHER)]                 # the entry says whose it was
    assert back == [A, its(A)] and rig.hub.view.selected == its(A) and after == [] and other.lines == []


def test_the_words_of_a_session_name_the_cli_it_runs_on(tmp_path):
    """Which program is behind, and which would misread a name: its own, never Claude Code by habit."""
    async def case():
        rig, other = both(tmp_path, [entry(A, pid=11)], there(B, pid=22))
        whole = other.read_rows

        async def installed():
            """Its list, with the program a start would run now."""
            return replace(await whole(), installed=f"{VERSIONS}/2.1.347")
        other.read_rows = installed
        rig.fs.programs = {11: f"{VERSIONS}/2.1.346", 22: f"{VERSIONS}/2.1.346"}
        rig.cli.installed = f"{VERSIONS}/2.1.347"
        await begun(rig)
        behind = {row["key"]: row["behind"] for row in rig.hub.state()["rows"]}
        return behind, [await refused(rig, "rename", session=key, label="-x") for key in (A, its(B))]
    behind, words = asyncio.run(case())
    assert behind[A] == "runs Claude Code 2.1.346; 2.1.347 is installed"
    assert behind[its(B)] == "runs Made-up CLI 2.1.346; 2.1.347 is installed"
    assert ["Claude Code would read it" in words[0], "Made-up CLI would read it" in words[1]] == [True, True]


def test_an_attach_that_fails_names_the_program_that_could_not_run(tmp_path):
    """The folder of a session is gone, or its program: which one, on the card of each."""
    async def case():
        rig = GoneRig(tmp_path, [entry(A, cwd=GONE)])                        # no terminal opens there
        beside(rig, there(B, cwd=GONE))
        await begun(rig)
        rig.join()
        said = {}
        for key in (A, its(B)):                                              # one of each
            await do(rig, "select", session=key, now=True)
            said[key] = rig.hub.state()["terminal"]["card"]["lines"]
        return said
    said = asyncio.run(case())
    assert said == {A: ["The session's folder is gone, or claude cannot run there."],
                    its(B): ["The session's folder is gone, or made-up cannot run there."]}


def test_a_copy_started_by_the_other_cli_is_told_as_its_own(tmp_path):
    """A wake that gave another conversation: the card names who started it."""
    async def case():
        store = await last_run(tmp_path)
        rig, other = both(tmp_path, [], record=store)
        await begun(rig)
        rig.join()
        run = other.run

        async def copied(line):
            """The resume, then a session of another conversation in its folder."""
            other.rows = (there("000000c1"),)
            return await run(line)
        other.run = copied
        await do(rig, "select", session=its(A), now=True)
        await on_the_clock(rig)
        return rig.hub.state()["terminal"]["card"]
    card = asyncio.run(case())
    assert (card["kind"], card["lines"]) == ("not_woken", [
        "Made-up CLI started a copy: another conversation in this folder; this one was not woken."])
