"""The question of a closing window (`ade/web/js/closing.js`), in headless Chrome on the fake app (scene `whole`). A
stand-in `adeHost` put before the page's scripts asks as the app's window does and keeps each answer. What closing would
end is written into every state as it arrives, so that each number and each word can be drawn without a session; the
sessions themselves, and the window, are `shell/test/e2e`'s and `tests/usecases/test_closing.py`'s. No session is started.

C1. Nothing to lose, no key or an empty list: the answer is `go`, nothing is drawn, the keys stay where they were.
C2. Two sessions: the box where the switcher's stands, the title, a line for each, the word of each (orange for the one
    that needs you alone), `shown` said once; the keys on «keep it open», the one button drawn filled; no line of the page
    in the accent, the pane's card not painted, the key menu's `esc keep it open`. To a reader: an alert dialog named by
    the title, described by the lines, both buttons with their names.
C3. Esc: `stay`, the box gone, the keys back where they were. ↵ on the first button: the same. Tab, →: the other one has
    the keys and is filled, ↵ there: `go`. A press on each does what its key does; a press elsewhere is `stay`, and
    selects nothing.
C4. While it stands no key reaches the session, the key map or a panel; a chord with Ctrl is left to the window.
C5. A push: other words drawn, the same words not written again; nothing left to lose: the box goes, `stay`.
C6. Another box open, the switcher and a menu: closed first, and the keys go back where they were before it.
C7. Eight sessions: five names and `and 3 more`. One session: «1 session stops». A long name is cut, its word is whole.
C9. The one that leads the others stops leading: said apart from those that stop, alone or beside them.
C8. A page that has no state yet when it is asked answers with its first.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_closing_page.py [--shots DIR]
"""
import json                                                                  # lists into the page

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # a chord's modifier
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import heard                                      # what a reader is given
from tests.e2e.sessions_menu_page import press as right_press                # a right press on an element
from tests.e2e.settings_page import click                                    # a real press in the middle of an element
from tests.e2e.switcher_page import SHUT, chord                              # the switcher, and its chord
from tests.e2e.test_edit_mode import SENT, TAKE                              # the commands the page sent
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # a row whose terminal echoes what is typed
HOST = """(() => { const parse = JSON.parse; window.__said = [];
  window.adeHost = { chooseFolder: () => Promise.resolve({ path: null }), onClosing: (ask) => { window.__ask = ask; },
    closing: (word) => { window.__said.push(word); return Promise.resolve(true); } };
  JSON.parse = (...given) => { const v = parse(...given); if (v && v.type === 'state') {
    if (window.__late) { window.__late = false; window.__early = window.__ade === undefined || !window.__ade.state();
      window.__ask(); }
    if (window.__lost) v.state.closing = window.__lost; } return v; }; })()"""  # the window; what would be lost
LOSE = """(async (lost) => { const { getState, setState } = await import('./js/store.js');
  window.__lost = lost; setState({ ...getState(), closing: lost }); return 1; })"""  # from now on, and pushed
ASK = "(window.__ask(), 1)"                                                  # the person's own closing
SAID = "window.__said.splice(0)"                                             # the answers since the last read
BOX = """(() => { const b = document.querySelector('#app > .closing'); if (!b || b.hidden) return null;
  const all = (q) => [...b.querySelectorAll(q)], r = b.getBoundingClientRect(), has = document.activeElement;
  return { title: b.querySelector('.closing-title').textContent, rows: all('.closing-row').map((e) => e.innerText
      .replace(/\\s+/g, ' ').trim()), orange: all('.closing-words.orange').map((e) => e.textContent),
    filled: all('.act.on').map((e) => e.textContent), keys: b.contains(has) ? has.textContent : null,
    box: [r.left, r.top, r.width].map(Math.round), lit: document.querySelectorAll('[data-keys-line]:not(.closing)').length,
    border: [...new Set(['Top', 'Right', 'Bottom', 'Left'].map((s) => getComputedStyle(b)[`border${s}Color`]))],
    accent: getComputedStyle(document.querySelector('#sessions .dot.alive')).color,
    middle: [r.left + r.width / 2 - innerWidth / 2, r.top + r.height / 2 - innerHeight / 2].map(Math.abs),
    back: getComputedStyle(b.parentElement, '::after').backgroundColor, under: document.elementFromPoint(40, 200).id };
  })()"""                                                                    # as drawn
