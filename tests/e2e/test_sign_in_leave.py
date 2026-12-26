"""The way out of a CLI's sign-in that runs in the pane (`js/login_leave`, `js/pane_note`), in headless Chrome at 1440×900
on the fake app. Every sign-in is `cat -v`: a key that reaches it is drawn.

L1. Over a session: the line over the pane says `Claude Code login · esc cancel`, its last words a control that looks as
    New session's own. Esc in the terminal: one command, the session is attached again, the keys are its, the message
    line says that the login was cancelled, and no Esc reached the login.
L2. With the keys in the list, Esc closes what is open there first (the filter's line), then ends the sign-in. `esc
    cancel` pressed by the pointer ends it too.
L3. Pi: `Pi login · esc is Pi's here · cancel`; Esc reaches it and it runs on; the pressed `cancel` leaves.
L4. An account added a moment ago goes with its first sign-in, by Esc, by a press on a session and by Ctrl+C: one line says so.
L5. A start that waits for a sign-in does not start once it is cancelled, though somebody is signed in a moment later.
L6. One that ends by itself with an error is gone before it can be read: the message line says whose it was and why, in
    its CLI's words, until the next key; the session is back, with the keys. Tried again it is said again, and a page
    that comes later says nothing of it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sign_in_leave.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # a key held
from tests.e2e.new_session_page import NEW, holds, press_box, press_line, record, sent  # New session as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a rest
from tests.e2e.sessions_menu_page import to_list                             # the keys to the list
from tests.e2e.test_account_menu import IN_TERM, LOGIN, PANE_NOTE, press     # the pane's probes; a real press
from tests.e2e.test_pane_views import attached_to                            # a session in the pane
from tests.e2e.test_window import click_row, until                           # a real press on a row; a condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE = ("whole", "tests.fakes.clis.sign_ins")                               # three CLIs
ROW, AGY = "0000000a", "agy"                                                 # a session of Claude Code's; one signed out
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
OUT = ".term-note .act"                                                      # the way out, over the pane
IDS = "window.__ade.state().sources.map((one) => one.id)"                    # the accounts there are
FILTER = "document.querySelector('#sessions .filter-field').getClientRects().length > 0"  # its line
LOOK = """((sel) => { const e = document.querySelector(sel), s = getComputedStyle(e), r = e.getBoundingClientRect();
  return { text: e.textContent, role: e.getAttribute('role'), look: [s.color, s.fontSize, s.fontWeight, s.cursor,
    s.textDecorationLine, s.backgroundColor, s.borderTopWidth], tall: r.height,
    middle: Math.abs((r.top + r.bottom) / 2 - (e.parentElement.getBoundingClientRect().bottom - 9)) < 9 }; })"""


async def signs(person, id: str) -> None:
    """The sign-in of the account `id`, opened as every place of the page opens it."""
    await person.page.eval(f"import('./js/account_login.js').then((m) => m.openLogin({json.dumps(id)}))")
    await until(person.page, f"{LOGIN} && {IN_TERM}", 10.0)                  # it runs, and has the keys


async def over(person) -> dict:
    """L1 to L3."""
    page, seen = person.page, {}
    await unfolded(person, ROW); await until(page, attached_to(ROW), 15.0)
    await to_list(page); await person.key("n"); await until(page, f"!!{NEW}", 5.0)
    seen["new"] = await page.eval(f"{LOOK}('#panel .act.cancel')"); await person.key("Escape")
    await record(page); await signs(person, "")
    seen["note"], seen["way"] = await page.eval(PANE_NOTE), await page.eval(f"{LOOK}('{OUT}')")
    await settle(0.3); await person.shot("sign-in-leave-01")
    await person.key("Escape"); await until(page, f"!{LOGIN} && {SAID}", 10.0)  # L1
    seen["esc"] = [await page.eval(SAID), await until(page, attached_to(ROW), 10.0), await until(page, IN_TERM, 5.0)]
    seen["sent"] = await sent(page, "account-login", "account-cancel")
    await signs(person, "codex"); await to_list(page); await person.key("/")  # L2
    seen["filter"] = await until(page, FILTER, 5.0); await person.key("Escape"); await settle(0.4)
    seen["first"] = [await page.eval(FILTER), await page.eval(LOGIN)]
    await person.key("Escape"); seen["list"] = await until(page, f"!{LOGIN} && {SAID}", 10.0)
    await signs(person, "codex"); await press(person, OUT)
    seen["pressed"] = await until(page, f"!{LOGIN}", 10.0)
    await signs(person, "pi"); seen["pi"] = await page.eval(PANE_NOTE)       # L3
    await person.key("Escape")
    seen["theirs"] = await until(page, "window.__ade.screen().includes('^[') && window.__ade.screen()", 5.0)
    await person.shot("sign-in-leave-02-pi")
    seen["runs"] = await page.eval(LOGIN); await press(person, OUT)
    seen["left"] = await until(page, f"!{LOGIN}", 10.0)
    return seen


def test_a_sign_in_is_left_by_esc_or_by_its_cancel(tmp_path, request):
    """L1 to L3, one run."""
    seen = run_pair(tmp_path, request, SCENE, lambda person, _app: over(person))
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no way out said, one that looks as a word of the note alone, or that a reader is not told of.
    assert seen["note"] == "Claude Code login · esc cancel" and seen["way"]["text"] == "esc cancel", seen["note"]
    assert (seen["way"]["look"], seen["way"]["role"]) == (seen["new"]["look"], "button"), (seen["way"], seen["new"])
    assert seen["way"]["tall"] >= 24, seen["way"]
    # Catches: Esc typed into the login; one that has to be pressed twice, or is sent twice; keys left nowhere.
    assert seen["esc"] == ["the login was cancelled", True, True], seen["esc"]
    assert seen["sent"] == [["account-login", {}], ["account-cancel", {}]], seen["sent"]
    # Catches: Esc that takes the sign-in away under an open line, or does nothing from the list.
    assert seen["filter"] and seen["first"] == [False, True] and seen["list"] and seen["pressed"], seen
    # Catches: Pi's Esc taken from it, or a Pi nobody can leave.
    assert seen["pi"] == "Pi login · esc is Pi's here · cancel" and seen["theirs"] and seen["runs"] and seen["left"], seen


async def gone(person, _app) -> dict:
    """L4."""
    page, seen = person.page, {}
    await unfolded(person, ROW); await until(page, attached_to(ROW), 15.0)
    for by in ("esc", "row", "ctrl+c"):
        assert (await command(page, "account-add", {"name": "mine"}))["ok"]
        await until(page, f"{IDS}.includes('claude@mine')", 5.0); await signs(person, "claude@mine")
        await (person.key("Escape") if by == "esc" else click_row(person, ROW) if by == "row" else person.key("c", CTRL))
        seen[by] = await until(page, f"!{IDS}.includes('claude@mine') && {SAID}.includes('added') && {SAID}", 10.0)
        await settle(0.5); seen[f"{by} later"] = await page.eval(SAID)
    return seen


def test_an_account_nobody_ever_signed_in_to_goes_with_its_first_sign_in(tmp_path, request):
    """L4, one run."""
    seen = run_pair(tmp_path, request, SCENE, gone)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: an account that stays with nothing behind it, or goes without a word.
    assert set(seen.values()) == {"mine was not added: nobody signed in"}, seen


async def waits(person, _app) -> dict:
    """L5."""
    page, seen = person.page, {}
    await unfolded(person, ROW); await record(page)
    await to_list(page); await person.key("n"); await until(page, f"!!{NEW}", 5.0)
    await settle(0.6)                                                        # every answer is there: it opens lists itself
    if (await holds(page, "p.lines.length > 1"))["open"] != "with":
        await press_line(person, "with")
    await press_box(person, "account", f"={AGY}"); await holds(page, "p.go === '↵ sign in'")
    await person.key("Enter"); await until(page, f"{LOGIN} && {IN_TERM}", 10.0)
    await person.key("Escape"); await until(page, f"!{LOGIN}", 10.0); await settle(0.3)
    await page.eval("""import('./js/store.js').then(({ getState, setState }) => { const was = getState();
      setState({ ...was, sources: was.sources.map(({ lacks, ...one }) => one) }); return 1; })""")  # somebody is
    seen["sent"] = await sent(page, "start", "account-login", "account-cancel", wait=1.0)
    return seen


def test_a_start_that_waited_for_a_cancelled_sign_in_does_not_start(tmp_path, request):
    """L5, one run."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.unready_accounts"), waits)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: a session that starts though its person took it back.
    assert [one[0] for one in seen["sent"]] == ["account-login", "account-cancel"], seen


