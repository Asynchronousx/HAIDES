"""A CLI that somebody does not use here is not reported to them (`usecases/readiness`, `_unused`): with another CLI
added and nothing of Claude Code's in the list, a Claude Code that is missing, old or signed out says nothing in the bar
or in the pane. Would catch: a person with another CLI alone who reads «Claude Code is not installed» for ever; and the
opposite, worse, a Claude Code that breaks under somebody's sessions and says nothing."""
import asyncio                                                               # the use cases are async

import pytest                                                                # each verdict in turn

from ade import launcher                                                     # the start and the stop
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_readiness import (LINES, NONE_CARD, Pushes, card_of, problem_of, scripted,  # the verdicts
                                           versions)                         # how often it was asked
from tests.usecases.two_rig import A, OTHER, beside, there                   # a second CLI that lists a session

SPAN_S = 30.0                                                                # a verdict is read again after it


async def started(rig: Rig) -> Pushes:
    """The backend started as the launcher starts it, everything it asked at once answered; what a page was sent."""
    seen = Pushes(rig.hub)                                                   # from before the first read
    await launcher.start(rig.backend)                                        # the lists, then the check
    await rig.settle()                                                       # both ended
    return seen


def said(rig: Rig) -> tuple:
    """What the bar and the pane of nothing selected say now."""
    state = rig.hub.state()                                                  # as pushed
    return state["rows_problem"], state["terminal"]["card"]                  # both places


@pytest.mark.parametrize("kind", sorted(LINES))
def test_with_another_cli_alone_nothing_is_said_of_the_usual_one_not_even_for_an_instant(tmp_path, kind):
    async def body():
        rig = Rig(tmp_path, [])                                              # nothing of Claude Code's
        scripted(rig, kind)                                                  # missing, old or signed out
        beside(rig, there(A))                                                # the CLI this person works with
        seen = await started(rig)
        assert set(seen.kinds()) == {None}                                   # its list's raw failure neither
        assert said(rig) == (None, NONE_CARD)                                # the usual start card
        before = versions(rig)
        await rig.clock.advance(SPAN_S)                                      # it goes on being read:
        await rig.settle()
        assert versions(rig) == before + 1                                   # installed tomorrow, it is known by itself
        await launcher.stop(rig.backend)
    asyncio.run(body())


def test_adding_another_cli_takes_the_words_away_and_forgetting_it_brings_them_back(tmp_path):
    async def body():
        rig = Rig(tmp_path, [])
        scripted(rig, "claude-absent")
        await started(rig)
        words = (problem_of("claude-absent"), card_of("claude-absent"))      # alone, it concerns whoever opens the app
        assert said(rig) == words
        beside(rig, there(A))                                                # added while the app runs
        await rig.clock.advance(SPAN_S)                                      # some reads later
        await rig.settle()
        assert said(rig) == (None, NONE_CARD)                                # both places at once
        rig.backend.sources.remove(OTHER)                                    # forgotten
        await rig.clock.advance(SPAN_S)
        await rig.settle()
        assert said(rig) == words                                            # as at the first start
        await launcher.stop(rig.backend)
    asyncio.run(body())


@pytest.mark.parametrize("hidden", [False, True])
def test_a_usual_cli_that_breaks_under_somebody_s_sessions_is_said_beside_another_too(tmp_path, hidden):
    """Its list fails, so none of its rows is drawn: the record knows that they belong there. Hidden ones do not."""
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # a session of Claude Code's in the list
        beside(rig, there(A))                                                # and one of another CLI
        await started(rig)
        assert said(rig)[0] is None                                          # all well
        if hidden:                                                           # the person took it out of the list
            await rig.table.call("hide", {"session": A}, PAGE_CALLER)
        scripted(rig, "claude-absent")                                       # gone from the PATH
        await rig.clock.advance(2 * SPAN_S)                                  # its list fails, a check follows
        await rig.settle()
        assert said(rig)[0] == (None if hidden else problem_of("claude-absent"))
        await launcher.stop(rig.backend)
    asyncio.run(body())
