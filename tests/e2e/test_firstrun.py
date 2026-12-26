"""Claude Code absent, too old, not signed in (the first-run words), in headless Chrome at 1440×900 on the
fake app with the scenes `no_claude`, `old_claude` and `no_login`: the bar's line is exactly the verdict's line, with no
«the list could not be read» before it and no hover; the pane's card says its title and lines exactly, then the command
to run; the rows are still drawn where the list reads; nothing of this in the default scene. A picture of each
is saved for a person to judge (`--shots look/fr/verdict`). No session is started; no `claude` is run.

The command (scene `no_claude`, the longest one): in the bar at its own width and in the card of a pane narrower than the
command no word of it stands on two lines; in a bar narrower than its address nothing is cut; the command is on the card's
middle, under its lines. Three presses in a row on it select it to the letter, and so on the bar's line; its copy puts it
whole in the clipboard, answers with `check` in the accent for 1.5 s, sends nothing and leaves the keys where they were
(in the filter's field, opened before).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_firstrun.py [--shots DIR]
"""
import asyncio                                                               # a layout drawn
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import WRITES, clipboard_on                         # the clipboard granted, its writes kept
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.settings_page import click                                    # a real press in a shown element
from tests.e2e.switcher_page import SENT, sent                               # every command the page sends
from tests.e2e.test_look import ROLE                                         # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.usecases.test_readiness import INSTALL, LINES                     # every word, written out once

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PROBLEM = "document.querySelector('#sessions .problem')"                     # the bar's problem line
DRAWN = f"""(() => {{ const p = {PROBLEM}; const card = document.querySelector('.pane-card');
  return {{ line: p.hidden ? null : p.innerText, hover: p.getAttribute('title'), card: !card.hidden,
            title: card.querySelector('.pane-card-title').innerText, label: card.getAttribute('aria-label'),
            titleShown: !!card.querySelector('.pane-card-title').offsetParent,
            start: !!card.querySelector('.start-acts').offsetParent,
            lines: [...card.querySelectorAll('.pane-card-line, .command-words')].filter((e) => e.offsetParent)
              .map((e) => e.innerText),
            rows: document.querySelectorAll('#sessions .row').length }}; }})()"""  # what the person sees


CARD, COPY = ".pane-card .command-words", ".pane-card-command .ctl"          # the card's command, its copy
WORDS = """((sel) => { const el = document.querySelector(sel), own = el.getBoundingClientRect(), broken = [], range =
  document.createRange(), walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let word = '', tops = new Set(), cut = 0;
  const end = () => { if (tops.size > 1) broken.push(word); word = ''; tops = new Set(); };
  while (walk.nextNode()) for (let i = 0; i < walk.currentNode.length; i++) {
    const c = walk.currentNode.data[i]; if (/\\s/.test(c)) { end(); continue; }
    range.setStart(walk.currentNode, i); range.setEnd(walk.currentNode, i + 1);
    const at = range.getBoundingClientRect(); word += c; tops.add(Math.round(at.top)); if (at.right > own.right + 1) cut++; }
  end(); return {text: el.textContent, broken, cut, lines: Math.round(own.height), middle: own.left + own.width / 2}; })"""
# each letter where it is drawn: the words on two lines, the letters past the right edge, the height, the middle
FACE = f"(i => [i.dataset.icon, getComputedStyle(i).color === {ROLE}('accent')])(document.querySelector('{COPY} .icon'))"


async def drawn(page) -> dict:
    """The bar's line and the card's command as drawn, after a pause for the layout."""
    await asyncio.sleep(0.5)                                                 # drawn
    return {"bar": await page.eval(f"{WORDS}('#sessions .problem')"), "card": await page.eval(f"{WORDS}('{CARD}')")}


async def thrice(page, selector: str) -> str:
    """Three presses in a row on the first letters of `selector`, as a person selects a paragraph; what is selected."""
    x, y = await page.eval(f"(r => [r.left + 12, r.top + 8])(document.querySelector('{selector}').getBoundingClientRect())")
    for count in (1, 2, 3):                                                  # the browser counts them
        for kind in ("mousePressed", "mouseReleased"):                       # one press
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left",
                                                         "clickCount": count})
    return await page.eval("String(getSelection())")                         # what a copy would take


async def command_checks(person, _app) -> dict:
    """The command at three widths, selected, copied."""
    page, seen = person.page, {}                                             # page 1; per case
    await unfolded(person)                                                   # the bar shown, 1440×900
    await until(page, f"{PROBLEM}.innerText === {LINES['claude-absent'][0]!r}")  # the verdict drawn
    seen["wide"] = await drawn(page)                                         # the bar at its own width
    seen["over"] = await page.eval(f"{WORDS}('.pane-card-line')")            # the line above the command
    await person.shot("command-wide")
    await page.viewport(720, 900); seen["narrow"] = await drawn(page)        # a pane narrower than the command
    await person.shot("command-narrow")
    seen["selected"] = [await thrice(page, CARD), await thrice(page, "#sessions .problem")]
    await page.viewport(1440, 900)                                           # back
    await command(page, "widths", {"bar": 200}); seen["slim"] = await drawn(page)  # narrower than the address
    await person.shot("command-slim-bar")
    focus = "document.activeElement.className"                                # where the keys go
    await person.front(); await person.key("/"); await until(page, f"{focus} === 'filter-field'", 5.0)  # in a field
    await clipboard_on(person); await page.eval(WRITES); await page.eval(SENT)  # the writes, the commands, from here
    await click(person, COPY)                                                # the copy
    seen["pressed"] = await until(page, f"(f => f[0] === 'check' && f)({FACE})", 2.0)  # its answer
    seen["writes"] = await page.eval("window.__writes")                      # what the clipboard took
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 700, "y": 700})  # the pointer away from it
    seen["rest"] = await until(page, f"(f => f[0] === 'copy' && f)({FACE})", 4.0)  # by itself
    seen["quiet"] = [await sent(page), await page.eval(focus)]               # nothing sent, the keys where they were
    return seen


