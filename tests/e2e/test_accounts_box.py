"""The box under the person icon as the place where one goes on with an account (`js/accounts_list`), in headless Chrome on
the fake app: what each line says and does. No CLI runs. The box's own keys and each account's view:
`test_accounts_menu.py`.

X1. (`drawn_accounts`, the agreed picture) A dim line for the CLI with two accounts and one line for each other; the tick
    at the account of the session in front; at the right the plan, `default` before it once it is chosen, or what is out
    of the ordinary. Every account is asked who it is as the box opens, once, and none again for its own view.
X2. The line at the bottom says what a press would do, for each kind of line, in one place that never moves; at rest what
    a press is not for. A reader hears of each line its CLI, its account, its state and what a press does.
X3. The ticked one only closes. Another account of that CLI takes the session along; where it is at work the first press
    says what is stopped and sends nothing. One of another CLI, or any with no session in front, opens New session with it
    chosen. One signed out opens its sign-in. `add` opens the form with that CLI chosen, the name's field ready.
X4. (`ten_accounts`) Accounts added in a mixed order stand by CLI, in one order: here, in Settings, on «With».
    In a window of 900 × 600 at 140 % the box scrolls, its last lines stay, and the keys reach every line in sight.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_accounts_box.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, RECORD, SENT, SPOT, away, holds, opened, press, shut  # the box
from tests.e2e.new_session_page import NEW, press_line, record, sent         # New session as drawn; what was sent
from tests.e2e.new_session_page import holds as new_holds                    # New session, once it says something
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # one command; a pause
from tests.e2e.test_account_menu import LOGIN                                # a sign-in runs in the pane
from tests.e2e.test_settings_accounts import panel                           # Settings, its accounts in view
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DRAWN, TEN = "tests.fakes.clis.drawn_accounts", "tests.fakes.clis.ten_accounts"  # the scenes
GUIDE, CALM, NEEDS = "0000000d", "a list of open questions", "tidy the retry test"  # one with helpers; at rest; that waits
REST = "each session keeps its own account"
PARTS = """[...document.querySelectorAll('#tb-menu [role=menuitem]')].map((e) => e.getAttribute('aria-label'))"""
AT = """((n, what) => { const l = [...document.querySelectorAll('#tb-menu .tb-menu-row')][n];
  const r = l.querySelector(what).getBoundingClientRect(); return [r.left + Math.min(r.width / 2, 12), r.top + r.height / 2]; })"""
MAIN, ADD, DOTS = "[class~=tb-menu-main]", "[class~=tb-menu-part]", "[class~=tb-menu-part]:last-child"
UNDER = """(() => { const e = document.querySelector('.said-under:not(.over)'); if (!e) return null;
  return { words: e.textContent, over: e.previousElementSibling.querySelector('.tb-menu-words').textContent }; })()"""
PLACE = """(() => { const r = document.querySelector('.tb-menu-hint').getBoundingClientRect(); return [r.top, r.height]; })()"""
FITS = """(() => { const b = document.getElementById('tb-menu'), at = (e) => e.getBoundingClientRect(), box = at(b),
  foot = at(b.querySelector('.tb-menu-foot')), lit = b.querySelector('.raised');
  return { inside: box.top >= 0 && box.bottom <= innerHeight && box.left >= 0 && box.right <= innerWidth,
    foot: foot.bottom <= box.bottom && foot.top >= box.top, scrolls: b.scrollHeight > b.clientHeight + 4,
    wide: b.scrollWidth <= b.clientWidth, lit: lit && lit.closest('.tb-menu-foot') ? true
      : lit && at(lit).top >= box.top && at(lit).bottom <= foot.top + 1, text: lit && lit.textContent }; })()"""


async def over(person, n: int, what: str = MAIN) -> str:
    """The pointer on a piece of the `n`th line; what the last line says."""
    x, y = await person.page.eval(f"{AT}({n}, {json.dumps(what)})")
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    await settle(0.2)
    return (await person.page.eval(BOX))["hint"]


async def pushes(person, n: int, what: str = MAIN) -> None:
    """A real press on a piece of the `n`th line."""
    x, y = await person.page.eval(f"{AT}({n}, {json.dumps(what)})")
    await (await person.front()).mouse(x, y)


async def front(person, key: str) -> None:
    """The session `key` in front."""
    assert (await command(person.page, "select", {"session": key}))["ok"]
    await until(person.page, f"window.__ade.state().view.selected === {json.dumps(key)}"); await settle(0.3)


async def key_of(page, name: str) -> str:
    """The key of the session called `name`."""
    return await page.eval(f"window.__ade.state().rows.find((r) => r.name === {json.dumps(name)}).key")


async def says(person, _app) -> dict:
    """X1 and X2."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await unfolded(person, GUIDE); await page.eval(RECORD)
    seen["box"] = await opened(person, "row work | team"); await settle(0.4)
    seen["asked"] = await page.eval(SENT); await person.shot("box-01-rest")
    seen["said"], seen["places"] = await page.eval(PARTS), [await page.eval(PLACE)]
    seen["hints"] = {}
    for word, n, what in (("cli", 0, MAIN), ("add", 0, ADD), ("work", 1, MAIN), ("mine", 2, MAIN), ("dots", 2, DOTS),
                          ("codex", 3, MAIN), ("codex add", 3, ADD), ("agy", 5, MAIN), ("last", 6, MAIN)):
        seen["hints"][word] = await over(person, n, what); seen["places"].append(await page.eval(PLACE))
        await person.shot(f"box-02-{word.replace(' ', '-')}")
    await away(page); await settle(0.2); seen["rest"] = (await page.eval(BOX))["hint"]
    await pushes(person, 2, DOTS); seen["own"] = (await holds(page, "line mine"))["lines"]
    seen["again"] = await page.eval(SENT)
    await press(person, "#tb-menu .tb-menu-line", "make it the default"); await holds(page, "line no longer")
    await away(page); await person.shot("box-03-own")
    await press(person, "#tb-menu .tb-menu-line", "mine"); seen["default"] = (await holds(page, "row mine"))["lines"]
    await person.key("Escape"); await shut(page)
    return seen


