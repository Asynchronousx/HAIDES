"""The whole window looks as made by one hand: what is alike is drawn alike, in headless Chrome on the fake app.

One page, walked once; every value is read before any is judged, and each rule that is broken is named: the line that a
list has chosen, a button in a frame, a press that waits for its second, a panel's line under the pointer, a control
whose menu is open, the CLI's sign beside the open session's account, the head of the list with somebody waiting and with nobody,
a narrow list, the last line of a list that is cut, a message over the lower edge.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_one_hand.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.capitals_page import HIDDEN, PANEL                            # sessions to hide; a panel asked for
from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import to_list                                 # the keys to the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "shell", "tests.fakes.clis.five_accounts", "tests.fakes.clis.stopping")  # some can hide
GUIDE = "0000000d"                                                           # a session with helpers and a diff
COLOUR = """((name) => { const d = document.createElement('i'); d.style.color = `var(--${name})`; 
  document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })"""           # a role as the page draws it
LOOK = """((sel, names) => { const e = [...document.querySelectorAll(sel)].find((one) => one.getClientRects().length);
  if (!e) return null; const s = getComputedStyle(e); return names.map((n) => s[n]); })"""  # how the first one is drawn
BOX = """((sel) => { const e = [...document.querySelectorAll(sel)].find((one) => one.getClientRects().length);
  if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })"""  # where
CHOSEN = ["backgroundColor", "boxShadow"]                                    # what a chosen line has
FRAME = ["height", "paddingLeft", "borderTopWidth", "borderTopStyle", "borderTopColor", "borderTopLeftRadius", "color"]
HEAD = """((n) => { const q = (s) => document.querySelector('#sessions .section-head' + s);
  const at = (e) => e && e.getClientRects().length ? e.getBoundingClientRect().left : null;
  return [at(q(' > .dim:not(.need-waited)')), at(q(' .head-tools'))]; })()"""
MODULE = """import(performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/%s.js')))"""
SAY = f"""((what, words) => {MODULE % 'keymenu'}
  .then((m) => (m[what] ? (m[what](words), 1) : 0)))"""                      # a message as a module says it
PUSH = f"""((over) => {MODULE % 'sessions_head'}
  .then((m) => (m.draw({{ ...window.__ade.state(), ...over }}), 1)))"""      # the head, with so many who wait
CUT = """(() => { const hint = document.querySelector('#sessions .list-more'); if (!hint || hint.hidden) return null;
  const top = hint.getBoundingClientRect().top - (parseFloat(getComputedStyle(hint, '::before').height) || 0);
  return [...document.querySelectorAll('#sessions .row > *, #sessions .row .where')]
    .map((e) => e.getBoundingClientRect())
    .filter((r) => r.height && r.top < top - 1 && r.bottom > top + 1).length; })()"""  # lines its edge runs through


async def look(page, sel: str, names: list):
    """The first `sel` drawn: those of its values."""
    return await page.eval(f"{LOOK}({json.dumps(sel)}, {json.dumps(names)})")


async def over(page, sel: str) -> None:
    """The pointer on the first `sel` drawn; an empty one: away from everything."""
    box = await page.eval(f"{BOX}({json.dumps(sel)})") if sel else [-40, -40, -40, -40]
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": box[0] + min(40, (box[2] - box[0]) / 2),
                                                 "y": (box[1] + box[3]) / 2})
    await settle(0.3)                                                        # its fade is over


async def panels(person, seen: dict) -> None:
    """New session, Settings and the history: the line chosen, a button in a frame, a line under the pointer."""
    page = person.page
    await page.eval(PANEL.format("new")); await until(page, "!!document.querySelector('.panel-new .choice-fold')")
    await press_line(person, "in"); await until(page, "!!document.querySelector('.folder-names .folder-name')")
    await person.key("ArrowDown")                                            # its first folder lit
    await settle(0.4)
    seen["chosen"]["a folder"] = await look(page, ".folder-names .folder-name.on", CHOSEN)
    await person.key("Escape"); await person.key("Escape"); await settle(0.3)
    await page.eval(PANEL.format("settings")); await until(page, "!!document.querySelector('.settings-account')")
    await settle(0.4)
    seen["framed"] = {sel: await look(page, sel, FRAME) for sel in (".settings-btn:not(.chosen)", ".settings-step")}
    await page.eval("(document.querySelector('.settings-account').scrollIntoView({block: 'center'}), 1)")
    await over(page, ".settings-account")
    seen["pointer"] = await look(page, ".settings-account .settings-account-name", ["color"])
    await over(page, ""); await person.key("Escape"); await settle(0.3)
    for key in HIDDEN:                                                       # rows for the history
        assert (await command(page, "hide", {"session": key}))["ok"]
    await page.eval(PANEL.format("history")); await until(page, "!!document.querySelector('.history-row.chosen')")
    seen["chosen"]["a hidden session"] = await look(page, ".history-row.chosen", CHOSEN)
    await page.eval("(document.querySelector('.history-row.chosen .history-trash').click(), 1)"); await settle(0.3)
    seen["for good"] = await look(page, ".history-row.chosen .history-sub", ["color"])
    await person.key("Escape"); await person.key("Escape"); await settle(0.3)