async def fails(person, _app) -> dict:
    """L6."""
    page, seen = person.page, {}
    await unfolded(person, ROW); await until(page, attached_to(ROW), 15.0)
    for one in ("first", "again"):
        await page.eval("import('./js/account_login.js').then((m) => m.openLogin('codex'))")
        await until(page, f"!!{SAID}", 10.0)
        seen[one] = [await page.eval(SAID), await until(page, attached_to(ROW), 10.0), await until(page, IN_TERM, 5.0)]
        await settle(5.5 if one == "first" else 0.3)                         # longer than a message stands
        seen[f"{one} stands"] = await page.eval(SAID); await person.shot(f"sign-in-fails-{one}")
        await person.key("x"); seen[f"{one} goes"] = await until(page, f"!{SAID}", 5.0)
    await page.eval("window.__old = true"); await page.send("Page.reload")
    await until(page, f"!window.__old && !!window.__ade && !!window.__ade.state() && {attached_to(ROW)}", 15.0)
    await settle(0.6)
    seen["later"] = await page.eval(SAID)
    return seen


def test_one_that_fails_says_why(tmp_path, request):
    """L6."""
    seen = run_pair(tmp_path, request, (*SCENE, "tests.fakes.clis.sign_in_fails"), fails)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    said = "the login for Codex failed: «The code has expired»"
    # Catches: a pane that flashes and is gone with no word; words that go while the person is in the browser.
    assert seen["first"] == seen["again"] == [said, True, True], seen
    assert seen["first stands"] == seen["again stands"] == said and seen["first goes"] and seen["again goes"], seen
    assert seen["later"] == "", seen                                         # nothing of another page's