def test_every_account_is_in_sight_and_the_last_line_says_what_a_press_does(tmp_path, request):
    """X1 and X2, one run."""
    seen = run_pair(tmp_path, request, ("whole", DRAWN), says)
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value, before any is judged
    # Catches: an account behind a press, a CLI said twice, a plan or a state not said, an `add` where nothing can be added.
    assert seen["box"]["lines"] == ["cli Claude Code | add", "row work | team | …", "row mine | max | …", "row Codex | add | …",
                                    "row OpenCode | add | …", "row Antigravity | signed out | …", "rule", "row Add a CLI…",
                                    f"note {REST}"], seen["box"]
    # Catches: a tick at another account than the open session's, or at two; a line lit by nobody.
    assert seen["box"]["ticked"] == ["work | team | …"] and seen["box"]["lit"] == [], seen["box"]
    # Catches: an account not asked at the opening, or asked again for its own view.
    ids = [one[1].get("source", "") for one in seen["asked"] if one[0] == "account"]
    assert sorted(ids) == ["", "agy", "claude@mine", "codex", "opencode"] and [one for one in seen["again"] if one[0] == "account"] == [], seen
    # Catches: words that promise another thing than the press does (X3), or none.
    assert seen["hints"] == {"cli": REST, "add": "one more account of Claude Code", "work": "this session is on it",
                             "mine": "this session goes on with mine", "dots": "rename, sign out and more",
                             "codex": "a new session with Codex", "codex add": "one more account of Codex",
                             "agy": "opens Antigravity's own sign-in", "last": "another coding CLI beside these"}, seen["hints"]
    assert seen["rest"] == REST and len({json.dumps(one) for one in seen["places"]}) == 1, seen["places"]
    # Catches: a line that a reader hears without its state, or without what it does.
    for one in ("Claude Code, work, in use, team: this session is on it", "Claude Code, mine, max: this session goes on with mine",
                "Antigravity, signed out: opens Antigravity's own sign-in", "add: one more account of Codex",
                "Claude Code, mine: rename, sign out and more"):
        assert one in seen["said"], (one, seen["said"])
    assert seen["own"][:3] == ["line mine", "head signed in | max", "line show the address"], seen["own"]
    assert "row mine | default · max | …" in seen["default"] and "row work | team | …" in seen["default"], seen["default"]