GONE = "(b => !!b && b.hidden)(document.querySelector('#app > .closing'))"   # built, and not shown
FOCUS = """(a => !a || a === document.body ? 'page' : a.closest('#term') ? 'term' : a.closest('.closing') ? 'box'
  : a.closest('#sessions') ? 'list' : a.className || a.tagName)(document.activeElement)"""  # who has the keys
MENU = "document.querySelector('#keymenu .menu-keys').innerText.replace(/\\s+/g, ' ').trim()"  # the key menu
CUT = """(() => { const e = document.querySelector('.closing-name'), w = document.querySelector('.closing-words');
  const row = e.parentElement.getBoundingClientRect(), its = w.getBoundingClientRect();
  return [e.scrollWidth > e.clientWidth, w.scrollWidth <= w.clientWidth, its.right <= row.right + 0.5,
    e.getBoundingClientRect().right <= its.left]; })()"""                    # a name too long for its line
TWO = [{"name": "fix the tests", "words": "working", "orange": False},
       {"name": "write the notes", "words": "needs you", "orange": True}]    # the binding picture's
EIGHT = [*TWO, {"name": "a dark look for the charts", "words": "working", "orange": False},
         {"name": "compare the two parsers", "words": "has unsent text", "orange": False},
         {"name": "release notes for march", "words": "working", "orange": False},
         *({"name": f"one more {n}", "words": "open", "orange": False} for n in range(3))]  # and three with no line

LEADS = {"name": "plan the release", "words": "leads the others, 3 orders out", "orange": False, "leads": True}


async def with_window(person, late: bool = False) -> None:
    """The page again, in a window that asks; `late`: asked as its first state arrives, before anything is drawn."""
    page = person.page                                                       # page 1
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": HOST})  # before the page's scripts
    if late:                                                                 # only for this start
        await page.send("Page.addScriptToEvaluateOnNewDocument", {
            "source": f"window.__late = true; window.__lost = {json.dumps(TWO)};"})
    await page.eval("(document.documentElement.dataset.old = '1')")          # the document that goes
    await page.send("Page.reload")
    await until(page, "(d => !!d && !d.dataset.old && d.dataset.state === 'ready')(document.documentElement)", 20)


async def asks(page, lost: list) -> dict:
    """These would be lost, and the window asks: the box as drawn."""
    await page.eval(f"{LOSE}({json.dumps(lost)})")                           # pushed
    await page.eval(ASK)
    return await until(page, BOX, 5)                                         # drawn


