"""The shell control in the key menu (chosen on pictures):
it left the top line, whose `#controls` held the fold control alone and now holds the HAIDES mark, the help control,
then the fold control (help at the top for whoever does not know the window yet), and stands at the key menu's right end before
«settings», drawn as «settings» is (its icon, then the word `shell`), in every state of the menu (the focus in the
list, in the terminal, in the drawer, the edit mode), its hint saying what it does and the chord that does the same.
A press runs what the chord runs (`keys.run("shell")`): the press itself moves no focus, and only after the command's
answer does the focus go into the drawer (a shell running) or back to the session's terminal. Where the menu is not
drawn (hidden by the setting `quick_commands`, or the session alone) the control is not drawn either; the chord still works,
and the bottom edge's peek shows the whole menu, the control in it. In headless Chrome on the fake app (the default
fixture with the scene `shell`: the drawer's stand-in is `cat -v`); no session is started.
The rest at the lower edge is made at x 300, far from the corner's arrow: there the edge itself brings the menu back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_shell.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, press, release, settle             # a command; a press held apart; a pause
from tests.e2e.peek_page import gone, move, peeked, settled                  # the bottom edge's peek
from tests.e2e.shell_page import DRAWN, IN_SHELL, IN_TERM, RUNNING, attached  # the drawer's readings
from tests.e2e.test_shell_chord import chord                                 # a chord as the layout delivers it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE = "00000002"                                                             # a running row of the default fixture
HINT = "Show or hide the shell, as ctrl+` does"                              # the hint with the default key map's chord
RIGHT = """(() => { const r = document.querySelector('#keymenu .menu-right'), c = r.querySelector('.menu-shell');
  return {cells: [...r.children].map((e) => [...e.classList].filter((k) => k !== 'ctl').join(' ')),
    word: c.innerText.trim(), icon: !!c.querySelector('.with-icon > svg.icon'), title: c.title,
    label: c.getAttribute('aria-label'), drawn: c.getClientRects().length > 0,
    keys: document.querySelector('#keymenu .menu-keys').innerText.replace(/\\s+/g, ' ').trim(),
    controls: [...document.querySelectorAll('#controls .ctl')].map((e) => e.getAttribute('aria-label'))}; })()"""
CENTRE = "(e => [e.left + e.width / 2, e.top + e.height / 2])(document.querySelector('#keymenu .menu-shell').getBoundingClientRect())"
DRAWN_CTL = """(e => !!e && e.getClientRects().length > 0 && (r => r.top >= 0 && r.bottom <= innerHeight)(
  e.getBoundingClientRect()))(document.querySelector('#keymenu .menu-shell'))"""  # the control laid out, in sight
WATCH = """(() => { window.__focus = []; window.__answers = []; const drawer = document.getElementById('shell');
  for (const kind of ['focusin', 'focusout']) document.addEventListener(kind, () => window.__focus.push(
    [performance.now(), drawer.hidden]), true);
  const f = window.fetch; window.fetch = (url, opts) => { const p = f(url, opts); try { const b = JSON.parse(
    (opts && opts.body) || 'null'); if (b && b.name === 'shell') p.then(() => window.__answers.push(performance.now())); }
    catch (e) {} return p; }; return 1; })()"""                               # focus moves, the drawer then; the answers
MARK = """(window.__focus.length = 0, window.__answers.length = 0, window.__was = document.getElementById('shell').hidden,
  window.__down = performance.now(), 1)"""                                   # from now; the drawer as it is
BETWEEN = """(() => { const answer = window.__answers[0]; return {answers: window.__answers.length,
  moved: window.__focus.filter(([t, hidden]) => t >= window.__down && t < answer && hidden === window.__was).length}; })()"""
                                                                             # focus moves before it, and before the push
                                                                             # that hides the drawer: either comes first
MODE_KEYS = "↵ rename d hide p pin esc done"                           # the list's edit mode
TONE = """[getComputedStyle(document.querySelector('#keymenu .menu-shell')).color,
  getComputedStyle(document.querySelector('#keymenu')).color,
  document.querySelector('#keymenu .menu-shell').classList.contains('on')]"""  # its colour, the menu's, lit
FOCUS = f"({IN_TERM} ? 'terminal' : {IN_SHELL} ? 'shell' : null)"            # where the keys go: one of the two


async def states(person, _app) -> dict:
    """The right cell in the terminal, the drawer, the list and the edit mode."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the focus in the terminal
    seen["terminal"] = await until(page, f"(r => r.keys === 'ctrl+q quick commands help' && r)({RIGHT})")
    await page.eval("import('./js/shell.js').then((m) => (m.toggle(), 1))")  # the chord's path: the drawer
    await until(page, f"{DRAWN} && {RUNNING} && {IN_SHELL}", 15)             # the focus in the drawer
    seen["drawer"] = await until(page, f"(r => r.keys.includes('hide shell') && r)({RIGHT})")
    await person.key("q", CTRL)                                              # the reserved chord: the list
    seen["list"] = await until(page, f"(r => r.keys.startsWith('n new session') && r)({RIGHT})")
    await person.key("m")                                                    # the edit mode
    seen["edit"] = await until(page, f"(r => r.keys === {json.dumps(MODE_KEYS)} && r)({RIGHT})")
    await person.shot("menu-shell-edit-mode")
    return seen                                                              # for the assertions