async def goes(person, _app) -> dict:
    """X3."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await unfolded(person, GUIDE); await record(page)
    calm = await key_of(page, CALM); await front(person, calm); seen["calm"] = calm
    await opened(person, "row work"); await pushes(person, 1); seen["ticked"] = [await shut(page), await sent(page, "carry", "start")]
    await opened(person, "row work"); await pushes(person, 2); await shut(page)  # at rest: one press
    seen["carried"] = await sent(page, "carry")
    await until(page, "window.__ade.state().rows.some((r) => r.source === 'claude@mine' && r.key === window.__ade.state().view.selected)", 20)
    cwd = await page.eval("window.__ade.state().rows.find((r) => r.key === window.__ade.state().view.selected).cwd")
    for _ in range(20):                                                      # the row stands there before its move is over
        seen["next"] = (await command(page, "start-choice", {"folder": cwd}))["result"]["source"]  # New session there
        if seen["next"]:
            break
        await settle(0.25)
    seen["there"] = (await opened(person, "row work"))["ticked"]; await person.key("Escape"); await shut(page)
    await front(person, await key_of(page, NEEDS)); await opened(person, "row work"); await pushes(person, 2); await settle(0.3)
    seen["first"] = [await page.eval(UNDER), await sent(page, "carry")]; await person.shot("box-04-second-press")
    await pushes(person, 2); await shut(page); seen["second"] = await sent(page, "carry")
    await until(page, "!window.__ade.state().rows.some((r) => r.words === 'moving…')", 20)
    await opened(person, "row work"); await pushes(person, 3); await until(page, f"!!{NEW}", 5.0)  # another CLI
    seen["new"] = (await new_holds(page, "p.lines.length > 1"))["lines"][1]
    await opened(person, "row work"); await pushes(person, 4); await shut(page)  # over an open panel: another one
    seen["anew"] = (await new_holds(page, "p.lines.some((l) => l.includes('OpenCode'))"))["lines"][1]
    await person.key("Escape"); await until(page, f"!{NEW}", 5.0)
    await opened(person, "row work"); await pushes(person, 3, ADD)
    form = await holds(page, "name ["); seen["form"] = [form["lines"], form["lit"]]
    await person.key("Escape"); seen["back"] = (await holds(page, "row work"))["lit"]
    await pushes(person, 5); seen["login"] = [await until(page, LOGIN, 10.0), await sent(page, "account-login")]
    await person.key("Escape"); await until(page, f"!{LOGIN}", 10.0)
    return seen


def test_a_press_goes_on_with_the_account(tmp_path, request):
    """X3, one run with a session in front."""
    seen = run_pair(tmp_path, request, ("whole", DRAWN), goes)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    # Catches: a press on the account in use that does anything.
    assert seen["ticked"] == [True, []], seen["ticked"]
    # Catches: a session at rest that asks twice, or goes nowhere; a tick that stays behind.
    assert seen["carried"] == [{"session": seen["calm"], "source": "claude@mine", "stop": False}], seen["carried"]
    assert seen["there"] == ["mine | max | …"], seen["there"]
    # Catches: a folder whose next session is on the account that was left.
    assert seen["next"] == "claude@mine", seen["next"]
    # Catches: something cut short by one press, or a second one that nobody is told of.
    assert seen["first"][0]["words"] == ("«tidy the retry test» waits for your answer: it stops here and goes on with mine. "
                                         "Press again."), seen["first"]
    assert seen["first"][0]["over"] == "mine" and seen["first"][1] == [], seen["first"]
    assert [(one["source"], one["stop"]) for one in seen["second"]] == [("claude@mine", True)], seen["second"]
    # Catches: New session on another account than the one pressed, or one that stays as it was open.
    assert "Codex" in seen["new"] and "OpenCode" in seen["anew"], seen
    # Catches: a form for another CLI, its field without the keys, or a way back that forgets the line.
    assert "*Codex" in " ".join(seen["form"][0]) and seen["form"][1] == ["field"] and seen["back"] == ["add"], seen
    assert seen["login"] == [True, [{"source": "agy"}]], seen["login"]


async def alone(person, _app) -> dict:
    """X3 with no session in front."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await unfolded(person)                   # the start screen: none is chosen yet
    await opened(person, "row mine"); seen["ticked"], seen["hint"] = (await page.eval(BOX))["ticked"], await over(person, 2)
    await pushes(person, 2); await until(page, f"!!{NEW}", 5.0)
    seen["new"] = (await new_holds(page, "p.lines.length > 1"))["lines"][1]
    return seen