async def drawn(person, _app) -> dict:
    """C1, C2, C7: what is drawn."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_window(person); await unfolded(person)                        # the list, its keys; the start card
    seen["none"] = [await page.eval(ASK), await page.eval(SAID), await page.eval(GONE)]  # C1: no key at all
    await page.eval(f"{LOSE}([])"); await page.eval(ASK)                     # an empty list
    seen["empty"] = [await page.eval(SAID), await page.eval(GONE), await page.eval(FOCUS)]
    seen["two"] = await asks(page, TWO)                                      # C2
    seen["told"], seen["menu"] = await page.eval(SAID), await page.eval(MENU)
    seen["card"] = await page.eval("getComputedStyle(document.querySelector('.pane-card')).visibility")
    seen["heard"] = [await heard(page, q) for q in (".closing", ".closing .act")]  # to a reader
    await person.shot("closing-dark")
    seen["eight"] = await asks(page, EIGHT); await person.shot("closing-dark-many")  # C7
    seen["one"] = (await asks(page, TWO[:1]))["title"]
    seen["leads"] = [(await asks(page, [*some, LEADS]))["title"] for some in ([], TWO[:1], TWO)]  # C9
    seen["leads line"] = (await page.eval(BOX))["rows"][-1]; await person.shot("closing-leads")
    await asks(page, [{**TWO[0], "name": "a session whose name runs on well past the end of the box it stands in"}])
    seen["cut"] = await page.eval(CUT); await person.shot("closing-long-name")
    await person.key("Escape")
    seen["back after"] = await until(page, "(v => v === 'hidden' && v)(getComputedStyle(document.getElementById('app'), '::after').visibility)")
    assert (await command(page, "palette", {"name": "haides-light"}))["ok"]  # the light palette
    await until(page, "window.__ade.state().settings.values.palette === 'haides-light'")
    seen["light"] = await asks(page, TWO); await person.shot("closing-light")
    return seen


async def answered(person, _app) -> dict:
    """C3, C4: each way out, and the keys that do nothing."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_window(person); await unfolded(person, GUIDE)                 # the keys in a session's terminal
    await until(page, f"{FOCUS} === 'term'", 15); await person.type("ab")
    await until(page, "window.__ade.screen().includes('ab')"); await page.eval(SENT)  # commands kept from here
    ways = {"esc": ["Escape"], "enter": ["Enter"], "tab": ["Tab", "Enter"], "right": ["ArrowRight", "Enter"],
            "round": ["Tab", "Tab", "Enter"], "back": ["ArrowRight", "ArrowLeft", "Enter"]}  # C3, by keys
    for name, keys in ways.items():
        await asks(page, TWO); await page.eval(SAID)                         # `shown`, read already
        for key in keys[:-1]:
            await person.key(key)
        filled = await page.eval(BOX)                                        # before the last key
        await person.key(keys[-1])
        seen[name] = [filled["filled"], filled["keys"], await page.eval(SAID), await page.eval(GONE), await page.eval(FOCUS)]
    for name, at in (("press keep", ".closing .act:first-child"), ("press close", ".closing .act:last-child")):
        await asks(page, TWO); await page.eval(SAID); await click(person, at)  # by presses
        seen[name] = [await page.eval(SAID), await page.eval(GONE), await page.eval(FOCUS)]
    await asks(page, TWO); await page.eval(SAID); await page.eval(TAKE)
    await click(person, "#sessions .row:first-child"); await settle(0.4)     # elsewhere: on another session
    seen["press elsewhere"] = [await page.eval(SAID), await page.eval(GONE), await page.eval(FOCUS), await page.eval(TAKE),
                               await page.eval("window.__ade.state().view.selected")]
    await asks(page, TWO); await page.eval(SAID)                             # C4
    screen = await page.eval("window.__ade.screen()")
    await person.type("qn?1d"); await person.key("ArrowDown"); await person.key("ArrowUp"); await person.key("q", CTRL)
    await settle(0.4)
    seen["other keys"] = [await page.eval(SAID), await page.eval(TAKE), (await page.eval(BOX))["keys"],
                          await page.eval("window.__ade.screen()") == screen]
    await person.key("Escape"); await person.type("cd")                      # the session's again
    seen["typed after"] = await until(page, "window.__ade.screen().includes('abcd')")
    return seen


