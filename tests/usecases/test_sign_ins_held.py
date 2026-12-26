"""A CLI that keeps several sign-ins by itself, on one account (`[account]` `login_adds` and `choose`): one more is its
own login, the choice among them its own line in the pane. On the rig: the real wiring over the fakes and OpenCode's
file as it is shipped. No CLI is run. Would catch: a choice that opens the login, or is offered of a CLI that has none;
an account that leaves the window with a sign-in that was left; models that stay those of before."""
import asyncio                                                               # the use cases are async
import shutil                                                                # the shipped file, copied
from dataclasses import replace                                              # what a source offers
from pathlib import Path                                                     # where it is

import pytest                                                                # one case an end

import ade                                                                   # the package's folder
from ade.model.source_list import AddedSource                                # an account, as it is kept
from tests.usecases.accounts_rig import ID, KEPT, NAME, accounts_of, add, denied, done, it, rig_of, signed_out, started
from tests.usecases.clis_rig import Clis, app_of                             # CLIs that a file describes
from tests.usecases.two_rig import A                                         # a session's short id

OPENCODE = "opencode"                                                        # the one that has both


async def opencode_in(tmp_path):
    """A running app with OpenCode beside Claude Code, one page."""
    clis = Clis(tmp_path)
    shutil.copy(Path(ade.__file__).parent / "clis" / f"{OPENCODE}.toml", clis.shipped)
    (clis.bin / OPENCODE).write_text("", encoding="utf-8"); (clis.bin / OPENCODE).chmod(0o700)
    rig = await started(app_of(clis, A, sources=(AddedSource(OPENCODE, OPENCODE, "", None, number=1),)))
    rig.join()
    return rig


@pytest.mark.parametrize("args, line, what", [({}, ("auth", "login"), "login"),
                                              ({"choose": True}, ("auth", "switch"), "choice of a sign-in")])
def test_each_opens_its_own_line_and_leaving_it_changes_nothing(tmp_path, args, line, what):
    """The note names what runs; Esc's command ends it with nothing typed, and the account is there as before."""
    async def case():
        rig = await opencode_in(tmp_path)
        await done(rig, "account-login", source=OPENCODE, **args)
        note, pty = rig.hub.state()["terminal"]["note"], rig.pty
        said = (await done(rig, "account-cancel"))["said"]; await rig.settle()
        return tuple(pty.opened.argv)[-2:], note, pty.closed, pty.fed, said, [one["source"] for one in await accounts_of(rig)]
    assert asyncio.run(case()) == (line, f"OpenCode {what} · esc cancel", True, [], f"the {what} was cancelled",
                                   ["", OPENCODE])


def test_the_choice_of_a_cli_that_has_none_is_refused(tmp_path):
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,)))
        before = len(rig.ptys)
        return await denied(rig, "account-login", source=ID, choose=True), len(rig.ptys) - before
    assert asyncio.run(case()) == ("account-login: Claude Code (work) does not offer this: chooses", 0)


def test_an_account_added_a_moment_ago_stays_when_its_cli_keeps_every_sign_in(tmp_path):
    """Its first sign-in left: another account would go (`test_sign_in_cancelled.py`), this one has others perhaps."""
    async def case():
        def script(source) -> None:
            signed_out(source)
            source.source = replace(source.source, can=replace(source.source.can, login_adds=True))
        rig = await started(rig_of(tmp_path, A, work=script))
        rig.join(); await add(rig)
        await done(rig, "account-login", source=NAME)
        said = (await done(rig, "account-cancel"))["said"]; await rig.settle()
        return said, [one["source"] for one in await accounts_of(rig)]
    assert asyncio.run(case()) == ("the login was cancelled", ["", ID])


@pytest.mark.parametrize("by", ["its end", "esc", "a session", "a sign-out"])
def test_its_source_hears_of_it_however_it_ended(tmp_path, by):
    """Once each: what hangs on the sign-in, above all the models, is then asked anew."""
    async def case():
        def script(source) -> None:
            source.source = replace(source.source, can=replace(source.source.can, chooses=True, logout=True))
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=script))
        rig.join()
        if by == "a sign-out":
            await done(rig, "account-logout", source=ID)
            return it(rig).turned
        await done(rig, "account-login", source=ID, choose=True)
        before = it(rig).turned
        if by == "its end": rig.pty.end(0)
        elif by == "esc": await done(rig, "account-cancel")
        else: await done(rig, "select", session=A, now=True)
        await rig.settle()
        return it(rig).turned - before
    assert asyncio.run(case()) == 1
