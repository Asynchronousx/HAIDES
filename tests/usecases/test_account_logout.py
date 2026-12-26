"""Signing an account out (`usecases.account.Account.sign_out`), on the rig: the CLI's own sign-out, run for that
account, and then what the CLI says. Nobody real is signed out: every program here is made up. Would catch: another
account's login ended, an exit code believed, a program's words that name a person shown, a sign-out nobody asked for.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a CLI that asks, or has no such line

import pytest                                                                # one case an end

from ade.model.account import AccountView                                    # who is signed in
from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.source import Check                                           # nothing wrong
from ade.usecases.commands.table import Caller, Via                          # anybody else
from tests.usecases.accounts_rig import ID, KEPT, OUT, accounts_of, denied, done, it, rig_of, started  # the commands
from tests.usecases.two_rig import A, B, there                                 # a session of each account

IN = AccountView("in", "made-up@example.invalid", "claude.ai", None)         # somebody is
NOBODY, NOT_SAID = AccountView("out", None, None, None), AccountView("unknown", None, None, None)


def work(rows=(there(B),), can=None, stays=None, ends=(0, "", "")):
    """An account that somebody is signed in to: its sessions, what it offers, who is there after a sign-out, its end."""
    def script(source) -> None:
        source.rows, source.signed_in, source.outcomes["logout"] = rows, IN, ends
        source.source = replace(source.source, can=replace(source.source.can, **(can or {"logout": True})))
        if stays is not None:                                                # a program that says one thing and is another
            async def account(): return stays
            source.account = account
    return script


def test_the_account_named_is_signed_out_and_its_sessions_stay(tmp_path):
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=work()))
        rows, one = [row.key for row in rig.sessions.rows()], it(rig)
        one.checked = Check(OUT)                                             # what its next check finds
        answer = await done(rig, "account-logout", source="work"); await rig.settle()
        said = (await accounts_of(rig))[1]["problem"]                        # asked again at once
        one.signed_in, one.checked = IN, Check()                             # and signed in again
        rig.backend.accounts.again(ID); await rig.settle()
        return answer, one.lines, rows == [row.key for row in rig.sessions.rows()], said, (await accounts_of(rig))[1], \
            rig.adapters.added.writes
    answer, ran, same, said, after, writes = asyncio.run(case())
    assert answer == {"pane": False, "state": "out"} and same and writes == []
    assert [line.argv[-1] for line in ran] == ["logout"] and said == OUT.line and after["problem"] is None


@pytest.mark.parametrize("ends, stays, says", [
    ((1, "", "made-up@example.invalid cannot"), IN, "`made-up logout` ended with code 1, and somebody is still signed in"),
    ((0, "done", ""), IN, "`made-up logout` ended with code 0, and somebody is still signed in"),
    ((None, "", ""), NOT_SAID, "`made-up logout` did not answer, and whether anybody is signed in is not known")])
def test_its_end_is_not_believed_and_its_words_are_not_shown(tmp_path, ends, stays, says):
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=work(ends=ends, stays=stays)))
        return await denied(rig, "account-logout", source=ID)
    assert asyncio.run(case()) == says


def test_a_code_that_says_it_failed_is_no_fault_when_nobody_is_there(tmp_path):
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=work(ends=(1, "", ""), stays=NOBODY)))
        return await done(rig, "account-logout", source=ID)
    assert asyncio.run(case()) == {"pane": False, "state": "out"}


def test_one_that_asks_is_answered_in_the_pane_and_one_without_the_line_is_refused(tmp_path):
    async def case():
        asks = {"logout": True, "logout_asks": True}
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=work(can=asks)))
        answer, kind = await done(rig, "account-logout", source=ID), rig.terminal.kind
        script = await rig.table.call("account-logout", {"source": ID}, Caller(Via.CONTROL, label="made-up caller"))
        it(rig).source = replace(it(rig).source, can=replace(it(rig).source.can, logout=False))
        return answer, kind, rig.ptys[-1].opened.argv, it(rig).lines, script["ok"], await denied(
            rig, "account-logout", source=ID)
    answer, kind, argv, ran, script, none = asyncio.run(case())
    assert answer == {"pane": True} and kind is PtyKind.LOGIN and tuple(argv)[-1] == "logout"
    assert not ran and script is False                           # the person's only
    assert none == "Claude Code (work) does not offer this: logout"
