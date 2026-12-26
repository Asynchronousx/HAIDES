"""The first screen where Claude Code is not found and other coding CLIs are on this computer (`usecases/readiness`,
`model/pane.others_card`): it leads with those, and what is missing is one dim line. On the rig, with real files that
describe two made-up CLIs. Would catch: a person with another CLI alone who is told of an error in one they do not use;
and the opposite, a Claude Code that somebody works with, gone, and said only in passing."""
import asyncio                                                               # the use cases are async

import pytest                                                                # each case in turn

from ade import launcher                                                     # the start and the stop
from ade.model import pane                                                   # the card's own words
from tests.usecases.accounts_rig import done, started                        # a page's commands; the app begun
from tests.usecases.clis_rig import Clis, app_of, until                      # the computer, its CLIs and their files
from tests.usecases.test_readiness import (INSTALL, NONE_CARD, Pushes, card_of, problem_of, scripted)  # the verdicts
from tests.usecases.test_unused_cli import SPAN_S, said                      # a verdict's time; the bar and the pane
from tests.usecases.two_rig import A                                         # a listed session

ONE = {"name": "One", "cli": "one"}                                          # what adds it, as `account-add` takes it


def leads(title: str, words: str, first: str, one: "dict | None") -> dict:
    """The card, written out whole."""
    return {"kind": "others", "title": title, "lines": [first, "It joins with the account it has here."],
            "command": INSTALL, "opens": False,
            "foot": "Claude Code was not found. To install it, run this in a terminal:",
            "control": {"words": words, "armed": words, "add": one}}


ALONE = leads("One is on this computer", "add One", "Add it, and its sessions show here.", ONE)
BOTH = leads("One and Two are on this computer", "add a CLI…", "Add one, and its sessions show here.", None)


async def checked(rig) -> tuple:
    """What the bar and the pane say once the check under way ended: it looks for programs in a worker thread."""
    await until(rig.backend.readiness._task.done, "the check of Claude Code")
    return said(rig)


async def begun(clis: Clis):
    """The app on that computer, started without a Claude Code; what a page was sent."""
    rig = app_of(clis)
    scripted(rig, "claude-absent")
    seen = Pushes(rig.hub)                                                   # from before the first read
    await started(rig)
    await checked(rig)
    return rig, seen


async def later(rig) -> tuple:
    """What the bar and the pane say one check later."""
    await rig.clock.advance(SPAN_S)
    return await checked(rig)


def test_the_first_screen_leads_with_the_clis_there_are(tmp_path):
    """One, then two of them; the bar never says the verdict; one that comes or goes is known at the next check, and
    with none the card is today's."""
    async def case():
        clis = Clis(tmp_path)
        rig, seen = await begun(clis)                                        # both on this computer
        both = said(rig)
        (clis.bin / "two-cli").rename(clis.bin / "two-off")                  # taken off it
        alone, before = await later(rig), seen.kinds()
        (clis.bin / "one").rename(clis.bin / "one-off")                      # and so is the other
        none = await later(rig)
        (clis.bin / "one-off").rename(clis.bin / "one")                      # there again
        again = await later(rig)
        await launcher.stop(rig.backend)
        return both, alone, none, again, before, clis.lines.ran
    both, alone, none, again, before, ran = asyncio.run(case())
    assert (both, alone, again) == ((None, BOTH), (None, ALONE), (None, ALONE))
    assert none == (problem_of("claude-absent"), card_of("claude-absent"))   # nothing to lead with
    assert "claude" not in before and ran == []                              # not even for an instant; no CLI was run


def test_one_press_adds_it_and_forgetting_it_brings_the_screen_back(tmp_path):
    """What the control sends is what `account-add` takes; then the start card, the bar silent, for good."""
    async def case():
        clis = Clis(tmp_path)
        (clis.bin / "two-cli").unlink()
        rig, _ = await begun(clis)
        offer = said(rig)[1]["control"]["add"]
        await done(rig, "account-add", **offer)                              # the press
        await rig.sessions.poll_once()                                       # the next read of the list
        added, still = said(rig), await later(rig)
        await done(rig, "account-forget", source="one")
        await rig.sessions.poll_once()
        forgotten = said(rig)
        await launcher.stop(rig.backend)
        return added, still, forgotten
    assert asyncio.run(case()) == ((None, NONE_CARD), (None, NONE_CARD), (None, ALONE))


@pytest.mark.parametrize("kind, listed", [("claude-absent", (A,)), ("claude-too-old", ()), ("claude-not-logged-in", ())])
def test_somebody_who_uses_claude_code_is_told_of_it_as_before(tmp_path, kind, listed):
    """One of its sessions is in the list as it goes; or it is there, too old or signed out: nobody looks for others."""
    async def case():
        clis = Clis(tmp_path)
        rig = app_of(clis, *listed)
        await started(rig)                                                   # all well
        await rig.settle()
        scripted(rig, kind)                                                  # then this
        await rig.clock.advance(SPAN_S)                                      # its list fails, which asks for a check
        rig.backend.readiness._read_soon()                                   # or the end of a login does
        told, reads = await checked(rig), clis.reads
        await launcher.stop(rig.backend)
        return told, reads
    told, reads = asyncio.run(case())
    assert told == (problem_of(kind), card_of(kind))
    assert (reads > 0) is (kind == "claude-absent")                          # their files are read only where it is missing


def test_three_are_named_in_one_sentence():
    """The names as their makers write them, in the order of the form."""
    there = [{"cli": name.lower(), "label": name} for name in ("Codex", "OpenCode", "Antigravity")]
    absent = card_of("claude-absent")
    verdict = type("Said", (), {"title": absent["title"], "lines": (*absent["lines"], absent["command"])})
    card = pane.others_card(verdict, there)
    assert card["title"] == "Codex, OpenCode and Antigravity are on this computer" and card["control"]["add"] is None
