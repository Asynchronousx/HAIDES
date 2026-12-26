"""A CLI that keeps several sign-ins by itself, in the box under the person icon and in Settings (`js/accounts_list`,
`js/account_acts`), in headless Chrome on the fake app. OpenCode's own file says that it does, Codex's and Antigravity's
do not. No CLI runs: each line in the pane is `cat -v`.

H1. The list: `add` stands at OpenCode as at Codex, and not at Antigravity. The line at the foot says that it is one more
    sign-in beside those there are. A press opens OpenCode's own login in the pane at once: no form. Esc leaves it, and
    the accounts are as they were.
H2. OpenCode's own view: `add another sign-in` and `choose another sign-in`, each with what it does, the second one that
    it holds for all sessions; nothing says that a sign-in takes the place of another. The choice opens in the pane under
    its own name, and Esc leaves it with a word. Codex's view is as it was.
H3. Settings has the same acts for it, in the same words, and the same note.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sign_ins_held.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, RECORD, SENT, line, opened, own_view, shut  # the box, what was sent
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # one command; a pause
from tests.e2e.test_account_menu import IN_TERM, LOGIN, PANE_NOTE            # the pane's probes
from tests.e2e.test_settings_accounts import panel, part                     # Settings' own part
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE = ("whole", "tests.fakes.clis.five_accounts")                          # OpenCode among them
GUIDE = "0000000d"                                                           # a row that attaches
IDS = "window.__ade.state().sources.map((one) => one.id)"                    # the accounts there are
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
ADD = """(() => { const r = [...document.querySelectorAll('#tb-menu .tb-menu-row')].find((e) =>
  e.textContent.includes('OpenCode')); const b = [...r.querySelectorAll('.tb-menu-part')].find((e) => e.textContent === 'add')
  .getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()"""  # the middle of its `add`
ACT = """((w) => { const e = [...document.querySelectorAll('#tb-menu .tb-menu-line')].find((x) => x.textContent === w)
  .getBoundingClientRect(); return [e.left + e.width / 2, e.top + e.height / 2]; })"""  # of an act of the view
WHOLE = "((e) => e.scrollWidth <= e.clientWidth)(document.querySelector('#tb-menu .tb-menu-hint'))"  # nothing cut off
PLACE = "takes the place"                                                    # what is never said of it


async def rests(person, at: list) -> str:
    """The pointer over a place of the box; what the box then says at its foot."""
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": at[0], "y": at[1]})
    await until(person.page, "document.querySelector('#tb-menu .lit') !== null", 5.0)
    return (await person.page.eval(BOX))["hint"]


async def left(person) -> list:
    """What runs in the pane, left by Esc: its note, where the keys were, what was said, the accounts after it."""
    page = person.page
    await until(page, f"{LOGIN} && {IN_TERM}", 10.0)
    note, before = await page.eval(PANE_NOTE), await page.eval(IDS)
    await person.key("Escape"); await until(page, f"!{LOGIN} && {SAID}", 10.0)
    return [note, await page.eval(SAID), before == await page.eval(IDS)]


async def walked(person, _app) -> dict:
    """H1 to H3."""
    page, seen = person.page, {}
    await page.eval(RECORD); await unfolded(person, GUIDE)
    seen["list"] = (await opened(person, "row OpenCode"))["lines"]           # H1
    at = await page.eval(ADD); seen["foot"] = await rests(person, at)
    seen["whole"] = await page.eval(WHOLE); await person.shot("sign-ins-list"); await page.eval(SENT)
    await (await person.front()).mouse(at[0], at[1])
    seen["add"] = await left(person); seen["sent"] = await page.eval(SENT)
    await opened(person, "row OpenCode")                                     # H2
    own = await own_view(person, "OpenCode", "line choose another"); seen["view"] = own["lines"]
    seen["says"] = [await rests(person, await page.eval(f"{ACT}({json.dumps(word)})"))
                    for word in ("add another sign-in", "choose another sign-in")]
    await person.shot("sign-ins-view"); await page.eval(SENT)
    at = await page.eval(f"{ACT}('choose another sign-in')"); await (await person.front()).mouse(at[0], at[1])
    seen["choose"] = await left(person); seen["chosen"] = await page.eval(SENT)
    await opened(person, "row OpenCode")
    seen["codex"] = (await own_view(person, "Codex", "line sign in as"))["lines"]
    await line(person, "Codex", "row OpenCode"); await person.key("Escape"); await shut(page)
    await panel(person)                                                      # H3
    await page.eval("([...document.querySelectorAll('.settings-account')].find((e) => e.textContent.includes('OpenCode'))"
                    ".click(), 1)")
    drawn = await part(page, "p.acts.includes('choose another sign-in')")
    await person.shot("sign-ins-settings"); seen["settings"] = [drawn["acts"], drawn["note"]]
    await person.key("Escape")                                               # and large, on a light ground
    assert (await command(page, "palette", {"name": "light"}))["ok"] and (await command(page, "zoom", {"percent": 140}))["ok"]
    await settle(0.6); await opened(person, "row OpenCode"); await rests(person, await page.eval(ADD))
    seen["large"] = await page.eval(WHOLE); await person.shot("sign-ins-list-light-140")
    await own_view(person, "OpenCode", "line choose another")
    await rests(person, await page.eval(f"{ACT}('choose another sign-in')")); await person.shot("sign-ins-view-light-140")
    return seen


def test_one_more_sign_in_and_the_choice_among_them(tmp_path, request):
    """H1 to H3, one run."""
    seen = run_pair(tmp_path, request, SCENE, walked)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no `add` at a CLI that can take one more; one at a CLI that has a single sign-in.
    assert {"row Codex | add | …", "row OpenCode | add | …", "row Antigravity | …"} <= set(seen["list"]), seen["list"]
    assert seen["foot"] == "one more sign-in beside its others" and seen["whole"], seen["foot"]
    # Catches: a form that asks for a name nobody uses; an account that goes with a sign-in that was left.
    assert seen["add"] == ["OpenCode login · esc cancel", "the login was cancelled", True], seen["add"]
    assert seen["sent"] == [["account-login", {"source": "opencode"}], ["account-cancel", {}]], seen["sent"]
    # Catches: the words of a CLI with one sign-in said of this one; a choice that says nothing of its reach.
    acts = [one for one in seen["view"][1:] if one.startswith("line ")]  # after the way back
    assert acts == ["line make it the default", "line rename", "line add another sign-in", "line choose another sign-in",
                    "line sign out", "line forget"], seen["view"]
    assert "sign-ins that OpenCode has stay" in seen["says"][0], seen["says"]
    assert "all sessions of OpenCode" in seen["says"][1], seen["says"]
    assert PLACE not in json.dumps([seen["view"], seen["says"], seen["settings"]]), seen
    # Catches: the login opened in the place of the choice; one that nobody can leave.
    assert seen["choose"] == ["OpenCode choice of a sign-in · esc cancel", "the choice of a sign-in was cancelled", True]
    assert seen["chosen"][0] == ["account-login", {"source": "opencode", "choose": True}], seen["chosen"]
    assert "line sign in as someone else" in seen["codex"] and "choose" not in json.dumps(seen["codex"]), seen["codex"]
    assert seen["large"]                                                     # the foot's line at 140 too
    # Catches: Settings that says something else of the same account.
    assert seen["settings"][0] == [one[5:] for one in acts], seen["settings"]
    assert "sign-ins that OpenCode has stay" in seen["settings"][1], seen["settings"]
