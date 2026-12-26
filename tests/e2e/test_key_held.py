"""A key held down is one press, and what is typed on when its field went away by itself goes nowhere (`js/key_lands`),
in headless Chrome on the fake app. A key is held as a desktop holds it: pressed once, its first repeat half a second
later, then thirty a second.

H1. An act that asks for a second press has only its first by it: `d` in the list (the session would leave it, then the
    next one), ↵ on «sign out» and on «forget» in the accounts box, ↵ on another account for a session at work.
H2. It goes on where it types (New session's prompt, the session) and where it moves (↓ in the list).
H3. A name is being typed in a row and its session leaves the list by somebody else's hand: the rest of the word hides,
    stops and opens nothing. After a rest a key acts again.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_key_held.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, opened, own_view                    # the box under the person icon
from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_change_account import GUIDE, ROWS, SCENES, front         # a CLI with two accounts
from tests.e2e.test_edit_mode import SENT, TAKE                              # the commands that the page sends
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import NEW                                     # a row of its scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LISTED = "window.__ade.state().rows.map((r) => r.key)"                       # the list, row by row
PROMPT = "(document.querySelector('#panel .first-prompt') || {}).value"      # New session's
PANEL = "document.getElementById('panel').hidden ? '' : document.getElementById('pane').dataset.panel"
ACTS = ("hide", "stop", "restart", "pin", "account-forget", "account-logout", "carry")  # what a second press does


async def held(person, key: str, code: str, number: int, seconds: float, text: "str | None" = None) -> None:
    """One key held down for so long."""
    page = await person.front()
    base = {"key": key, "code": code, "windowsVirtualKeyCode": number, **({"text": text} if text else {})}
    await page.send("Input.dispatchKeyEvent", {"type": "keyDown", **base})
    await settle(0.5)                                                        # the desktop's wait
    for _ in range(int((seconds - 0.5) / 0.033)):                            # its rate
        await page.send("Input.dispatchKeyEvent", {"type": "keyDown", "autoRepeat": True, **base})
        await settle(0.033)
    await page.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": number})


async def acts(page) -> list:
    """What a second press would have done, of all that was sent since the last look."""
    return [name for name, _ in await page.eval(TAKE) if name in ACTS]


async def in_the_list(person, _app) -> dict:
    """`d` and ↓ held in the list, a letter in New session's prompt and in the session; then a row that leaves."""
    page, seen = person.page, {}
    await unfolded(person, NEW); await page.eval(SENT); await to_list(page)
    listed = await page.eval(LISTED); await page.eval(TAKE)
    await held(person, "d", "KeyD", 68, 1.6, "d"); await settle(0.5)
    seen["d"] = [await acts(page), await page.eval(LISTED) == listed]
    first = await page.eval("window.__ade.state().view.selected")
    await held(person, "ArrowDown", "ArrowDown", 40, 1.0); await settle(0.5)
    at = await page.eval("window.__ade.state().view.selected")
    seen["down"] = listed.index(at) - listed.index(first)                    # rows further
    await person.key("n"); await until(page, f"{PROMPT} === ''", 5.0)
    await held(person, "a", "KeyA", 65, 1.0, "a"); seen["prompt"] = len(await page.eval(PROMPT))
    await person.key("Escape"); await until(page, f"({PANEL}) === ''")

    row = await page.eval("window.__ade.state().view.selected")              # its name typed anew
    await double_press_on(person, f'#sessions .row[data-key="{row}"] .name')
    await until(page, "!!document.querySelector('#sessions .rename-field')", 5.0); await settle(0.3)
    await person.type("pay"); await command(page, "hide", {"session": row})  # another window's, a script's
    await until(page, "!document.querySelector('#sessions .rename-field')", 5.0); await page.eval(TAKE)
    for letter in "slips":                                                   # the rest of the word
        await person.type(letter); await settle(0.08)
    await settle(0.4); seen["typed on"] = [await acts(page), await page.eval(PANEL)]
    await settle(1.0); await person.type("h"); await settle(0.5)             # the hands have rested
    seen["after a rest"] = await page.eval(PANEL)
    return seen


def test_a_held_key_is_one_press(tmp_path, request):
    """In the list, in a field, and once a field is gone."""
    seen = run_pair(tmp_path, request, ("waits",), in_the_list)
    # Catches: sessions that leave the list one after the other by one `d`.
    assert seen["d"] == [[], True], seen
    # Catches: a held arrow that moves once, a held letter that is typed once.
    assert seen["down"] >= 2 and seen["prompt"] >= 5, seen
    # Catches: `s` of a name that stops the session behind it.
    assert seen["typed on"] == [[], ""] and seen["after a rest"] == "history", seen


async def in_the_box(person, _app) -> dict:
    """↵ held on the two acts of a signed in account that ask twice."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.eval(SENT)
    await opened(person, "row Codex"); await own_view(person, "Codex", "head unknown")
    for words in ("sign out", "forget"):
        for _ in range(12):                                                  # down to it
            if words in str((await page.eval(BOX))["lit"]):
                break
            await person.key("ArrowDown"); await settle(0.05)
        lit = str((await page.eval(BOX))["lit"]); await page.eval(TAKE)
        await held(person, "Enter", "Enter", 13, 0.9, "\r"); await settle(0.5)
        seen[words] = [words in lit, await acts(page), await page.eval("!document.getElementById('tb-menu').hidden")]
    seen["accounts"] = await page.eval("window.__ade.state().sources.some((s) => s.id === 'codex')")
    return seen


def test_a_held_enter_signs_nobody_out(tmp_path, request):
    """The accounts box: its acts ask for a second press, and a held ↵ is none."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.five_accounts"), in_the_box)
    # Catches: an account signed out, or forgotten, by one ↵ that was held too long.
    assert seen == {"sign out": [True, [], True], "forget": [True, [], True], "accounts": True}, seen


async def to_an_account(person, _app) -> dict:
    """↵ held on another account of the same CLI, for a session that waits for its person."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.eval(SENT); await settle(1)
    asks = next(one for one in await page.eval(ROWS) if one[1] == "tidy the retry test")
    await front(person, asks[0]); await settle(0.5)
    await opened(person, "cli Claude Code"); await page.eval(TAKE)
    for _ in range(12):
        if "work" in str((await page.eval(BOX))["lit"]):
            break
        await person.key("ArrowDown"); await settle(0.05)
    seen["lit"] = "work" in str((await page.eval(BOX))["lit"])
    await held(person, "Enter", "Enter", 13, 0.9, "\r"); await settle(1.0)
    seen["sent"] = await acts(page)
    seen["same"] = [one for one in await page.eval(ROWS) if one[1] == asks[1]] == [asks]
    return seen


def test_a_held_enter_moves_no_session(tmp_path, request):
    """A session at work goes to another account by a second press alone."""
    seen = run_pair(tmp_path, request, SCENES, to_an_account)
    # Catches: a session that is cut off in the middle of its turn, and goes on elsewhere, by one ↵.
    assert seen == {"lit": True, "sent": [], "same": True}, seen
