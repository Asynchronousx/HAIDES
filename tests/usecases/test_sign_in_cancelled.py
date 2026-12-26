"""A CLI's sign-in that the person cancels (`account-cancel`: Esc, or `cancel` over the pane; or a press on a session): the
program is hung up, the pane goes back, and of an account added a moment ago nothing is left. On the rig: the real wiring
over the fakes, and the files of the CLIs as they are shipped. No CLI is run and every sign-in is made up. Would catch: a
login nobody can leave, an account that stays though nobody ever signed in to it, or one that goes though somebody did."""
import asyncio                                                               # the use cases are async
import shutil                                                                # the shipped files, copied
from pathlib import Path                                                     # where they are

import pytest                                                                # one case a row

import ade                                                                   # the package's folder
from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.commands.table import Caller, Via                          # who asks
from tests.fakes.accounts import SIGNED_IN                                   # somebody is signed in
from tests.usecases.accounts_rig import (ID, KEPT, NAME, PLACE, accounts_of, add, denied, done, it, rig_of,
                                         signed_out, started)                # an account of Claude Code's own
from tests.usecases.clis_rig import USUAL, Clis, app_of, until               # CLIs that a file describes
from tests.usecases.two_rig import A, there                                  # a session's short id; a row

NONE = "no sign-in runs in the pane"                         # refused in words
GONE = f"{NAME} was not added: nobody signed in"                             # what is said of an account that goes
STAYS = "the login was cancelled"                                            # and of any other
CLOSED = "{name}'s login is closed: if you signed in there, you stay signed in"  # and of a CLI's whole screen


async def with_new(tmp_path, *here, account=signed_out):
    """A running app, one page; `work` was added a moment ago."""
    rig = await started(rig_of(tmp_path, *here, work=account))
    rig.page, _ = rig.join()
    rig.terminal.report(rig.page, "input", True)                             # the person is at it
    await add(rig)
    return rig


def pane(rig) -> tuple:
    """What the pane shows: its kind, its note, what the note's click does."""
    now = rig.hub.state()["terminal"]
    return now["kind"], now["note"], now["note_click"]


async def cancelled(rig) -> str:
    """`account-cancel` of the page; its words."""
    said = (await done(rig, "account-cancel"))["said"]
    await rig.settle()
    return said


def test_only_the_person_at_the_window_cancels_and_only_while_one_runs(tmp_path):
    """A terminal and a session are refused before anything is touched; with none running, and after its own end, the
    window is told so."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        rig.join()
        idle = await denied(rig, "account-cancel")
        await done(rig, "account-login")
        login = rig.pty
        others = [await rig.table.call("account-cancel", {}, caller) for caller in
                  (Caller(Via.CONTROL, None, "a script"), Caller(Via.CONTROL, "a session", "a session"))]
        runs = not login.closed and pane(rig)[0]
        said, after = await cancelled(rig), pane(rig)[0]
        await done(rig, "account-login"); rig.pty.end(0); await rig.settle()
        return idle, others, runs, said, login.closed, after, await denied(rig, "account-cancel")
    idle, others, runs, said, closed, after, late = asyncio.run(case())
    assert idle == late == NONE and runs == "login"
    assert all(not one["ok"] and "only the person does this" in one["error"] for one in others), others
    assert (said, closed, after) == (STAYS, True, None)


def test_the_pane_goes_back_to_the_session_it_stood_over(tmp_path):
    """By the rule of every view's end; with nothing selected, to the start screen."""
    async def case(chosen):
        rig = await started(rig_of(tmp_path / str(chosen), A))
        rig.join()
        if chosen:
            await done(rig, "select", session=A, now=True); await rig.settle()
        await done(rig, "account-login")
        await cancelled(rig); await rig.clock.advance(0.5); await rig.settle()
        now = rig.hub.state()["terminal"]
        return now["kind"], now["session"], (now["card"] or {}).get("kind")
    for chosen, back in ((True, ("attach", A)), (False, (None, None))):
        (tmp_path / str(chosen)).mkdir()
        got = asyncio.run(case(chosen))
        assert got[:2] == back, got
    assert got[2] == "none"                                                  # the start screen's card


