"""One rule for what lights up under the pointer (the end of accent.css): what a press acts on answers as one thing. On
the fake app with two coding CLIs, in the palettes `haides` and `haides-light`, one of each kind in SESSIONS, in FILES,
in the pages' menu (ARTIFACTS), on the lines over and under the session and in the heads is read at rest, under a real
pointer and pressed:

- under the pointer its name and its sign have the one colour `--touch`, and the sign is 15 % larger; pressed, the sign has
  its own size again and the colour stays; at rest neither has that colour;
- the dot, a number, the fold arrow keep their looks, and no box moves;
- a row, a heading and a group's line stand on the same band; the open row, the open file and a disabled control stay as
  they are; with less motion asked for nothing grows;
- where Tab stands there is a line round it, and what has its menu open is bright, not teal;
- the pin, the trash and the arrows of the edit mode take a press on 24 × 24.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pointer_rule.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import group, pushed                              # a group, as a caller makes it
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_reader_guard import GUIDE                                # a session with pages, files, subagents
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.test_words_hover import AWAY, less_motion, move               # the pointer; the wish for less motion

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.described")                             # two coding CLIs: rows with signs
ROW = "#sessions .row:not(.selected, [data-key=\"agents\"])"
# A kind: what is pressed, its name, its sign (either may be none), what in it only tells something.
KINDS = {
    "a session": (ROW, ".name", ".cli-sign", ".dot"),
    "a heading": ('#sessions .group-line[data-key^="cli:"]', ".group-name", ".cli-sign", ".group-mark svg"),
    "a group": ('#sessions .group-line:not([data-key^="cli:"])', ".group-name", None, ".group-mark svg"),
    "a folder": ("#files .tree-line.dir", ".name", None, ".chev svg"),
    "a file": ("#files .tree-line:not(.dir, .open-row, .outside)", ".name", ".icon", None),
    "the new session's +": ("#sessions .section-head .plus", None, ".icon", None),
    "the settings": ("#topbar .tb-settings", None, ".icon", None),            # beside the person
    "the shell": ("#keymenu .menu-shell", ".with-icon", ".icon", None),       # in the line under everything
    "a closed tab": (".tab-diff", ".tab-text", None, None),
    "the pages' word": ("#tabs .tab-pages", ".tab-text", None, ".counts"),
    "a page": (".popup-menu [role=\"menuitem\"]", None, ".icon", None),
}
WORD = "the pages' word"                                                      # its press opens the menu of the pages
BANDS = ("a session", "a heading", "a group", "a folder", "a file")          # the lines of the bar
STILL = {"the open session": "#sessions .row.selected", "the open file": "#files .tree-line.open-row"}
LOOK = """(([sel, name, sign, tells]) => { const e = [...document.querySelectorAll(sel)].find((x) => x.getClientRects().length);
  if (!e) return null; const part = (s) => (s ? e.querySelector(s) : null), css = (x) => (x ? getComputedStyle(x) : null);
  const box = (x) => { const r = x.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }, r = e.getBoundingClientRect();
  const size = (x, look) => { const more = x.querySelector('.cells-grown');  // of cells: its larger drawing in its place
    return more && getComputedStyle(more).display !== 'none' ? 'matrix(1.15, 0, 0, 1.15, 0, 0)' : look.transform; };
  const quiet = css(part(tells)), own = css(e), first = css(part(name)), mark = css(part(sign));
  return {at: [r.left + Math.min(r.width / 2, 60), r.top + r.height / 2], name: first && first.color, sign: mark && [mark.color, size(part(sign), mark)],
    tells: quiet && [quiet.color, quiet.transform], ground: own.backgroundColor, lines: [own.outlineStyle, own.outlineColor],
    boxes: [...document.querySelectorAll('#sessions .row, .group-line, .tree-line, .section-head, #tabs, .tab, '
      + '#keymenu, #topbar .ctl')].map(box)}; })"""
INK = """((names) => names.map((n) => { const e = document.createElement('i'); e.style.color = `var(${n})`; document.body.append(e);
  const c = getComputedStyle(e).color; e.remove(); return c; }))(['--touch', '--text'])"""  # as the page computes them
LARGER, OWN = "matrix(1.15, 0, 0, 1.15, 0, 0)", ("none", "matrix(1, 0, 0, 1, 0, 0)")  # a sign's sizes
TARGETS = """([...document.querySelectorAll('#sessions .row.selected :is(.row-pin, .row-act, .row-move)')].map((e) => {
  const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, on = (h, v) =>
    e.contains(document.elementFromPoint(x + h, y + v)), long = (h, v) => [...Array(41).keys()].filter((n) =>
    on(h * (n - 20), v * (n - 20))).length; return [e.className, long(1, 0), long(0, 1)]; }))"""  # px that take its press


async def held(page, sel: str) -> None:
    """The first shown element of `sel` looks as under the pointer and pressed; nothing is pressed really."""
    await page.eval(f"(document.querySelectorAll('[data-tried]').forEach((e) => delete e.dataset.tried), "
                    f"[...document.querySelectorAll({json.dumps(sel)})].find((e) => e.getClientRects().length).dataset.tried = 1)")
    root = (await page.send("DOM.getDocument", {}))["root"]["nodeId"]        # the page as the protocol names it
    node = (await page.send("DOM.querySelector", {"nodeId": root, "selector": "[data-tried]"}))["nodeId"]
    await page.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": ["hover", "active"]})
    page.held = node                                                         # let go by `let_go`


async def let_go(page) -> None:
    """The element of `held` as it is."""
    await page.send("CSS.forcePseudoState", {"nodeId": page.held, "forcedPseudoClasses": []})


async def three(page, kind: tuple, press: bool = True) -> dict:
    """One kind at rest, under the pointer, pressed."""
    call = f"{LOOK}({json.dumps(kind)})"                                     # its look now
    await move(page, *AWAY); await settle(0.2); seen = {"rest": await page.eval(call)}  # alone
    if seen["rest"] is None:                                                 # not on this page
        return {}
    await move(page, *seen["rest"]["at"]); await settle(0.25); seen["on"] = await page.eval(call)  # a real pointer
    if press:
        await held(page, kind[0]); await settle(0.25); seen["down"] = await page.eval(call); await let_go(page)
    return seen


async def ready(person) -> None:
    """The list under headings with one group in it, a session with pages in the pane, a file open."""
    page = person.page
    await unfolded(person, GUIDE)                                            # its files, its pages
    for first in await pushed(page):                                         # a group where one can be made
        if first != GUIDE:
            await group(page, first, name="Release"); break
    await until(page, "!!document.querySelector('#files .tree-line[data-path=\"README.md\"]')", 15)
    await page.eval("(document.querySelector('#files .tree-line.dir[data-path=\"docs\"]').click(), 1)")
    await until(page, "!!document.querySelector('#files .tree-line[data-path=\"docs/style.md\"]')")  # a file in it
    await page.eval("(document.querySelector('#files .tree-line[data-path=\"README.md\"]').click(), 1)")
    await until(page, "!!document.querySelector('#files .tree-line.open-row')")
    await settle(0.6)                                                        # the line over the session, fitted beside it


async def checks(person, _app) -> dict:
    """Every value read once."""
    page, seen = person.page, {}
    await ready(person); await page.send("DOM.enable", {}); await page.send("CSS.enable", {})
    for palette in ("haides", "haides-light"):                               # one dark, the one whose teal moves
        await command(page, "palette", {"name": palette})
        await until(page, f"window.__ade.state().settings.values.palette === {json.dumps(palette)}")
        one = seen[palette] = {"ink": await page.eval(INK), "kinds": {}}
        assert (await command(page, "setting", {"name": "by_cli", "value": "off"}))["ok"]  # rows with their CLIs' signs
        await until(page, "!!document.querySelector('#sessions .row .cli-sign')")
        one["kinds"]["a session"] = await three(page, KINDS["a session"])
        assert (await command(page, "setting", {"name": "by_cli", "value": "on"}))["ok"]  # then under headings
        await until(page, "document.querySelectorAll('#sessions .group-line').length > 2")
        for name, kind in list(KINDS.items())[1:]:                           # one after the other
            if name == "a page":                                             # its menu, opened by a real press
                x, y = one["kinds"][WORD]["rest"]["at"]
                for what in ("mouseMoved", "mousePressed", "mouseReleased"):
                    await page.send("Input.dispatchMouseEvent", {"type": what, "x": x, "y": y, **(
                        {} if what == "mouseMoved" else {"button": "left", "clickCount": 1})})
                await until(page, "!!document.querySelector('.popup-menu [role=\"menuitem\"]')")
                await move(page, *AWAY); await settle(0.25)
                one["open"] = await page.eval(f"{LOOK}({json.dumps(KINDS[WORD])})")
            one["kinds"][name] = await three(page, kind)
        await person.key("Escape"); await settle(0.2)                        # the menu closed
        one["still"] = {name: await three(page, (sel, ".name", ".icon", None), False) for name, sel in STILL.items()}
        await person.shot(f"pointer-{palette}")                              # for the eye
    await less_motion(page, True)                                            # the desktop's wish
    seen["calm"] = await three(page, KINDS["the new session's +"], False); await less_motion(page, False)
    await move(page, *AWAY); await to_list(page)                  # the person is on the keys
    await page.eval(f"(document.querySelector({json.dumps(KINDS[WORD][0])}).focus({{focusVisible: true}}), 1)"); await settle(0.25)
    seen["tab"] = await page.eval("((c) => [c.outlineStyle, c.outlineWidth, c.outlineColor])(getComputedStyle(document.activeElement))")
    await to_list(page); await person.key("m"); await settle(0.3); seen["targets"] = await page.eval(TARGETS)
    seen["ink"] = seen["haides-light"]["ink"]                                # the palette now
    return seen


def test_what_a_press_acts_on_answers_as_one_thing(tmp_path, request):
    """One table for the three lists and what stands beside them."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen)[:200000]}")                              # before any is judged
    for palette in ("haides", "haides-light"):
        (touch, text), kinds = seen[palette]["ink"], seen[palette]["kinds"]  # the two colours; each kind
        # Catches: a kind that the page does not draw any more (nothing would be judged).
        assert [name for name, one in kinds.items() if not one] == [], palette
        for name, one in kinds.items():
            rest, on, down, at = one["rest"], one["on"], one["down"], (palette, name)
            # Catches: a list whose name stays grey while its sign is teal; a kind with a colour of its own.
            assert on["name"] in (None, touch) and down["name"] == on["name"] and rest["name"] != touch, at
            assert bool(rest["sign"]) == bool(KINDS[name][2]), at            # Catches: a sign that is not drawn
            if rest["sign"]:                                                 # Catches: no growth, or one while pressed
                assert on["sign"] == [touch, LARGER] and rest["sign"][0] != touch, (at, on["sign"], touch)
                assert down["sign"][0] == touch and down["sign"][1] in OWN and rest["sign"][1] in OWN, (at, down["sign"])
            # Catches: a dot, a number or a fold arrow that is lit with the name; a box that moves.
            assert on["tells"] == rest["tells"] and on["boxes"] == rest["boxes"], at
        # Catches: a heading or a group with a ground of its own, or none.
        assert len({kinds[name]["on"]["ground"] for name in BANDS}) == 1, palette
        assert all(kinds[name]["on"]["ground"] != kinds[name]["rest"]["ground"] for name in BANDS), palette
        for name, one in seen[palette]["still"].items():                     # Catches: the open one answering
            assert one["on"] == one["rest"], (palette, name)
        assert seen[palette]["open"]["name"] == text, palette                # Catches: teal twice while a menu is open
    assert seen["calm"]["on"]["sign"][1] in OWN                              # Catches: growth for who asked for none
    assert seen["tab"] == ["solid", "1px", seen["ink"][0]], seen["tab"]      # Catches: the keys' place told by a hue
    # Catches: a press on 18 × 16, or two arrows of which one takes the other's place.
    assert len(seen["targets"]) == 4 and all(min(one[1:]) >= 24 for one in seen["targets"]), seen["targets"]