def test_the_control_stands_alone_at_the_right_end_in_every_state_of_the_menu(tmp_path, request):
    """Alone at the right end (Settings stands in the top bar), with its hint, in each of the menu's four states;
    `#controls` holds the mark, help, then the fold."""
    seen = run_pair(tmp_path, request, ("shell",), states)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name in ("terminal", "drawer", "list", "edit"):                      # every state of the menu
        right = seen[name]                                                   # as drawn there
        # Catches: the control missing from one state of the menu, or another one beside it.
        assert (right["cells"], right["word"], right["icon"], right["drawn"]) == (
            ["menu-shell"], "shell", True, True), name
        # Catches: a hint without the chord, or the old label read by a check (`Shell`), or one left in the top line.
        assert (right["title"], right["label"]) == (HINT, HINT), name
        assert right["controls"] == ["Let this session lead the others", "Help: what each part does", "Session alone"], name  # the mark: the top bar


async def pressed(person, x: float, y: float) -> dict:
    """A real press on the control held apart from its release: where the focus is while down, then released."""
    page = person.page                                                       # page 1
    await page.eval(MARK)                                                    # the record from the press on
    await press(page, x, y)                                                  # down
    held = await page.eval(FOCUS)                                            # the focus while the button is down
    await release(page, x, y)                                                # up: a click
    return {"held": held}                                                    # read before the answer's effects


async def presses(person, _app) -> dict:
    """Two presses from the terminal: the drawer shown with the focus in it, then hidden with the focus back; the
    focus moves at neither press nor before the command's answer or what it did is there."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the focus in the terminal
    await page.eval(WATCH)                                                   # focus moves and answers recorded
    x, y = await page.eval(CENTRE)                                           # the control's middle
    seen["open"] = await pressed(person, x, y)                               # the first press
    seen["open"]["after"] = await until(page, f"{DRAWN} && {RUNNING} && {IN_SHELL}", 15)  # the drawer, the focus
    seen["open"]["between"] = await page.eval(BETWEEN)                       # nothing moved before the answer
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 720, "y": 300}); await settle(0.3)  # off it
    seen["open"]["tone"] = await page.eval(TONE)                             # the control and «settings», open
    await person.shot("menu-shell-drawer-open")
    seen["shut"] = await pressed(person, x, y)                               # the second press, the focus in the shell
    seen["shut"]["after"] = await until(page, f"!({DRAWN}) && {IN_TERM}")    # hidden, the focus back
    seen["shut"]["between"] = await page.eval(BETWEEN)                       # nothing moved before the answer
    return seen                                                              # for the assertions


def test_a_press_runs_the_chord_and_moves_no_focus_before_the_answer(tmp_path, request):
    """A press shows the drawer and a second hides it, as the chord does; the focus moves only after each answer, or with
    the drawer that goes; the control is never lit (its colour is «settings»' with the drawer open)."""
    seen = run_pair(tmp_path, request, ("shell",), presses)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a press that takes the focus (its `mousedown` not prevented) from the terminal or from the shell.
    assert (seen["open"]["held"], seen["shut"]["held"]) == ("terminal", "shell")
    # Catches: a focus moved before the command's answer (a control calling `js/shell` or the focus directly).
    assert seen["open"]["between"] == {"answers": 1, "moved": 0} and seen["shut"]["between"] == {"answers": 1, "moved": 0}
    # Catches: a press that does not do what the chord does (the drawer and the focus after the answer).
    assert seen["open"]["after"] and seen["shut"]["after"]
    shell, settings, lit = seen["open"]["tone"]                              # with the drawer open
    # Catches: a control lit while the drawer is shown (one tone, as the picture shows).
    assert shell == settings and lit is False


async def hidden_and_alone(person, _app) -> dict:
    """The menu hidden by the setting: no control, the chord works, the peek has it; the session alone likewise."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the manager, the focus in the terminal
    await command(page, "setting", {"name": "quick_commands", "value": "asked"})  # the person hides the menu
    await until(page, "document.getElementById('keymenu').hidden")           # hidden
    seen["hidden"] = await page.eval(DRAWN_CTL)                              # not drawn
    await chord(person, "us")                                                # Ctrl+` as a US layout gives it
    seen["chord"] = await until(page, f"{DRAWN} && {RUNNING} && {IN_SHELL}", 15)  # the drawer, the focus in it
    await move(page, 720, 450); await move(page, 300, 899)                   # a rest at the bottom edge, off the grip
    seen["peek"] = [await peeked(page, "bottom"), await settled(page, "bottom"), await page.eval(DRAWN_CTL)]
    await person.shot("menu-shell-peek-manager")
    await move(page, 720, 450); await gone(page, "bottom")                   # out of it
    await command(page, "setting", {"name": "quick_commands", "value": "always"})   # shown again
    await until(page, "!document.getElementById('keymenu').hidden")          # drawn
    await command(page, "fold")                                              # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    await settle(0.5)                                                        # laid out
    seen["alone"] = await page.eval(DRAWN_CTL)                               # not drawn
    await move(page, 720, 450); await move(page, 720, 899)                   # a rest at the bottom edge
    seen["alone_peek"] = [await peeked(page, "bottom"), await settled(page, "bottom"), await page.eval(DRAWN_CTL)]
    await person.shot("menu-shell-peek-alone")
    await move(page, 720, 450); seen["gone"] = await gone(page, "bottom")    # out of it
    return seen                                                              # for the assertions


def test_where_the_menu_is_not_drawn_the_control_is_not_and_the_peek_has_it(tmp_path, request):
    """Hidden by the setting or the session alone: no control drawn, the chord still works, the peek shows it."""
    seen = run_pair(tmp_path, request, ("shell",), hidden_and_alone)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a control drawn outside the menu (left in the top line, or placed where the menu is not drawn).
    assert seen["hidden"] is False and seen["alone"] is False
    # Catches: the drawer reachable only by the control (the key must work with the menu hidden).
    assert seen["chord"]
    # Catches: a peeked menu without the control, in the manager or in the session alone.
    assert seen["peek"] == [True, 1, True] and seen["alone_peek"] == [True, 1, True] and seen["gone"] is True
