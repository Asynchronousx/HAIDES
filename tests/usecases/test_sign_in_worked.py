"""A sign-in, a sign-out or a choice of a sign-in that ends in order: its CLI is asked who is signed in, and the window says
what is true of it. The owner on 26 December: «When we sign in into an account, we have ZERO feedback; for an operation
done once and this fragile, this is literally a bad ux behaviour». Over the fakes. Would catch: a sign-in that worked with
no word of it; «signed in» where the CLI says that nobody is, or cannot say; an address in what is said, or in the log; a
CLI's whole screen, left after somebody signed in there, that is said to be cancelled."""
import json                                                                  # the log, to be searched

import pytest                                                                # one case an answer

from ade.model.account import IN, OUT, UNKNOWN, AccountView                  # what a CLI can say
from ade.model.command_line import CommandLine                               # a program alone: its whole screen
from ade.model.source import full_key                                        # an account's rows
from tests.usecases.accounts_rig import ID, done                             # an account of Claude Code's own
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.test_sign_in_failed import ends, running                 # the app with that account; its line's end

WHO = "a.person@example.org"                                                 # said to nobody
WHOSE = "Claude Code (work)"                                                 # as the window calls it
LOGIN, OUTS, CHOICE = ("account-login", {}), ("account-logout", {}), ("account-login", {"choose": True})
CLOSED = f"{WHOSE}'s login is closed: if you signed in there, you stay signed in"


def account(rig):
    """The account's fake source, whose answer a test sets."""
    return rig.backend.sources.of(full_key(ID, ""))


def told(rig) -> dict:
    """What the window was told last, but for its number."""
    last = rig.hub.state().get("sign_in") or {}
    return {key: value for key, value in last.items() if key != "number"}


@pytest.mark.parametrize("act, state, words, tone", [
    (LOGIN, IN, f"signed in to {WHOSE}", "done"),
    (LOGIN, UNKNOWN, f"the login for {WHOSE} is done", "done"),
    (LOGIN, OUT, f"the login for {WHOSE} ended, and nobody is signed in", None),
    (OUTS, OUT, f"signed out of {WHOSE}", "done"),
    (OUTS, UNKNOWN, f"the sign-out for {WHOSE} is done", "done"),
    (OUTS, IN, f"the sign-out for {WHOSE} ended, and somebody is still signed in", None),
    (CHOICE, UNKNOWN, f"the choice of a sign-in for {WHOSE} is done", "done")])
@on_a_loop
async def test_one_that_ends_in_order_is_said_as_its_cli_says_it(tmp_path, act, state, words, tone):
    """In green only where nothing speaks against it; a second one is said as well, though its words are the same."""
    rig = await running(tmp_path)
    account(rig).signed_in = AccountView(state, WHO if state == IN else None, None, None)
    for number in (1, 2):
        await done(rig, act[0], source=ID, **act[1])
        assert (rig.hub.state().get("sign_in") or {"number": 0})["number"] == number - 1
        await ends(rig, 0, b"made-up words of the CLI")
        assert told(rig) == {"words": words, **({"tone": tone} if tone else {})}
        assert rig.hub.state()["sign_in"]["number"] == number
    assert WHO not in json.dumps([rig.hub.state(), rig.log.events], default=str)  # the address is the page's to ask for


@pytest.mark.parametrize("how", ["quit", "cancel"])
@on_a_loop
async def test_a_clis_whole_screen_that_was_left_is_not_said_to_be_cancelled(tmp_path, how):
    """Pi's: somebody may have signed in there, and nobody can say so."""
    rig = await running(tmp_path)
    one = account(rig)
    one.signed_in, one.login_line = AccountView(UNKNOWN, None, None, None), lambda: CommandLine(("made-up",), str(tmp_path))
    await done(rig, "account-login", source=ID)
    if how == "quit":
        await ends(rig, 0)
        assert told(rig) == {"words": CLOSED, "tone": "news"}
    else:
        answer = await done(rig, "account-cancel")
        assert (answer or {}).get("said", answer) == CLOSED and told(rig) == {}
