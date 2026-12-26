"""An account that works with a key of the person's own, though its CLI says that nobody is signed in
(`Accounts.use_unsigned`): `start` with `unsigned` starts on it, and from then on it is not taken for signed out. And
the bar, which says of an added account only what concerns somebody (`usecases/readiness`, `_unused`). On the rig: the
real wiring over the fakes. Would catch: a CLI with a key that can never be started, a word of the person's asked for
again at the next start, one that no sign-in takes back, and a bar that speaks all day of a CLI nobody uses."""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # an account, but for its name

import pytest                                                                # one case an account, or what is wrong

from ade import launcher                                                     # the end
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.commands.table import Caller, Via                          # from a terminal
from tests.usecases.accounts_rig import KEPT, NAME, denied, done, started    # the running app; a page's commands
from tests.usecases.clis_rig import HERE, USUAL, WORK, Clis, app_of, asked, until  # a CLI that a file describes
from tests.usecases.two_rig import A                                         # a session of Claude Code's

STATUS = ("login", "status")                                                 # what says whether anybody is signed in
TERMINAL = Caller(Via.CONTROL, None, "a script")                             # `haides start …`


async def nobody(tmp_path, *sources: AddedSource, **more):
    """A running app with these accounts of `One`, to none of which anybody is signed in; and its computer."""
    clis = Clis(tmp_path)
    clis.lines.prints[STATUS] = (1, "")
    rig = await started(app_of(clis, A, sources=sources, **more))
    await until(lambda: set(rig.backend.sessions.lacking()) == {one.id for one in sources if not one.unsigned},
                "each was asked")
    rig.join()                                                               # the pane
    return clis, rig


def lacks(rig, id: str) -> "str | None":
    """What a page is told that the account lacks."""
    return next(one for one in rig.hub.state()["sources"] if one["id"] == id).get("lacks")


@pytest.mark.parametrize("whose", [USUAL, WORK])
@pytest.mark.parametrize("caller", [None, TERMINAL])
def test_it_starts_anyway_and_is_never_taken_for_signed_out_again(tmp_path, whose, caller):
    """From the page and from a terminal; the account's word is in the file, and the next app start says nothing."""
    async def case():
        clis, rig = await nobody(tmp_path, USUAL, WORK)
        before = lacks(rig, whose.id)
        answer = await asked(rig, *([caller] if caller else []), source=whose.id, unsigned=True)
        now = lacks(rig, whose.id), rig.hub.state()["rows_problem"]
        said = await done(rig, "account", source=whose.id)
        for _ in range(3): await rig.clock.advance(30), await rig.settle()   # whatever asks once more
        later, kept = lacks(rig, whose.id), rig.adapters.added.sources
        await launcher.stop(rig.backend)
        _, again = await nobody(tmp_path / "2", *kept)
        await again.clock.advance(30), await again.settle()
        return before, answer, now, said, later, kept, lacks(again, whose.id)
    (tmp_path / "2").mkdir()
    before, answer, now, said, later, kept, again = asyncio.run(case())
    assert before == "login" and answer["ok"] is True, answer
    assert now == (None, None) and later is None and again is None
    assert (said["state"], said["unsigned"]) == ("out", True)                # its CLI's word, and the person's
    assert [one.id for one in kept if one.unsigned] == [whose.id]            # that account alone


def test_its_own_sign_in_takes_the_word_back(tmp_path):
    """The login opened from the account's menu and left: signed out, as before; its file too."""
    async def case():
        _, rig = await nobody(tmp_path, AddedSource("one", "one", "One", None, unsigned=True))
        first = lacks(rig, "one")
        await done(rig, "account-login", source="one")
        rig.pty.end(1)                                                       # nobody signed in
        await until(lambda: lacks(rig, "one") == "login", "it is judged again")
        return first, rig.adapters.added.sources, await done(rig, "account", source="one")
    first, kept, said = asyncio.run(case())
    assert first is None and kept == (replace(USUAL, label=""),) and "unsigned" not in said


def test_the_cli_the_app_runs_on_and_one_that_never_asks_have_no_such_start(tmp_path):
    """Claude Code, on either account, and a CLI whose file has no line that says who is signed in: refused in words,
    nothing started, nothing kept; a page is told which can."""
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A, sources=(KEPT, USUAL, AddedSource("two", "two", "Two", None))))
        said = [await denied(rig, "start", folder=HERE, unsigned=True, **whose)
                for whose in ({}, {"source": NAME}, {"source": "two"})]
        can = [one["id"] for one in rig.hub.state()["sources"] if "unsigned" in one["can"]]
        return said, can, rig.adapters.added.writes, len(rig.ptys)
    said, can, writes, ptys = asyncio.run(case())
    assert all("unsigned" in one or "signed in" in one for one in said) and len(said) == 3, said
    assert (can, writes, ptys) == (["one"], [], 0)


def test_a_list_that_cannot_be_written_starts_nothing(tmp_path):
    """The word would be lost at the next start: said, and the account is as it was."""
    async def case():
        _, rig = await nobody(tmp_path, USUAL)

        async def full(*_given):
            raise OSError(28, "No space left on device")
        rig.adapters.added.write = full
        return await denied(rig, "start", folder=HERE, source="one", unsigned=True), lacks(rig, "one"), len(rig.ptys)
    said, still, ptys = asyncio.run(case())
    assert "cannot be written" in said and (still, ptys) == ("login", 0)


@pytest.mark.parametrize("gone", [False, True])
def test_the_bar_speaks_of_an_added_account_only_while_the_list_holds_a_session_of_it(tmp_path, gone):
    """Nobody signed in to it, or its program gone: with no session of it the bar is quiet and its own place says it;
    with one the bar says it too, until that one is taken out of the list."""
    async def case():
        clis = Clis(tmp_path)
        rig, seen = await started(app_of(clis, A, sources=(USUAL,))), []
        key = (await asked(rig, source="one", word="state=idle"))["result"]["key"]

        async def look():
            await rig.clock.advance(31), await rig.settle()
            for _ in range(50): await asyncio.sleep(0.001)                   # its program is looked for in a thread
            bar, listed = rig.hub.state()["rows_problem"], (await done(rig, "accounts"))["accounts"][1]["problem"]
            seen.append((bar and bar["message"], listed))
        check = rig.backend.accounts._checks["one"]
        await until(lambda: check._judged_once, "the start's own check ended")  # else that one is waited for
        if gone: (clis.bin / "one").unlink()
        clis.lines.prints[STATUS] = (1, "")                                  # and nobody is signed in
        await check.now()
        await look()
        await done(rig, "hide", session=key)
        await look()
        return seen
    (bar, listed), (quiet, still) = asyncio.run(case())
    assert bar == listed == still and ("not installed" if gone else "not signed in") in bar
    assert quiet is None


def test_a_program_installed_while_the_app_is_open_is_found_when_it_is_asked_for(tmp_path):
    """`accounts` looks along the PATH each time: only a folder that the app's own PATH lacks needs another start."""
    async def case():
        clis = Clis(tmp_path)
        program = clis.bin / "one"
        program.rename(tmp_path / "one")                                     # not installed yet
        rig = await started(app_of(clis, A))
        found = lambda state: next(one["found"] for one in state["addable"] if one["cli"] == "one")
        before = found(await done(rig, "accounts"))
        (tmp_path / "one").rename(program)
        return before, found(await done(rig, "accounts"))
    assert asyncio.run(case()) == (False, True)