async def pushed(person, _app) -> dict:
    """C5, C6: a push while it stands; the other boxes."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_window(person); await unfolded(person)
    await asks(page, TWO); await page.eval(SAID)
    await page.eval("(new MutationObserver((all) => { window.__wrote = (window.__wrote || 0) + all.length; })"
                    ".observe(document.querySelector('.closing'), {subtree: true, childList: true, characterData: true}), 1)")
    await page.eval(f"{LOSE}({json.dumps(TWO)})"); seen["same"] = await page.eval("window.__wrote || 0")  # read aloud once
    await page.eval(f"{LOSE}({json.dumps(TWO[1:])})"); seen["fewer"] = await page.eval(BOX)
    seen["quiet"] = await page.eval(SAID)                                    # nothing is answered twice
    await page.eval(f"{LOSE}([])")                                           # the last one came to rest
    seen["none left"] = [await page.eval(SAID), await page.eval(GONE), await page.eval(FOCUS)]
    await page.eval("(document.activeElement.blur(), 1)")                    # C6: the keys on the page
    await chord(page); await until(page, f"!({SHUT})")                       # the switcher
    await asks(page, TWO)
    seen["switcher"] = [await page.eval(SHUT), (await page.eval(BOX))["keys"]]
    await person.key("Escape"); seen["after the switcher"] = await page.eval(FOCUS)
    await right_press(person, f'#sessions .row[data-key="{GUIDE}"]'); await until(page, "!!document.querySelector('.popup-line')")
    await asks(page, TWO)
    seen["menu"] = [await page.eval("!!document.querySelector('.popup-line')"), (await page.eval(BOX))["keys"]]
    await person.key("Escape")
    seen["after the menu"] = [(await page.eval(SAID))[-1:], await page.eval(GONE)]
    return seen


async def before_a_state(person, _app) -> dict:
    """C8."""
    page = person.page                                                       # page 1
    await with_window(person, late=True)
    return {"early": await page.eval("window.__early"), "box": await until(page, BOX, 5), "said": await page.eval(SAID)}


def test_what_is_drawn_and_said(tmp_path, request):
    """C1, C2, C7."""
    # Catches: a question with nothing to lose; a wrong number, a wrong word, or orange for work; a box a reader is told
    # nothing of; a name that pushes its word out of the box.
    seen = run_pair(tmp_path, request, ("whole",), drawn)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["none"] == [1, ["go"], True] and seen["empty"] == [["go"], True, "list"]
    two = seen["two"]
    assert two["title"] == "Close HAIDES? 2 sessions stop"
    assert two["rows"] == ["fix the tests working", "write the notes needs you"] and two["orange"] == ["needs you"]
    assert two["filled"] == ["keep it open"] and two["keys"] == "keep it open" and seen["told"] == ["shown"]
    assert two["box"][2] == 416 and max(two["middle"]) <= 0.5                # the switcher's width, in the window's middle
    assert two["lit"] == 0 and two["border"] == [two["accent"]]              # the one line where the keys are, all round
    assert two["back"].endswith("0.45)") and two["under"] == "app"           # the page steps back, and nothing in it answers
    assert seen["back after"] == "hidden"
    assert seen["card"] == "hidden" and seen["menu"] == "esc keep it open"
    (box,), (keep, close) = seen["heard"]
    assert (box["role"], box["name"], box["modal"]) == ("alertdialog", two["title"], True)
    assert box["more"] == "fix the tests working write the notes needs you"  # with a pause between them
    assert [(one["role"], one["name"]) for one in (keep, close)] == [("button", "keep it open"), ("button", "close")]
    assert keep.get("focused") and not close.get("focused")
    assert seen["eight"]["title"] == "Close HAIDES? 8 sessions stop"
    assert seen["eight"]["rows"] == ["fix the tests working", "write the notes needs you", "a dark look for the charts working",
                                     "compare the two parsers has unsent text", "release notes for march working", "and 3 more"]
    assert seen["one"] == "Close HAIDES? 1 session stops" and seen["cut"] == [True] * 4
    assert seen["leads"] == [f"Close HAIDES? {words}" for words in (                 # C9
        "1 session stops leading", "1 session stops and 1 stops leading", "2 sessions stop and 1 stops leading")]
    assert seen["leads line"] == "plan the release leads the others, 3 orders out"
    assert seen["light"]["rows"] == two["rows"]


def test_each_way_out_and_the_keys_that_do_nothing(tmp_path, request):
    """C3, C4."""
    # Catches: a window that closes for Esc or a press beside the box; keys that reach the session under it; a press that
    # goes through to the row below; the keys lost after an answer.
    seen = run_pair(tmp_path, request, ("whole",), answered)
    print(json.dumps(seen, ensure_ascii=False))
    keep, close = [["keep it open"], "keep it open"], [["close"], "close"]
    for name in ("esc", "enter", "round", "back"):
        assert seen[name] == [*keep, ["stay"], True, "term"], name
    for name in ("tab", "right"):
        assert seen[name] == [*close, ["go"], True, "term"], name
    assert seen["press keep"] == [["stay"], True, "term"] and seen["press close"] == [["go"], True, "term"]
    assert seen["press elsewhere"] == [["stay"], True, "term", [], GUIDE]
    assert seen["other keys"] == [[], [], "keep it open", True] and seen["typed after"]


def test_a_push_while_it_stands_and_the_other_boxes(tmp_path, request):
    """C5, C6."""
    # Catches: a box that names what is over; words read aloud at each push; two boxes, one over the other, with the keys
    # in the lower one.
    seen = run_pair(tmp_path, request, ("whole",), pushed)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["same"] == 0 and seen["fewer"]["title"] == "Close HAIDES? 1 session stops"
    assert seen["fewer"]["rows"] == ["write the notes needs you"] and seen["quiet"] == []
    assert seen["none left"] == [["stay"], True, "list"]
    assert seen["switcher"] == [True, "keep it open"] and seen["after the switcher"] == "page"
    assert seen["menu"] == [False, "keep it open"] and seen["after the menu"] == [["stay"], True]


def test_a_page_with_no_state_yet_answers_with_its_first(tmp_path, request):
    """C8."""
    # Catches: a window that closes over somebody's work because its page had only begun.
    seen = run_pair(tmp_path, request, ("whole",), before_a_state)
    assert seen["early"] and seen["box"]["title"] == "Close HAIDES? 2 sessions stop" and seen["said"] == ["shown"]
