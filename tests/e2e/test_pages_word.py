"""The word of the pages a session published, on the line over it (`js/artifacts`), in headless Chrome at 1440x900 on the
fake app.

1. Scene `bar_pass`: «Artifacts 40» right after the tabs, in their type, its number dim; not there for a session with no
   page, and nothing keeps its place. Every frame of a switch there and back shows the word of the session in front or no
   word: never another number, a zero or a sign. With a panel or a view in the pane, and with the session alone, it is not
   drawn.
2. Its menu, by mouse and by keys: under the word, the two left edges on one line, ten lines high, forty in it; ↑ ↓ bring
   the lit one into view; Esc closes it and the keys go back to the word, a second Esc gives them to the session; Shift+Tab
   in the list reaches the word, → and ← on the tabs never do. A press and ↵ open the page once and close the menu.
3. A link the app refuses is said on the message line.
4. The short form: the icon and the number in a window under 1000 px, and where the session's name would keep fewer than
   12 letters; its hint and what a reader hears stay whole.
5. Scenes `whole` and `five_accounts`: there for Claude Code's session, not for a session of any other CLI.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pages_word.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # a chord's modifier
from tests.e2e.pages_menu import LINE, MENU, SAID, TITLES, URLS, WORD, open_pages, pages_drawn, press_page  # the word
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_files import opened_address                              # what the browser was handed
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MANY, NONE, GUIDE = "00000002", "00000001", "0000000d"                       # forty pages; no page; the guide, seven
OTHERS = ("codex/00000007", "your-cli/00000005")                             # sessions of two other CLIs
LOOK = f"""(() => {{ const w = document.querySelector('{WORD}'), t = document.querySelector('.tab-shell');
  const css = (e) => {{ const c = getComputedStyle(e); return [c.fontSize, c.fontWeight, c.color, c.fontFamily]; }};
  const r = w.getBoundingClientRect(), shell = t.getBoundingClientRect(), ink = document.createElement('i');
  ink.style.color = 'var(--dim)'; document.body.append(ink); const dim = getComputedStyle(ink).color; ink.remove();
  return {{word: css(w), tab: css(t), number: getComputedStyle(w.querySelector('.counts')).color === dim,
    after: r.left >= shell.right, gap: r.left - shell.right, tabs: document.getElementById('tab-row').contains(w),
    middle: Math.abs(r.top + r.height / 2 - shell.top - shell.height / 2)}}; }})()"""  # beside the Shell tab
FRAMES = f"""(() => {{ window.__seen = []; const look = () => {{ const now = {SAID};
  if (window.__seen.at(-1) !== now) window.__seen.push(now); window.__raf = requestAnimationFrame(look); }}; look(); return 1; }})()"""
SEEN = "(cancelAnimationFrame(window.__raf), window.__seen)"                 # what the word was, each change once
BOX = f"""(() => {{ const m = document.querySelector('{MENU}'), w = document.querySelector('{WORD}').getBoundingClientRect();
  const lines = m ? [...m.querySelectorAll('.popup-line')] : []; if (!lines.length) return null;
  const r = m.getBoundingClientRect();
  const lit = lines.findIndex((e) => e.classList.contains('lit')), at = lit < 0 ? null : lines[lit].getBoundingClientRect();
  return {{left: r.left - w.left, under: r.top >= w.bottom, whole: lines.filter((e) => e.getBoundingClientRect().bottom <= r.bottom).length, bar: m.offsetWidth - m.clientWidth,
    count: lines.length, scrolls: m.scrollHeight > m.clientHeight, lit, seen: !at || (at.top >= r.top && at.bottom <= r.bottom),
    icons: lines[0].querySelectorAll('svg.icon').length}}; }})()"""          # the menu against the word
KEYS = """(() => { const e = document.activeElement; return e.closest('#term') ? 'session' : e.id
  || (e.classList.contains('tab-pages') ? 'the pages' : e.className); })()"""  # who has the keys
TOLD = """(async (change) => { const { getState, setState } = await import('./js/store.js'), real = getState();
  setState(change(real)); const said = %s; setState(real); return said; })""" % SAID  # another state, for one turn
MESSAGE = "document.querySelector('#keymenu .said').textContent"             # the message line
SHORT = f"document.querySelector('{WORD}').classList.contains('short')"      # the icon in the word's place
HEARD = f"(e => [e.title, e.getAttribute('aria-label')])(document.querySelector('{WORD}'))"  # the hint; the name


async def chosen(page, key: str) -> None:
    """The session `key` in front."""
    await command(page, "select", {"session": key})
    await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}")


async def comes_and_goes(person, _app) -> dict:
    """The word beside the tabs, every frame of two switches, then what covers it."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, MANY); await pages_drawn(page, 40); await settle()  # its word
    seen["look"] = await page.eval(LOOK); await person.shot("pages-01-word")
    await page.eval(FRAMES)                                                  # from here, every frame
    await chosen(page, NONE); await settle(1); await chosen(page, MANY); await pages_drawn(page, 40)
    await settle(0.5); seen["frames"] = await page.eval(SEEN)
    seen["reading"] = await page.eval(f"{TOLD}((s) => ({{...s, panels: {{...s.panels, pending: ['artifacts']}}}}))")
    seen["one"] = await page.eval(f"{TOLD}((s) => ({{...s, panels: {{...s.panels, artifacts: s.panels.artifacts.slice(0, 1)}}}}))")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"); await settle()
    seen["panel"] = await page.eval(SAID); await person.key("Escape"); await settle()  # New session over the pane
    seen["again"] = await page.eval(SAID)
    await command(page, "fold"); await until(page, "document.getElementById('bar').hidden"); await settle()
    seen["alone"] = await page.eval(SAID)                                    # the session alone
    return seen