async def rows(person, seen: dict) -> None:
    """The list: what the filter offers, a second press, a menu that is open, somebody who waits, a narrow bar."""
    page = person.page
    await to_list(page); await person.key("/"); await settle(0.4)
    await person.key("ArrowDown"); await settle(0.3)
    seen["chosen"]["a folder of the filter"] = await look(page, "#sessions .filter-folder.chosen", CHOSEN)
    await person.key("Escape"); await settle(0.3)
    await to_list(page); await person.key("d"); await until(page, "!!document.querySelector('#sessions .row .pending')")
    seen["twice"]["on a row"] = await look(page, "#sessions .row .pending", ["color"])
    await person.key("Escape"); await settle(0.3)
    seen["head"] = {}
    for n in (0, 1, 2, 12):                                                  # nobody, and some
        await page.eval(f"{PUSH}({json.dumps({'need_you': n, 'waited': '13m' if n else ''})})")
        seen["head"][n] = await page.eval(HEAD)
    seen["sign"] = await page.eval("""[...document.querySelector('#tabs .tab-session').children]
      .map((e) => e.classList[0])
      .concat(document.querySelectorAll('#whose .cli-sign').length)""")
    await over(page, "#tabs .tab-session .tab-text")
    seen["name"] = await look(page, "#tabs .tab-session .tab-text", ["color"])
    await over(page, "")
    await command(page, "widths", {"bar": 240}); await settle(0.5)
    seen["narrow"] = await page.eval("""[...document.querySelectorAll('#sessions .row')]
      .filter((r) => r.querySelector('.words.orange'))
      .map((r) => { const line = r.querySelector('.where-state').getBoundingClientRect(); return [...r.querySelectorAll('.counts')]
        .map((e) => e.getBoundingClientRect()).some((b) => b.width > 0 && b.top < line.bottom - 1); })""")
    seen["cut"] = {}
    for high in (640, 652, 664, 676, 688, 700):                              # wherever its edge falls
        await page.viewport(1440, high); await settle(0.35); seen["cut"][high] = await page.eval(CUT)
    await page.viewport(1440, 900); await command(page, "widths", {"bar": 360}); await settle(0.4)


async def said(person, seen: dict) -> None:
    """A message while the bottom bar is hidden: over New session's start, over a session; good news and a warning."""
    page = person.page
    assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]
    await page.eval(PANEL.format("new")); await until(page, "!!document.querySelector('.new-low .act.start')")
    await settle(0.4)
    assert await page.eval(f"{SAY}('say', 'made-up words')"); await settle(0.3)
    seen["foot"] = [(await page.eval(f"{BOX}('.new-low .act.start')"))[3],
                    (await page.eval(f"{BOX}('#keymenu')"))[1]]
    seen["said"] = await look(page, "#keymenu .said", ["color"])
    await page.eval(f"{SAY}('news', 'made-up words')")
    seen["news"] = await look(page, "#keymenu .said", ["color"])
    await page.eval(f"{SAY}('say', '')"); await person.key("Escape"); await settle(0.3)


async def checks(person, _app) -> dict:
    """Everything read, in one walk."""
    page, seen = person.page, {"chosen": {}, "twice": {}}
    await unfolded(person, GUIDE); await settle(1.0)                         # a session in front
    seen["roles"] = {name: await page.eval(f"{COLOUR}({name!r})")
                     for name in ("text", "yellow", "red", "raised", "line", "touch")}
    await panels(person, seen); await rows(person, seen); await said(person, seen)
    await page.eval("(document.querySelector('#topbar .tb-account').click(), 1)")
    await until(page, "!!document.querySelector('#tb-menu .tb-menu-line')")  # its menu is open
    await over(page, "#topbar .tb-account"); seen["open"] = await look(page, "#topbar .tb-account", ["color"])
    return seen


def test_what_is_alike_is_drawn_alike(tmp_path, request):
    """Every rule that is broken, by its name."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role, whole = seen["roles"], lambda values: len({json.dumps(v) for v in values}) == 1  # all the same
    wanted = [role["raised"], f"{role['text']} 2px 0px 0px 0px inset"]       # its ground, and the marker at its left
    rules = {
        "a chosen line has the raised ground and the marker": all(v == wanted for v in seen["chosen"].values()),
        "a button in a frame is 28 high, in the line": whole(v[:1] + v[2:] for v in seen["framed"].values())
            and seen["framed"][".settings-btn:not(.chosen)"][:5] == ["28px", "12px", "1px", "solid", role["line"]],
        "a press that waits for its second is yellow": all(v == [role["yellow"]] for v in seen["twice"].values()),
        "and red where nothing brings it back": seen["for good"] == [role["red"]],
        "the name of a panel's line answers the pointer": seen["pointer"] == [role["touch"]],
        "a control whose menu is open stays bright": seen["open"] == [role["text"]],
        "the CLI's sign is beside the account, and only there": seen["sign"] == ["tab-text", 1],
        "the session's name answers the pointer": seen["name"] == [role["touch"]],
        "the head stands still whoever waits": whole(seen["head"].values()) and seen["head"][1][1] is not None,
        "in a narrow list the word that calls has the line": bool(seen["narrow"]) and not any(seen["narrow"]),
        "no line of a row half under «… n more»": {0} <= set(seen["cut"].values()) <= {0, None},
        "a message leaves New session's start free": seen["foot"][0] <= seen["foot"][1],
        "good news is no warning": seen["said"] != seen["news"]}             # each hue: test_said_style.py
    assert [name for name, holds in rules.items() if not holds] == []       # Catches: each of them, by its name
