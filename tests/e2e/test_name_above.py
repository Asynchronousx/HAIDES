"""The name of a session shown alone (`js/name_above`, topbar.css) and a double press on it, in headless Chrome on the
fake app with sessions of five CLIs, at 1440×900.

N1. The session alone has its name in the top bar, after the brand, in the strong weight, its CLI's sign before it; the
    manager has it in the line over the session alone, never twice.
N2. A double press on the name opens a field in its place, the whole name selected; ↵ sends `rename` and the new name is
    drawn, Esc and a press elsewhere leave it; the keys go back to the session.
N3. The same on the line over the session, whose Session tab stays the one shown.
N4. A long name at 900 px, zoom 140, is cut before anything is pushed out of the bar or covered.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_name_above.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e import sign_sizes                                             # how large a sign is, by its place
from tests.e2e.test_narrow_lines import PARTS, meet                          # what stands in a line; what overlaps
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES, KEY = ("whole", "tests.fakes.clis.five_accounts"), "claude@work/00000004"  # a session of a second account
ABOVE, TAB, FIELD = "#topbar .name-above-text", "#tabs .tab-session .tab-text", ".name-field"
SEEN = """((sel) => { const e = document.querySelector(sel); if (!e || !e.getClientRects().length) return null;
  const r = e.getBoundingClientRect(), c = getComputedStyle(e), s = e.parentElement.querySelector('.cli-sign');
  return { text: e.textContent, weight: c.fontWeight, left: r.left, sign: s ? s.getBoundingClientRect().width : null,
    after: r.left > document.querySelector('.tb-brand').getBoundingClientRect().right }; })('%s')"""  # a name as drawn
IN = "(f => f ? [f.value, f.selectionStart, f.selectionEnd, f === document.activeElement] : null)(document.querySelector('.name-field'))"
KEYS = "document.activeElement.closest('#term') ? 'session' : document.activeElement.closest('#sessions') ? 'list' : 'else'"
NAME = f"window.__ade.state().rows.find((r) => r.key === '{KEY}').name"
BAR = f"{PARTS}('#topbar', '.tb-brand, .name-above, .tb-right > .ctl, .tb-lead > .ctl')"


async def renamed(person, selector: str, text: str, how: str) -> dict:
    """A double press on a name, `text` typed over it, then ↵, Esc or a press elsewhere: the field, the name, the keys."""
    page = person.page
    await double_press_on(person, selector); await until(page, f"!!document.querySelector('{FIELD}')", 5.0)
    await settle(0.6); field = await page.eval(IN); await person.shot(f"name-above-field-{how}-{'bar' if selector == ABOVE else 'line'}")
    await person.type(text); typed = await page.eval(IN)
    if how == "press":
        await (await person.front()).mouse(700, 500)                         # in the session
    else:
        await person.key(how)
    await settle(1.0)
    return {"field": field, "typed": typed, "open": await page.eval(IN), "name": await page.eval(NAME),
            "drawn": await page.eval(SEEN % selector), "keys": await page.eval(KEYS)}


async def checks(person, _app) -> dict:
    """N1 to N4."""
    page, seen = person.page, {}
    await unfolded(person, KEY); await settle(0.6)
    seen["manager"] = [await page.eval(SEEN % ABOVE), await page.eval(SEEN % TAB)]
    seen["line"] = await renamed(person, TAB, "from the line", "Enter"); seen["tab"] = await page.eval("window.__ade.state().view.tab")
    await command(page, "fold"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    await page.eval("document.querySelector('#term textarea').focus()"); await settle(0.6)
    seen["alone"] = [await page.eval(SEEN % ABOVE), await page.eval(SEEN % TAB)]; await person.shot("name-above-alone")
    for how, text in (("Escape", "never"), ("press", "never"), ("Enter", "from the bar")):
        seen[how] = await renamed(person, ABOVE, text, how)
    await command(page, "rename", {"session": KEY, "label": "a name as long as anybody would ever want to give one"})
    await command(page, "zoom", {"percent": 140}); await page.viewport(900, 860); await settle(1.0)
    seen["narrow"] = await page.eval(BAR); await person.shot("name-above-narrow")
    return seen


def test_a_session_alone_has_its_name_and_a_double_press_renames_it(tmp_path, request):
    """One run; every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENES, checks)
    print(json.dumps(seen, ensure_ascii=False)); first = seen["manager"][1]["text"]
    # Catches: the name drawn twice in the manager, or nowhere in the session alone; without its sign; before the brand.
    assert seen["manager"][0] is None and seen["alone"][1] is None and seen["alone"][0]["text"] == "from the line"
    assert (seen["alone"][0]["weight"], seen["alone"][0]["sign"], seen["alone"][0]["after"]) == ("700", sign_sizes.BAR, True)
    # Catches: a field that is empty, not selected or without the keys; ↵ that sends nothing; another tab chosen.
    line = seen["line"]; assert line["field"] == [first, 0, len(first), True] and line["typed"][0] == "from the line"
    assert (line["open"], line["name"], line["drawn"]["text"], seen["tab"]) == (None, "from the line", "from the line", "session")
    for how in ("Escape", "press"):                                          # Catches: a name kept by Esc or by a press
        assert (seen[how]["open"], seen[how]["name"], seen[how]["keys"]) == (None, "from the line", "session"), how
    kept = seen["Enter"]; assert (kept["name"], kept["drawn"]["text"], kept["keys"]) == ("from the bar", "from the bar", "session")
    # Catches: a long name that pushes a control over the edge, or lies over it.
    assert not [p for p in seen["narrow"] if not p["inside"] or not p["seen"]] and not meet(seen["narrow"]), seen["narrow"]
    assert "name-above" in str(seen["narrow"])