def test_the_command_is_never_broken_inside_a_word_and_is_copied_whole(tmp_path, request):
    """The install command, one run; every value read, then judged."""
    seen = run_pair(tmp_path, request, ("no_claude",), command_checks)       # Claude Code absent
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line ended after a hyphen or a slash (`curl -` · `fsSL`), in the bar or in a narrow pane's card, and a
    # word that keeps whole by leaving its box.
    for case in ("wide", "narrow"):                                          # the bar's own width; a narrow pane
        assert [seen[case][at][what] for at in ("bar", "card") for what in ("broken", "cut")] == [[], 0, [], 0], case
    assert seen["narrow"]["card"]["lines"] > seen["wide"]["card"]["lines"]   # it does wrap there
    # Catches: an address wider than the bar cut at its edge instead of going on under it.
    assert seen["slim"]["bar"]["cut"] == 0 and seen["slim"]["bar"]["text"] == LINES["claude-absent"][0]
    # Catches: a command beside the card's middle, pushed there by its copy.
    assert abs(seen["wide"]["card"]["middle"] - seen["over"]["middle"]) <= 1
    # Catches: a selection that takes a line end the command has not, or one that a word's box ends.
    assert seen["selected"] == [INSTALL, LINES["claude-absent"][0]]
    # Catches: a copy of a part, one with no answer or whose answer stays, one that sends a command or takes the keys.
    assert (seen["writes"], seen["pressed"], seen["rest"]) == ([INSTALL], ["check", True], ["copy", False])
    assert seen["quiet"] == [[], "filter-field"]


def barred(kind: str) -> str:
    """The verdict's line in the bar; one that a sign-in ends has the way to the accounts at its end."""
    return LINES[kind][0] + (" open\u2026" if kind == "claude-not-logged-in" else "")


def checks_of(kind: str, scene: str):
    """The checks of one scene: the bar and the card once the verdict is drawn, then the picture."""
    async def checks(person, app) -> dict:
        page = person.page                                                   # page 1
        await unfolded(person)                                               # the bar shown, 1440×900
        await until(page, f"{PROBLEM}.innerText === {barred(kind)!r}")      # the verdict drawn
        seen = await page.eval(DRAWN)                                        # what the person sees
        await person.shot(f"{scene}-plain")                                  # for a person to judge
        return seen                                                          # for the assertions
    return checks


@pytest.mark.parametrize("scene, kind, listed", [("no_claude", "claude-absent", False),
                                                 ("old_claude", "claude-too-old", True),
                                                 ("no_login", "claude-not-logged-in", True)])
def test_each_verdict_is_drawn_in_the_bar_and_the_card_as_written(tmp_path, request, scene, kind, listed):
    """The bar's line and the card's words exactly; the rows under a verdict whose list reads."""
    seen = run_pair(tmp_path, request, (scene,), checks_of(kind, scene))     # the scene's checks
    _line, title, lines = LINES[kind]                                        # the words, written out
    # catches «the list could not be read (claude): …» before the verdict, or the verdict reworded by the page
    assert seen["line"] == barred(kind) and seen["hover"] in (None, "")    # alone, no hover
    # catches a card that is not the verdict's, one hidden while nothing is selected, or the start card over it
    assert (seen["card"], seen["title"], seen["lines"]) == (True, title, lines)
    assert (seen["titleShown"], seen["start"], seen["label"]) == (True, False, None)
    # catches the rows hidden under a verdict whose list reads whole (old, signed out), or rows made up without one
    assert (seen["rows"] > 0) is listed


async def default_checks(person, app) -> dict:
    """The default scene: the bar's problem line and the card, once the start's check had time to answer."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the bar shown
    await until(page, "document.querySelectorAll('#sessions .row').length > 0")  # the rows drawn
    await until(page, "new Promise((done) => setTimeout(() => done(true), 1500))")  # the check answered by now
    return await page.eval(DRAWN)                                            # what the person sees


def test_nothing_of_this_in_the_default_scene(tmp_path, request):
    """A recent Claude Code, signed in: no problem line, the start card."""
    seen = run_pair(tmp_path, request, (), default_checks)                   # no scene
    # catches a verdict made up from the defaults, or the bar's line taken by the check
    assert seen["line"] is None and seen["lines"] == []
    # catches the start card replaced by a verdict's words, or its title drawn on the page
    assert (seen["label"], seen["titleShown"], seen["start"]) == ("No session selected", False, True)
