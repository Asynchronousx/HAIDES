"""«sign in…» on the card of «not signed in» (`js/card`), in headless Chrome at 1440×900 on the fake app. No session is
started; no `claude` is run.

S1. (scenes `no_login`, `account_switch`) Nothing selected: under the card's command one control, `sign in…`, in the text
    colour in a border of `line`, on the card's middle, drawn and topmost with no pointer near it. One press sends
    `account-login` and nothing else: Claude Code's own login runs in the pane under its name, the card gone, nothing
    selected, the keys in it. Once it ends the account is signed in: the start card, and no problem in the list's bar.
S2. (scene `no_login`) The login refused: two presses before the answer send one; its words stand on the message line, the
    card and its control as they were, and a press asks again.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_card_sign_in.py [--shots DIR]
"""
import asyncio                                                               # a pause for what is on its way
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # a modifier's bit
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.test_account_menu import HOLD_LOGIN, IN_TERM, LOGIN, RECORD, ROLE, TAB_WORD, press  # the login, a press
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIGN_IN = ".pane-card .pane-card-control"                                    # the card's control
CONTROL = f"""(() => {{ {ROLE}
  const e = document.querySelector('{SIGN_IN}'); if (!e || !e.offsetParent) return null;
  const b = box(e), c = getComputedStyle(e), line = box(document.querySelector('.pane-card-command'));
  const over = document.elementFromPoint(b[0] + b[2] / 2, b[1] + b[3] / 2);
  return {{words: e.textContent, says: [e.getAttribute('aria-label'), e.getAttribute('role')], colour: role(c.color),
    border: role(c.borderTopColor), under: b[1] >= line[1] + line[3], top: !!over && e.contains(over),
    middle: Math.abs(b[0] + b[2] / 2 - line[0] - line[2] / 2) <= 1}}; }})()"""  # as drawn, or null
HERE = """(s => [s.view.selected, s.terminal.card && s.terminal.card.kind,
  document.querySelector('#sessions .problem').hidden])(window.__ade.state())"""  # the selection, the card, the bar


async def signs_in(person, _app) -> dict:
    """S1: the card, the press, the login, its end."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing selected
    seen["card"] = [await until(page, CONTROL, 15.0), await page.eval(HERE)]  # no pointer moved yet
    await person.shot("card-sign-in-01")
    await page.eval(RECORD)                                                  # every command's name from now on
    await press(person, SIGN_IN)                                             # one press
    await until(page, f"{LOGIN} && {IN_TERM}", 15.0)                         # it runs, the keys in it
    seen["login"] = {"sent": await page.eval("window.__sent_names.slice()"), "tab": await until(page, TAB_WORD, 5.0),
                     "control": await page.eval(CONTROL), "here": await page.eval(HERE)}
    await person.shot("card-sign-in-02-login")
    await person.key("d", CTRL)                                              # the stand-in ends: signed in from now on
    seen["after"] = await until(page, f"(h => h[1] === 'none' && h[2] && h)({HERE})", 20.0)  # read again
    return seen


def test_one_press_on_the_signed_out_card_opens_the_login(tmp_path, request):
    """S1, one run."""
    seen = run_pair(tmp_path, request, ("no_login", "account_switch"), signs_in)  # signed out until the login ends
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a signed-out card with the command alone, a control that waits for the pointer, beside the command or in
    # the accent.
    assert seen["card"] == [{"words": "sign in…", "says": ["sign in…", "button"], "colour": "text", "border": "line",
                             "under": True, "top": True, "middle": True}, [None, "claude-not-logged-in", False]]
    # Catches: a press that only arms, one that sends another command or needs a session selected, a card left over it.
    assert seen["login"] == {"sent": ["account-login"], "tab": "Claude Code login", "control": None,
                             "here": [None, None, False]}
    assert seen["after"] == [None, "none", True]                             # signed in: nothing of it left


async def refused(person, _app) -> dict:
    """S2: every login refused, when released."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person); await until(page, CONTROL, 15.0)                 # the card
    await page.eval(HOLD_LOGIN)                                              # refusals, held
    await press(person, SIGN_IN); await press(person, SIGN_IN)               # the second unanswered yet
    await asyncio.sleep(0.5); seen["sent"] = await page.eval("window.__logins")  # anything sent has left
    await page.eval("(window.__held.splice(0).forEach((d) => d()), 1)")      # answered
    seen["said"] = await until(page, SAID, 5.0)                              # on the message line
    seen["card"] = [(await page.eval(CONTROL) or {}).get("words"), await page.eval(HERE)]
    await press(person, SIGN_IN); await asyncio.sleep(0.5)                   # once more
    seen["again"] = await page.eval("window.__logins")
    return seen


def test_a_refused_login_is_said_and_can_be_asked_again(tmp_path, request):
    """S2, one run."""
    seen = run_pair(tmp_path, request, ("no_login",), refused)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a second login over the first, a refusal nobody reads, a control that a refusal leaves dead.
    assert (seen["sent"], seen["said"], seen["again"]) == (1, "account-login: a made-up refusal", 2)
    assert seen["card"] == ["sign in…", [None, "claude-not-logged-in", False]]