def test_the_word_comes_and_goes_with_the_pages_and_never_blinks(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bar_pass",), comes_and_goes)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    look = seen["look"]                                                      # beside the tab
    # Catches: a word in another type, colour or line than the tabs; a number as loud as the word; a fourth tab.
    assert look["word"] == look["tab"] and look["number"] and look["middle"] <= 0.5 and not look["tabs"], look
    assert look["after"] and 0 <= look["gap"] <= 40, look
    # Catches: the pages of the session before, a zero, or a word that goes and comes back, at a switch.
    assert seen["frames"] == ["Artifacts 40", None, "Artifacts 40"]
    assert seen["reading"] is None and seen["one"] == "Artifacts 1"
    # Catches: the word over a panel, or over the session alone.
    assert seen["panel"] is None and seen["again"] == "Artifacts 40" and seen["alone"] is None


async def by_hand(person, app) -> dict:
    """The menu by a press, then by keys; a page opened each way; the failure."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, MANY); await pages_drawn(page, 40)                # its word
    await open_pages(person)                                                 # a press on it
    seen["mouse"] = await page.eval(BOX); seen["titles"] = await page.eval(TITLES); seen["urls"] = await page.eval(URLS)
    seen["hint"] = await page.eval(f"document.querySelector('{LINE}').title"); await person.shot("pages-02-menu")
    await press_page(person, 1); seen["pressed"] = await opened_address(app); await settle()
    seen["closed"] = await page.eval(BOX)                                    # with the press
    await page.eval("(document.getElementById('sessions').focus(), 1)")      # the keys in the list
    await person.key("Tab", SHIFT); seen["reached"] = await page.eval(KEYS)
    await person.key("Enter"); await until(page, f"!!document.querySelector('{LINE}')"); await settle()
    seen["keys"] = await page.eval(BOX)                                      # its first line lit
    for _ in range(14): await person.key("ArrowDown")                        # past the tenth
    await settle(); seen["down"] = await page.eval(BOX); await person.shot("pages-03-far-down")
    await person.key("Escape"); await settle(); seen["esc"] = [await page.eval(BOX), await page.eval(KEYS)]
    await person.key("Enter"); await until(page, f"!!document.querySelector('{LINE}')")
    await person.key("ArrowDown"); await person.key("Enter")                 # its second page
    seen["entered"] = await opened_address(app); await settle(); seen["after"] = [await page.eval(BOX), await page.eval(KEYS)]
    await person.key("Escape"); await settle(); seen["out"] = await page.eval(KEYS)  # to the session
    await page.eval("(document.querySelector('.tab-shell').focus(), 1)"); arrows = set()  # the last tab
    for _ in range(4): await person.key("ArrowRight"); await settle(0.15); arrows.add(await page.eval(KEYS))
    seen["arrows"] = sorted(arrows)
    await page.eval("""(async () => { const { getState, setState } = await import('./js/store.js'), s = getState();
      setState({...s, panels: {...s.panels, artifacts: [{...s.panels.artifacts[0], url: './not-there.md'}]}}); })()""")
    await open_pages(person); await press_page(person)                       # a link that names nothing
    seen["failed"] = await until(page, f"{MESSAGE}.includes('not-there.md') && {MESSAGE}")
    return seen


def test_its_menu_by_mouse_and_by_keys_and_what_fails_is_said(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bar_pass",), by_hand)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    menu = seen["mouse"]                                                     # as a press opened it
    # Catches: a menu that stands elsewhere than under the word, taller than ten lines, with no way to the eleventh, a
    # native scroll bar in it, a line lit under the pointer's back, or a line without its two icons.
    assert abs(menu["left"]) <= 0.5 and menu["under"] and menu["count"] == 40 and menu["scrolls"], menu
    assert menu["whole"] == 10 and menu["bar"] <= 2 and menu["lit"] == -1 and menu["icons"] == 2, menu
    assert len(set(seen["titles"])) == 40 and seen["hint"] == f"Opens the page in your browser: {seen['urls'][0]}"
    # Catches: another page opened than the one chosen, or a menu that stays.
    assert seen["pressed"] == seen["entered"] == seen["urls"][1] and seen["closed"] is None
    # Catches: a word the keys do not reach; a lit line out of sight; the keys lost at Esc.
    assert seen["reached"] == "the pages" and seen["keys"]["lit"] == 0
    assert seen["down"]["lit"] == 14 and seen["down"]["seen"], seen["down"]
    assert seen["esc"] == seen["after"] == [None, "the pages"] and seen["out"] == "session"
    assert "the pages" not in seen["arrows"]                                 # it is no tab
    assert "not-there.md" in seen["failed"]                                  # never a silence


async def in_little_room(person, _app) -> dict:
    """The word's two forms by the window and by the name's letters; the other CLIs' sessions."""
    page, seen = person.page, {"wide": {}, "others": []}                     # the page; what was found
    await unfolded(person, GUIDE); await pages_drawn(page, 7)                # its word
    await command(page, "widths", {"bar": 240})                              # so narrow that the window alone decides
    for wide in (1200, 1000, 999, 800, 1200):                                # there and back
        await page.viewport(wide, 860); await settle(0.5)
        seen["wide"][str(wide)] = [await page.eval(SHORT), await page.eval(SAID), await page.eval(HEARD)]
        await person.shot(f"pages-04-{wide}")
    await command(page, "open-file", {"path": "README.md"}); await settle(1)  # the file beside: the line is full
    seen["narrow"] = [await page.eval(SHORT), await page.eval(SAID)]; await person.shot("pages-05-narrow-line")
    for key in OTHERS:                                                       # sessions with no page to show
        await chosen(page, key); await settle(0.6); seen["others"].append(await page.eval(SAID))
    return seen


def test_the_short_form_and_the_sessions_of_other_clis(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.five_accounts"), in_little_room)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    said = ["7 artifacts: the pages this session published", "Artifacts, 7"]  # in both forms
    # Catches: a word kept where the line is short, a form that does not come back, a number that says nothing.
    assert seen["wide"] == {"1200": [False, "Artifacts 7", said], "1000": [False, "Artifacts 7", said],
                            "999": [True, "7", said], "800": [True, "7", said]}
    assert seen["narrow"] == [True, "7"]                                     # by the name's letters alone
    assert seen["others"] == [None] * len(OTHERS)                            # asked of their source
