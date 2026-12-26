"""A sign-in, a sign-out or a choice of a sign-in that ends by itself with an error: its screen goes at once and its
CLI's words with it, so the window says who failed and why. Over the fakes; what each CLI prints is made up, in the shape
the real ones have. Would catch: a pane that flashes and is gone, with no word of what went wrong; a word said of one that
its person left; a word that reaches the log. One that ends in order: `test_sign_in_worked.py`."""
import json                                                                  # the log, to be searched
from dataclasses import replace                                              # what a source offers

import pytest                                                                # one case an end

from tests.usecases.accounts_rig import ID, KEPT, done, rig_of, started      # an account of Claude Code's own
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.two_rig import A                                         # a session's short id

NONE_THERE = "┌  Switch account\r\n│\r\n■  No stored credentials found\r\n│\r\n└  Failed\r\n\r\n".encode()
CHOICE = "the choice of a sign-in for Claude Code (work) failed: «No stored credentials found»"


async def running(tmp_path):
    """The app with a second account, which offers every act there is; one page, which has the keys."""
    def script(source) -> None:
        source.source = replace(source.source, can=replace(source.source.can, chooses=True, logout=True, logout_asks=True))
    rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=script))
    rig.page, _ = rig.join()
    rig.terminal.report(rig.page, "input", True)
    return rig


def said(rig) -> tuple:
    """What the window is told of the last one that failed: the how many-th it was, and the words."""
    last = rig.hub.state().get("sign_in")
    return (0, "") if last is None else (last["number"], last["words"])


async def ends(rig, code, printed: bytes = b"") -> None:
    """The pane's program prints this and ends."""
    if printed:
        rig.pty.emit(printed)
    rig.pty.end(code)
    await rig.clock.advance(0.0)                                             # the pane is given back at the next turn
    await rig.settle()


@pytest.mark.parametrize("command, args, words", [
    ("account-login", {"choose": True}, CHOICE), ("account-login", {}, CHOICE.replace("choice of a sign-in", "login")),
    ("account-logout", {}, CHOICE.replace("choice of a sign-in", "sign-out"))], ids=("choice", "login", "sign-out"))
@on_a_loop
async def test_one_that_fails_is_said_with_its_clis_own_words(tmp_path, command, args, words):
    """And stays said once the pane has gone back to the session it stood over; another try is another word."""
    rig = await running(tmp_path)
    await done(rig, "select", session=A, open=True)
    await done(rig, command, source=ID, **args)
    assert said(rig) == (0, "")
    await ends(rig, 1, NONE_THERE)
    assert said(rig) == (1, words) and rig.hub.state()["terminal"]["session"] == A
    await done(rig, command, source=ID, **args)
    await ends(rig, 1, NONE_THERE)
    assert said(rig) == (2, words)                                           # the same words, said again
    assert "credentials" not in json.dumps(rig.log.events, default=str)      # they may name a person


@on_a_loop
async def test_one_that_says_nothing_is_said_too(tmp_path):
    rig = await running(tmp_path)
    await done(rig, "account-login", source=ID)
    await ends(rig, 3)
    assert said(rig) == (1, "the login for Claude Code (work) failed, and its CLI did not say why")


@pytest.mark.parametrize("how", ["ctrl+c", "esc", "a session"])
@on_a_loop
async def test_nothing_is_said_of_one_that_ended_otherwise(tmp_path, how):
    """Its person left it: that has words of its own."""
    rig = await running(tmp_path)
    await done(rig, "account-login", source=ID)
    if how == "ctrl+c": rig.terminal.send_input(rig.page, b"\x03"); await ends(rig, 130, NONE_THERE)
    elif how == "esc": rig.pty.emit(NONE_THERE); await done(rig, "account-cancel")
    else: rig.pty.emit(NONE_THERE); await done(rig, "select", session=A, now=True)
    await rig.settle()
    assert said(rig) == (0, "")