CLIS = {"codex": "Codex", "opencode": "OpenCode", "agy": "Antigravity", "pi": "Pi",
        "dcode": "Deep Agents Code"}                                          # as each is shipped


@pytest.mark.parametrize("cli", ["", *CLIS])
def test_esc_is_the_windows_at_every_sign_in_but_a_whole_program(tmp_path, cli):
    """The six CLIs' own files, two of which sign in inside their whole program: what the note says, what it lets the page do, and `account-cancel` ends each."""
    async def case():
        clis = Clis(tmp_path)
        for name in CLIS:
            shutil.copy(Path(ade.__file__).parent / "clis" / f"{name}.toml", clis.shipped)
            (clis.bin / name).write_text("", encoding="utf-8"); (clis.bin / name).chmod(0o700)
        rig = await started(app_of(clis, A, sources=tuple(AddedSource(name, name, "", None, number=1) for name in CLIS)))
        rig.join()
        await done(rig, "account-login", source=cli)
        shown, login = pane(rig), rig.pty
        said = await cancelled(rig)
        return shown, login.closed, login.fed, said, [one["source"] for one in await accounts_of(rig)]
    shown, closed, typed, said, left = asyncio.run(case())
    name = CLIS.get(cli, "Claude Code")
    own = ("login", f"{name} login · esc is {name}'s here · cancel", "leave")
    assert shown == (own if cli in ("pi", "dcode") else ("login", f"{name} login · esc cancel", "cancel"))
    kept = CLOSED.format(name=name) if cli in ("pi", "dcode") else STAYS     # inside it somebody may have signed in
    assert closed and typed == [] and said == kept and left == ["", *CLIS]   # an old account stays


def cut(rig, by: str) -> None:
    """A key typed that ends the sign-in's program, then what the widget answers it, then its end."""
    for data in (b"\x03" if by == "ctrl+c" else b"\x04", b"\x1b[?1;2c"): rig.terminal.send_input(rig.page, data)
    rig.pty.end(130)


@pytest.mark.parametrize("by", ["esc", "a session", "ctrl+c", "ctrl+d"])
def test_a_new_account_whose_first_sign_in_is_cancelled_goes_away(tmp_path, by):
    """Out of the list and of the file; its folder is where it was made. By a press on a session as well, and where Ctrl+C or Ctrl+D
    ended its program, whose last screen was still asking the widget something."""
    async def case():
        rig = await with_new(tmp_path, A)
        kept = rig.adapters.added.sources
        await done(rig, "account-login", source=NAME)
        if by == "esc":
            said = await cancelled(rig)
        else:
            said = await done(rig, "select", session=A, now=True) and None if by == "a session" else cut(rig, by)
            await until(lambda: rig.adapters.added.sources == (), "it left")
        return rig, kept, said
    rig, kept, said = asyncio.run(case())
    assert [one.id for one in kept] == [ID] and rig.adapters.added.sources == ()
    assert [one["id"] for one in rig.hub.state()["sources"]] == [""] and PLACE in rig.adapters.added.folders
    assert said == (GONE if by == "esc" else None)


def somebody(rig) -> None:
    """The login worked just before it was cancelled."""
    it(rig).signed_in = SIGNED_IN


def used(rig) -> None:
    """A session of it was started outside the app."""
    it(rig).rows = (there("0000000b"),)


@pytest.mark.parametrize("what", ["signed in just now", "has a session", "tried before", "signed out since",
                                  "cannot be written"])
def test_an_account_that_is_something_stays(tmp_path, what):
    """Whoever is signed in, whatever it lists, a second try, an account of another day."""
    async def case():
        old = what == "signed out since"
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,) if old else (), work=signed_out))
        rig.join()
        if not old: await add(rig)
        if what == "has a session": used(rig); await rig.sessions.poll_once(f"{ID}/"); await rig.settle()
        if what == "tried before":
            await done(rig, "account-login", source=NAME); rig.pty.end(1); await rig.settle()
        await done(rig, "account-login", source=NAME)
        if what == "signed in just now": somebody(rig)
        if what == "cannot be written": rig.adapters.added.unwritable = "No space left on device"
        return await cancelled(rig), [one["source"] for one in await accounts_of(rig)]
    assert asyncio.run(case()) == (STAYS, ["", ID])


