"""What an account cannot be used without, told wherever the account is named (`Verdict.lacks`, pushed with `sources`), and
what a session of it says meanwhile. On the rig: the real wiring over the fakes. Would catch: an account a person thinks
they can start on; a session that waits for a sign-in and says that it asked a question; a login that went away while the
app runs, which nothing tells; a CLI asked at every read of its list.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a verdict

from ade import launcher                                                     # the start and the stop
from ade.model.source import Check                                           # nothing wrong
from tests.usecases.accounts_rig import add, it, mine, rig_of, signed_out, started  # an account beside the usual one
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_readiness import scripted, versions                 # the fake `claude` of a verdict; its checks
from tests.usecases.test_seen import talk                                    # a conversation, on the disk
from tests.usecases.two_rig import APPROVAL, WORKING, there                  # what other sessions do; one of an account

ASKS, WORKS, STOPPED = "0000000a", "0000000b", "0000000c"                    # three made-up sessions
STOP = {"state": "blocked", "status": "idle"}                                # it stopped, and says no more
SIGN_IN = ("needs a sign-in", True, "needs you: it asks for a sign-in")      # a row's words, their orange, its hint
NEEDS_YOU = ("needs you", True, "needs you: it stopped and waits for you")   # what the list alone says of it
FIRST = "waiting for your first prompt"                                      # and of one that has said nothing yet


async def later(rig: Rig, seconds: float) -> None:
    """So long, read by read: what one read set off has ended before the next one."""
    for _ in range(round(seconds / 2)):                                      # the list is read every 2 s
        await rig.clock.advance(2.0); await rig.settle()                     # a check, or nothing


def lacking(rig: Rig) -> list:
    """What each account lacks, as pushed; None where nothing is said."""
    return [one.get("lacks") for one in rig.hub.state()["sources"]]          # the default one first


def said(rig: Rig, key: str) -> tuple:
    """A pushed row's words, whether they are orange, and the first line of its hint."""
    row = next(row for row in rig.hub.state()["rows"] if row["key"] == key)  # as a page draws it
    return row["words"], row["orange"], row["hint"]                          # what a person reads


@pytest.mark.parametrize("kind, lacks, mended", [
    ("claude-not-logged-in", "login", ("login", True)), ("claude-too-old", None, ("version", "2.1.332 (Claude Code)")),
    ("claude-absent", "program", ("version", "2.1.332 (Claude Code)")),
])
def test_what_an_account_lacks_is_told_with_its_name_until_it_is_there(tmp_path, kind, lacks, mended):
    """One that is only old says nothing here: sessions start on it."""
    async def case():
        rig = Rig(tmp_path, [entry(ASKS)])                                   # Claude Code alone
        scripted(rig, kind)
        before = lacking(rig)                                                # nothing is known yet
        await launcher.start(rig.backend); await rig.settle()                # its check ran
        during = lacking(rig)
        rig.cli.outcomes[mended[0]], rig.cli.list_error = mended[1], None    # the person did what the card says
        await rig.clock.advance(30.0); await rig.settle()                    # the next check
        after = lacking(rig)
        await launcher.stop(rig.backend)
        return before, during, after
    assert asyncio.run(case()) == ([None], [lacks], [None])


def test_a_session_of_an_account_without_a_login_says_that_one_is_missing(tmp_path):
    """The CLI says of it only that it stopped. One at work, and one that says itself what it waits for, are as they
    were; and all of it goes with the sign-in."""
    async def case():
        rows = [entry(ASKS, **APPROVAL), entry(WORKS, **WORKING), entry(STOPPED, **STOP)]
        rig = Rig(tmp_path, rows)
        talk(rig, STOPPED)                                                   # it was given a prompt, and said something
        scripted(rig, "claude-not-logged-in")
        await launcher.start(rig.backend); await rig.settle()
        await later(rig, 4)                                                  # the next reads of the list
        during = [said(rig, key)[0] for key in (ASKS, WORKS)] + [said(rig, STOPPED)]
        rig.cli.outcomes["login"] = True                                     # signed in, in a terminal
        await later(rig, 34)                                                 # the next check, then the list again
        after = said(rig, STOPPED)
        await launcher.stop(rig.backend)
        return during, after
    assert asyncio.run(case()) == (["needs approval", "working", SIGN_IN], NEEDS_YOU)


def test_an_account_beside_another_says_its_own(tmp_path):
    """Each by its own check: the usual account's sessions say nothing of the other one's login."""
    async def case():
        rig = await started(rig_of(tmp_path, ASKS, work=signed_out))
        rig.cli.entries = [entry(ASKS, **STOP)]                              # the usual one's
        talk(rig, ASKS)
        await add(rig)
        it(rig).rows = (there(ASKS, **STOP),)                                # one of it, stopped as well
        await later(rig, 4)
        during = lacking(rig), said(rig, ASKS), said(rig, mine(ASKS))
        it(rig).checked = Check()                                            # somebody signed in to it
        await later(rig, 34)
        return during, (lacking(rig), said(rig, mine(ASKS)))
    assert asyncio.run(case()) == (([None, "login"], NEEDS_YOU, SIGN_IN), ([None, None], (FIRST, False, FIRST)))


def test_a_login_that_went_away_is_asked_about_once_a_session_stops(tmp_path):
    """The one sign of it is a session that stops and does not say why. The ones that stood there at the start were asked
    about then; one that asks for an approval says itself what it waits for."""
    # Catches: `claude auth status` run at every read while a session waits for its person; a sign-in that is said
    # to be missing only after the next start.
    async def case():
        rig = Rig(tmp_path, [entry(ASKS, **STOP), entry(WORKS, **WORKING), entry(STOPPED, **WORKING)])
        await launcher.start(rig.backend); await rig.settle()
        asked = [versions(rig)]                                              # the start's
        await later(rig, 60)                                                 # one stands, two work
        asked.append(versions(rig))
        rig.cli.entries = [entry(ASKS, **STOP), entry(WORKS, **APPROVAL), entry(STOPPED, **WORKING)]
        await later(rig, 4)                                                  # one asks, and says what
        asked.append(versions(rig))
        rig.cli.outcomes["login"] = False                                    # the login goes; nobody is told
        rig.cli.entries = [entry(ASKS, **STOP), entry(WORKS, **APPROVAL), entry(STOPPED, **STOP)]
        await later(rig, 4)                                                  # one stops: asked, and answered
        asked.append(versions(rig))
        told = lacking(rig), said(rig, STOPPED)
        await launcher.stop(rig.backend)
        return asked, told
    asked, told = asyncio.run(case())
    assert asked == [1, 1, 1, 2] and told == (["login"], SIGN_IN)


def test_one_that_goes_on_and_stops_again_asks_again_but_never_twice_in_the_span(tmp_path):
    """While the login is there, a session that stops asks one check, and the next stop asks one after the span."""
    async def case():
        rig = Rig(tmp_path, [entry(ASKS, **WORKING), entry(WORKS, **WORKING)])
        await launcher.start(rig.backend); await rig.settle()
        await later(rig, 40)
        asked = []
        for first, second, wait in ((STOP, WORKING, 4), (WORKING, STOP, 4), (WORKING, STOP, 30), (WORKING, STOP, 60),
                                    (WORKING, WORKING, 4), (STOP, WORKING, 4)):
            rig.cli.entries = [entry(ASKS, **first), entry(WORKS, **second)]
            await later(rig, wait)
            asked.append(versions(rig))
        await launcher.stop(rig.backend)
        return asked
    assert asyncio.run(case()) == [2, 2, 3, 3, 3, 4]                         # the start's was the first
