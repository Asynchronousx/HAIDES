"""What a drag leaves alone, and how its drop is drawn, frame by frame, by the browser's own pointer events.

- The terminal keeps its size: the words said while a row is held stand in place of the keys, in the same line.
- From the letting go to the new group's line no other row takes a group's look, nor loses it.
- The rows slide from where they stood to where the list has them; a new lift meanwhile finds them in their places; with
  less motion asked for nothing slides.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_groups_still.py
"""
import json                                                                  # a key, written into a script

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES, press, pushed                      # the list; a press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.row_drag_page import Hand, at_rest                            # a hand; nothing held
from tests.e2e.test_groups_hold import HINT, LIT, onto                       # the words; a row held on another
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = """(() => { window.sizes = []; const real = WebSocket.prototype.send; WebSocket.prototype.send = function (d) {
  if (typeof d === 'string' && d.includes('"resize"')) window.sizes.push(d); return real.call(this, d); }; return 1; })()"""
PANE = """(() => { const b = (s) => { const r = document.querySelector(s).getBoundingClientRect();
  return [r.left, r.top, r.width, r.height]; }; return [b('#term'), b('#keymenu')]; })()"""  # the terminal; the menu
WORDS = """(() => { const m = document.getElementById('keymenu'), w = m.querySelector('.said'), r = w.getBoundingClientRect(),
  b = m.getBoundingClientRect(), seen = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility === 'visible';
  return [w.textContent, seen(w), r.top >= b.top - 0.5 && r.bottom <= b.bottom + 0.5, seen(m.querySelector('.menu-keys'))]; })()"""
FILM = """(() => { const film = window.film = []; const shot = () => {
  const rows = [...document.querySelectorAll('#sessions .row[data-key]')], line = !!document.querySelector('.group-line');
  const mine = document.getAnimations().filter((a) => !(a instanceof CSSTransition) && !(a instanceof CSSAnimation)
    && a.effect.target.closest('#sessions .list-body'));
  const first = line && !film.some((one) => one.line);                // the first picture with the new line
  const tops = () => Object.fromEntries(rows.map((r) => [r.dataset.key, r.getBoundingClientRect().top]));
  if (first) mine.forEach((a) => { a.pause(); a.currentTime = 0; });  // as it begins
  film.push({line, inside: rows.filter((r) => r.matches('.in-group:not(.held)')).map((r) => r.dataset.key), tops: tops(),
    moving: mine.length, fades: mine.filter((a) => a.effect.target.matches('.group-line')).length});
  if (first && window.hold) mine.forEach((a) => { a.currentTime = 40; }); else if (first) mine.forEach((a) => a.play());
  if (film.length < 600) requestAnimationFrame(shot); }; requestAnimationFrame(shot); return 1; })()"""  # each frame
CALM = {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}  # less motion


async def made(page, order: list) -> dict:
    """Two rows put in a group, filmed from the letting go: the pictures before the new line, the first with it."""
    hand = await onto(page, order[5], order[4])
    await until(page, LIT, 1.5)
    await page.eval(FILM)
    await until(page, "window.film.length > 5")                              # pictures of before, however fast the answer
    await hand.let_go()
    await until(page, "window.film.some((one) => one.line)")
    film = await page.eval("window.film")
    at = next(i for i, one in enumerate(film) if one["line"])
    return {"before": film[:at], "first": film[at]}


def test_no_drag_changes_the_terminal_s_size_and_the_words_stand_in_the_keys_line(tmp_path, request):
    # Catches: a hint that adds a line to the menu, so that the session's CLI draws itself again at every drag.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await press(page, order[2])                                          # a live terminal
        await until(page, "document.querySelector('#term').getClientRects().length > 0")
        await settle(1)
        await page.eval(SIZES)
        for hidden in (False, True):                                         # the menu shown; hidden by its setting
            if hidden:
                assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]
                await until(page, "document.getElementById('keymenu').hidden")
                await settle(1)
                await page.eval("window.sizes.length = 0")
            order, still = await pushed(page), await page.eval(PANE)
            hand = await onto(page, order[8], order[6], 0.1)                 # a plain move, two rows up
            words = await page.eval(WORDS)
            assert words[:2] == [HINT, True] and (hidden or words[2:] == [True, False])  # in place of the keys
            assert hidden or await page.eval(PANE) == still
            await hand.let_go()
            await at_rest(page)
            hand = await onto(page, order[5], order[4])                      # and one that makes a group
            await until(page, LIT, 1.5)
            assert hidden or await page.eval(PANE) == still
            await hand.let_go()
            await until(page, "!!document.querySelector('.group-field')")
            await person.key("Enter")
            await at_rest(page)
            await settle(0.4)
            after = await page.eval(WORDS)
            assert after[0] == "" and (hidden or after[3])                   # the keys are back
            assert await page.eval(PANE) == still and await page.eval("window.sizes") == []  # nothing was told a size
            await command(page, "ungroup", {"group": await page.eval("window.__ade.state().groups[0].id")})
            await until(page, "!document.querySelector('.group-line')")
    run_pair(tmp_path, request, SCENES, checks)


def test_the_drop_that_makes_a_group_is_drawn_without_a_jump(tmp_path, request):
    # Catches: a row that steps right under no line while the held one slides home; a list that jumps by a line's height.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        seen = await made(page, order)
        assert len(seen["before"]) > 5 and all(one["inside"] == [] for one in seen["before"])  # each as it was
        last, first = seen["before"][-1]["tops"], seen["first"]
        assert all(abs(first["tops"][key] - last[key]) < 1.5 for key in order[:12])  # where they stood
        assert first["fades"] == 1 and first["moving"] > 5
        await until(page, "window.film[window.film.length - 1].moving === 0")
        end = (await page.eval("window.film[window.film.length - 1]"))["tops"]
        assert [round(end[key] - last[key]) > 20 for key in order[:10]] == [False] * 4 + [True] * 6  # and where they are
        await page.send("Emulation.setEmulatedMedia", CALM)
        await person.key("Enter")
        id = await page.eval("window.__ade.state().groups[0].id")
        await command(page, "ungroup", {"group": id})
        await until(page, "!document.querySelector('.group-line')")
        seen = await made(page, await pushed(page))
        assert seen["first"]["moving"] == 0                                  # less motion: at once
    run_pair(tmp_path, request, SCENES, checks)


def test_a_lift_while_the_rows_still_slide_holds_its_row_under_the_hand(tmp_path, request):
    # Catches: a row that hangs where the slide left it while the hand carries it; places measured on rows that move.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await page.eval("window.hold = true")                                # the slide stands 40 ms after the drop
        await made(page, order)
        box = "(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.bottom]; })(document.querySelector(" \
            f"`#sessions .row[data-key=${{JSON.stringify({json.dumps(order[8])})}}]`))"
        left, top, bottom = await page.eval(box)
        hand = Hand(page)
        await hand.move(left + 90, (top + bottom) / 2, 2)
        await hand.press()
        await hand.move(hand.x, hand.y + 30, 6)
        _left, top, bottom = await page.eval(box)
        assert top - 1 <= hand.y <= bottom + 1                               # under the hand
        assert (await page.eval("window.film[window.film.length - 1].moving")) == 0
        await person.key("Escape")
        await hand.let_go()
        await at_rest(page)
        assert await pushed(page) == order
        tops = await page.eval("[...document.querySelectorAll('#sessions .row[data-key]')].map((r) => r.getBoundingClientRect().top)")
        assert tops == sorted(tops)                                          # each in its place
    run_pair(tmp_path, request, SCENES, checks)