def test_a_word_typed_after_ctrl_c_is_no_end_by_hand(tmp_path):
    """The sign-in went on, was answered, and failed by itself: the account stays."""
    async def case():
        rig = await with_new(tmp_path)
        await done(rig, "account-login", source=NAME)
        for data in (b"\x03", b"a code"): rig.terminal.send_input(rig.page, data)
        rig.pty.end(1); await rig.settle()
        return [one["source"] for one in await accounts_of(rig)]
    assert asyncio.run(case()) == ["", ID]


@pytest.mark.parametrize("code", [0, 1])
def test_a_first_sign_in_that_ends_by_itself_keeps_the_account(tmp_path, code):
    """Done or failed: it is there, and says itself whether anybody is signed in."""
    async def case():
        rig = await with_new(tmp_path)
        await done(rig, "account-login", source=NAME)
        rig.pty.end(code); await rig.settle()
        return [one["source"] for one in await accounts_of(rig)]
    assert asyncio.run(case()) == ["", ID]


def test_another_try_of_the_same_sign_in_and_a_window_that_closes_take_nothing_away(tmp_path):
    """Pressed again while it runs; the last page gone. The account is new still: the next cancel takes it."""
    async def case():
        rig = await started(rig_of(tmp_path, work=signed_out))
        page, _ = rig.join()
        await add(rig)
        before = len(rig.ptys)
        await done(rig, "account-login", source=NAME); await done(rig, "account-login", source=NAME)
        await rig.settle()
        twice = len(rig.ptys) - before, len(rig.adapters.added.sources), rig.terminal.kind
        await rig.terminal.leave(page)
        await rig.settle()
        closed = rig.terminal.kind, len(rig.adapters.added.sources)
        rig.join(); await done(rig, "account-login", source=NAME)
        return twice, closed, await cancelled(rig)
    assert asyncio.run(case()) == ((2, 1, PtyKind.LOGIN), (None, 1), GONE)


def test_a_sign_out_that_asks_is_cancelled_and_takes_no_account(tmp_path):
    """OpenCode's own asks which login to end; the pane says how to leave it."""
    async def case():
        clis = Clis(tmp_path)
        clis.file("one").write_text(clis.file("one").read_text() + 'logout = ["logout"]\nlogout_asks = true\n')
        rig = await started(app_of(clis, A, sources=(USUAL,)))
        rig.join()
        await done(rig, "account-logout", source="one")
        return pane(rig), await cancelled(rig), len(rig.adapters.added.sources)
    assert asyncio.run(case()) == (("login", "One sign-out · esc cancel", "cancel"), "the sign-out was cancelled", 1)


def test_an_account_of_a_cli_that_says_nothing_of_its_sign_in(tmp_path):
    """No line tells who is signed in. A new folder and a login cut short: nobody can be, it goes. Where the sign-in is
    the CLI's whole screen somebody may have signed in inside it: it stays."""
    async def case(login):
        root = tmp_path / str(len(login)); root.mkdir()
        clis = Clis(root)
        text = clis.file("one").read_text().replace('status = ["login", "status"]\n', "")
        clis.file("one").write_text(text.replace('login = ["login"]', f"login = {login}"))
        rig = await started(app_of(clis, A))
        rig.join()
        await done(rig, "account-add", name="work", cli="one", folder="/home/user/one-work")
        await done(rig, "account-login", source="work")
        return pane(rig)[2], await cancelled(rig), len(rig.adapters.added.sources)
    assert asyncio.run(case('["login"]')) == ("cancel", GONE, 0)
    assert asyncio.run(case("[]")) == ("leave", CLOSED.format(name="One (work)"), 1)