def test_with_no_session_in_front_a_press_opens_a_new_one(tmp_path, request):
    """X3, its other half."""
    seen = run_pair(tmp_path, request, ("whole", DRAWN), alone)
    # Catches: a tick with nothing in front; a move of a session that nobody sees.
    assert seen["ticked"] == [] and seen["hint"] == "a new session with mine" and "mine" in seen["new"], seen


ORDER = ["work", "mine", "client", "no name yet", "client", "books", "lab", "Pi 2", "OpenCode", "Antigravity"]
ALONE = [one if one != "no name yet" else "Codex" for one in ORDER]          # by CLI; its CLI's name where no CLI stands over it


async def many(person, _app) -> dict:
    """X4."""
    page, seen = person.page, {}
    await page.viewport(1440, 900); await unfolded(person, GUIDE)
    seen["box"] = (await opened(person, "row work"))["lines"]; await settle(0.3); await person.shot("box-05-ten")
    await person.key("Escape"); await shut(page)
    seen["settings"] = [one[0] for one in (await panel(person))["lines"]]
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden", 5.0)
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await until(page, f"!!{NEW}", 5.0); await settle(0.6)                    # every answer is there
    if (await new_holds(page, "p.lines.length > 0"))["open"] != "with":
        await press_line(person, "with")
    seen["with"] = [one.lstrip("*") for one in (await new_holds(page, "p.boxes.length > 0"))["boxes"][0][1]]
    await person.key("Escape"); await settle(0.2); await person.key("Escape"); await until(page, f"!{NEW}", 5.0)
    await page.viewport(900, 600); await command(page, "zoom", {"percent": 140}); await settle(0.6)
    await opened(person, "row work"); await settle(0.4); seen["low"] = [await page.eval(FITS)]; await person.shot("box-06-low")
    for _ in range(14):                                                      # to the last line, one by one
        await person.key("ArrowDown"); seen["low"].append(await page.eval(FITS))
    await person.key("ArrowUp"); await settle(0.2); await person.shot("box-07-low-end")
    for _ in range(14):
        await person.key("ArrowUp"); seen["low"].append(await page.eval(FITS))
    return seen


def test_ten_accounts_stand_by_cli_and_fit_a_low_window(tmp_path, request):
    """X4, one run."""
    seen = run_pair(tmp_path, request, ("whole", TEN), many)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    names = [one[4:].split(" | ")[0] for one in seen["box"] if one.startswith("row ")][:-1]
    # Catches: an account added later that stands under another CLI; two lists in two orders.
    assert names == ORDER and [one.split(" · ")[-1] for one in seen["settings"]] == ALONE, (names, seen["settings"])
    assert [one.replace("signed out", "").strip() for one in seen["with"][:-1]] == ALONE, seen["with"]
    # Catches: a box longer than the window, its last lines out of sight, or a lit line under them.
    assert all(one["inside"] and one["foot"] and one["scrolls"] and one["wide"] for one in seen["low"]), seen["low"]
    assert all(one["lit"] for one in seen["low"][1:]) and seen["low"][14]["text"] == "Add a CLI…", seen["low"]
