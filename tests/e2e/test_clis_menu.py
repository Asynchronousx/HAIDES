"""The person's icon in the window's top bar, the one place for the coding CLIs and their accounts, and its key
(`js/account_menu`, `js/accounts_menu`), in headless Chrome at 1440×900 on the fake app. What the menu holds:
`test_account_menu.py` (one account) and `test_accounts_menu.py` (several). One CLI's sessions alone are chosen in the
filter's line: `test_filter_source.py`. No session starts.

I1. With one account (scene `whole`), six of five CLIs (`five_accounts`), two of one CLI (`two_accounts`) and one of
    another CLI alone (`codex_alone`): the icon is there, named «CLIs and accounts (c)», and it is the one icon of the
    bar for them. Help names the key.
I2. `c` in the list opens its menu, the first line lit; Esc closes it and the keys are in the list again. `c` typed in
    the terminal opens nothing.
I3. A press on the icon opens the same menu with no line lit.
I4. Ctrl+Q while it is open, from the session and from the list: it closes and the list has the keys.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_clis_menu.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, ICON, PLACE, away, press, shut      # the box as drawn, its presses
from tests.e2e.cdp import CTRL                                               # a modifier's bit
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = {"one account": ("whole",), "five CLIs": ("whole", "tests.fakes.clis.five_accounts"),
          "two of one CLI": ("tests.fakes.clis.two_accounts",), "another CLI alone": ("tests.fakes.clis.codex_alone",)}
SEEN = """(() => { const c = document.querySelector('#topbar .tb-account'), all = [...document.querySelectorAll(
    '#topbar .ctl')].filter((e) => e.getClientRects().length);
  return {shown: !!c && c.getClientRects().length > 0, hint: c.title, name: c.ariaLabel, last: all.at(-1) === c,
    others: all.filter((e) => e !== c && /CLI|account/i.test(e.title)).length}; })()"""  # the icon; any other like it
KEYS = """[...document.querySelectorAll('.help-keys .help-row')].map((e) => e.textContent)"""  # Help's keys
LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', { detail: 'list' })), 1)"  # the keys to the list
HELP = "(document.dispatchEvent(new CustomEvent('ade:panel', { detail: 'help' })), 1)"  # Help open


async def checks(person, _app) -> dict:
    """The icon, its key, its press, the key's line in Help."""
    page, seen = person.page, {}
    await until(page, f"!!document.querySelector('{ICON}') && !!window.__ade.state()", 15.0); await settle(1.0)
    seen["icon"] = await page.eval(SEEN)
    await page.eval(LIST); await settle(0.2); seen["from"] = await page.eval(PLACE)
    await person.key("c"); await until(page, f"{BOX} !== null", 5.0); await settle(0.5)
    seen["key"] = await page.eval(BOX)
    await person.key("Escape"); await shut(page); seen["back"] = await page.eval(PLACE)
    await press(person, ICON); await until(page, f"{BOX} !== null", 5.0); await away(page); await settle(0.3)
    seen["press"] = await page.eval(BOX)
    await person.key("Escape"); await shut(page)
    await page.eval("(window.__ade.focus(), 1)"); await settle(0.3); seen["typed at"] = await page.eval(PLACE)
    if seen["typed at"] == "terminal":                                       # a scene with a session in the pane
        await person.key("c"); await settle(0.4); seen["typed"] = await page.eval(BOX)
    await page.eval(HELP); await settle(0.6); seen["help"] = await page.eval(KEYS)
    return seen


@pytest.mark.parametrize("name", SCENES)
def test_one_icon_and_one_key_open_the_clis_and_their_accounts(tmp_path, request, name):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SCENES[name], checks)
    print(json.dumps(seen, ensure_ascii=False))
    # Catches: an icon that waits for a second CLI or hides with one account, a second icon beside it, an old name.
    want = "CLIs and accounts (c)"
    assert seen["icon"] == {"shown": True, "hint": want, "name": want, "last": True, "others": 0}
    # Catches: a key that does nothing with one account, one that opens with no line lit, or that keeps the keys after.
    assert seen["key"] and len(seen["key"]["lit"]) == 1 and seen["key"]["focus"] and seen["back"] == seen["from"]
    assert seen["press"]["lines"][:-1] == seen["key"]["lines"][:-1] and seen["press"]["lit"] == []
    assert seen["key"]["lines"][-2] == "row Add a CLI…"
    assert seen.get("typed") is None                                         # a letter for the session, never the menu
    assert any(line.startswith("c") and "CLIs and their accounts" in line for line in seen["help"])


async def left_by_the_chord(person, _app) -> dict:
    """The box opened with the keys in the session, then in the list; Ctrl+Q in each."""
    page, seen = person.page, {}
    await until(page, f"!!document.querySelector('{ICON}') && !!window.__ade.state()", 15.0); await settle(1.0)
    for name, to in (("session", "(window.__ade.focus(), 1)"), ("list", LIST)):
        await page.eval(to); await settle(0.3)
        await press(person, ICON); await until(page, f"{BOX} !== null", 5.0); await away(page)
        await person.key("q", CTRL); await settle(0.6)
        seen[name] = [await page.eval(f"{BOX} === null"), await page.eval(PLACE)]
        await person.key("Escape"); await settle(0.6)                        # the quick commands away again
    return seen


def test_ctrl_q_leaves_the_box_for_the_list(tmp_path, request):
    # Catches: the one chord that works from anywhere held by the box.
    seen = run_pair(tmp_path, request, ("whole",), left_by_the_chord)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen == {"session": [True, "list"], "list": [True, "list"]}
