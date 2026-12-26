"""What a source says of itself (its check, its account, its login, a start's choices) reaches the window under its own
names, whichever CLI is behind it. Would catch: «Claude Code» said of another CLI, a login run with another account's
variables, a verdict's card left on the screen once the CLI is fine again, a model of another CLI on a start's line.

The use cases stand over a source with no CLI behind it (`tests/fakes/source`); the wiring is `launcher.build`'s, with
that source in Claude Code's place.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a refusal

from ade import launcher                                                     # the start and the stop
from ade.model.account import IN, AccountView                                # who is signed in
from ade.model.driving import PtyKind                                        # the login's own kind
from ade.model.source import DEFAULT, LINE, PANE, UNREADABLE, UNTESTED, Capabilities, Check, Verdict  # a source's words
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.fakes.source import HOME, FakeSource                              # the source under it
from tests.usecases.rig import Rig                                           # the real wiring over the fakes

OWN = {"MADE_UP_HOME": "/second"}                                            # the source's variables
CAN = Capabilities(LINE, start=(PANE,), account=True, models=("small", "large"))  # two models, no effort to choose
GONE = Verdict("made-up-gone", "the made-up CLI is gone. To install it: made-up install", "Gone",
               ("It is not here.", "made-up install"))                       # its own words, of a kind of its own
OLD = Verdict("made-up-old", "the made-up CLI is old", "Old", ("made-up update",))  # another kind
CARD = {"title": "Gone", "lines": ["It is not here."], "command": "made-up install", "opens": False,
        "control": None}                                                     # its last line apart: what to run


def over(tmp_path, monkeypatch, check: Check = Check()) -> "tuple[Rig, FakeSource]":
    """The backend built over the made-up source alone, in the default's place."""
    source = FakeSource(DEFAULT, CAN, env=OWN)                               # its rows would keep their keys
    source.checked = check                                                   # what its check answers
    monkeypatch.setattr(launcher, "built", lambda *_adapters: {DEFAULT: source})  # the one source there is
    return Rig(tmp_path), source


def shown(rig) -> tuple:
    """What the window says of the CLI: the bar's problem and the pane's card."""
    state = rig.hub.state()                                                  # as a page gets it
    return state["rows_problem"], state["terminal"]["card"]


def test_a_verdict_is_said_in_the_sources_own_words_and_goes_with_it(tmp_path, monkeypatch):
    """Gone at the start, old at the next check, fine at the third: the bar, the card and the log each time."""
    async def case():
        rig, source = over(tmp_path, monkeypatch, Check(GONE))               # not installed
        await launcher.start(rig.backend)                                    # the start's check
        await rig.settle()                                                   # it ran
        seen = [shown(rig)]                                                  # what the window says first
        for check in (Check(OLD, "0.1.0"), Check(None, "2.0.0")):            # updated once, then again
            source.checked = check                                           # what the next one answers
            await rig.clock.advance(30.0)                                    # while a verdict stands: one a span
            await rig.settle()                                               # it ran
            seen.append(shown(rig))                                          # what the window says now
        await launcher.stop(rig.backend)                                     # ended
        return seen, [e for e in rig.log.events if e[0].startswith("made-up.")]
    seen, said = asyncio.run(case())
    assert seen[0] == ({"kind": "made-up", "message": GONE.line, "raw": None}, {"kind": "made-up-gone", **CARD})
    assert (seen[1][0]["message"], seen[1][1]["kind"]) == (OLD.line, "made-up-old")  # one card in the other's place
    assert seen[2][0] is None and seen[2][1]["kind"] == "none"               # the words went by themselves
    assert said == [("made-up.verdict", {"state": "made-up-gone"}), ("made-up.verdict", {"state": "made-up-old"}),
                    ("made-up.verdict", {"state": "none"})]                  # its kinds, never a word of the CLI's


@pytest.mark.parametrize("check, said", [(Check(None, None, UNREADABLE), {"outcome": "unreadable"}),
                                         (Check(None, "9.9.9", UNTESTED), {"version": "9.9.9", "outcome": "untested"}),
                                         (Check(None, "2.0.0"), None)])
def test_a_version_is_said_once_in_the_log_and_nothing_in_the_window(tmp_path, monkeypatch, check, said):
    """A check that answered nothing first: the first one that printed a version is the one that counts."""
    async def case():
        rig, source = over(tmp_path, monkeypatch, Check())                   # it did not answer
        await launcher.start(rig.backend)                                    # the start's check
        await rig.settle()                                                   # it ran
        for answer in (check, Check(None, "8.8.8", UNTESTED)):               # the version; another later
            source.checked = answer                                          # what the next one answers
            rig.backend.readiness.view_ended(PtyKind.LOGIN)                  # a check asked at once
            await rig.settle()                                               # it ran
        window = shown(rig)                                                  # before it ends
        await launcher.stop(rig.backend)                                     # ended
        return window, [e for e in rig.log.events if e[0].startswith("made-up.")]
    (problem, card), events = asyncio.run(case())
    assert problem is None and card["kind"] == "none"                        # nothing in the window
    assert events == ([] if said is None else [("made-up.version", said)])   # once, or nothing to say


def test_the_account_and_its_login_are_the_sources(tmp_path, monkeypatch):
    """The menu's row and the login in the pane: its label, its own line, in its folder, with its variables."""
    async def case():
        rig, source = over(tmp_path, monkeypatch)                            # nothing wrong
        source.signed_in = AccountView(IN, "made-up@example.org", "key", None)  # an address of no one
        rig.settings.load()                                                  # the dark palette
        rig.join()                                                           # a page shows the pane
        row = await rig.table.call("account", {}, PAGE_CALLER)               # the menu's row
        opened = await rig.table.call("account-login", {}, PAGE_CALLER)      # its button
        return rig, row, opened
    rig, row, opened = asyncio.run(case())
    assert row["result"] == {"state": "in", "who": "made-up@example.org", "method": None, "expires": None, "plan": None,
                             "shown": "made-up@example.org"}                 # its facts, no word of the CLI's own, the word drawn
    assert opened["ok"] is True and rig.terminal.kind is PtyKind.LOGIN       # in the pane, of its own kind
    assert (rig.pty.opened.argv, rig.pty.opened.cwd, rig.pty.opened.env) == (("made-up", "login"), HOME, OWN)
    assert rig.hub.state()["terminal"]["note"] == "Made-up CLI login · esc cancel"  # which CLI asks


def test_a_start_offers_the_sources_models_and_runs_with_one_of_them(tmp_path, monkeypatch):
    """The lists pushed to the panel, a last choice made for Claude Code, and a choice of its own."""
    async def case():
        rig, source = over(tmp_path, monkeypatch)                            # two models, no effort
        rig.store.settings = {"last_model": "opus", "last_effort": "high"}   # chosen for another CLI
        rig.settings.load()                                                  # read and pushed
        built, line = [], source.start_line                                  # what a start was asked for
        source.start_line = lambda start: (built.append(start), line(start))[1]  # recorded, then built
        source.outcomes["run"] = (1, "", "made-up refusal")                  # no session to wait for
        for model in (None, "large"):                                        # nothing chosen; one of its own
            await rig.lifecycle.start_for_caller("/home/user/project-1", None, False, "made-up-caller", model)
        return rig.hub.state()["settings"], built
    settings, built = asyncio.run(case())
    assert (settings["models"], settings["efforts"]) == (["small", "large"], [])  # what the panel draws
    assert [(start.model, start.effort) for start in built] == [(None, None), ("large", None)]  # never `opus`
