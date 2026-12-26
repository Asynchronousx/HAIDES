"""How a drag in the session list moves (the person: «the animation should be smoother and nicer»), by the browser's own
pointer events in headless Chrome, on the sessions of five CLIs.

- One table holds every time and the curve (`js/drag_motion`): the sheet and the scripts move by it.
- While the hand moves nothing of the page's layout is read: that is what makes a list stutter.
- Another session's box opens and lights up, the held one's becomes smaller; no other row moves, no word changes size.
- Let go on a session: one movement for all of them, and a push meanwhile does not begin it anew.
- Less motion asked for: colours only.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_drag_motion.py
"""
import asyncio                                                               # a slide's time
import json                                                                  # a command, sent from the page
import re                                                                    # the table, read in its module
from pathlib import Path                                                     # the sheet and the table

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES, group, pushed                      # the list, line by line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import COMMAND                                      # a command, as the page sends it
from tests.e2e.row_drag_page import at_rest                                  # nothing held
from tests.e2e.test_groups_hold import LIT, box, onto                        # a row held on another
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WEB = Path(__file__).parents[2] / "ade" / "web"                              # the page
WATCH = """(() => { const reads = window.reads = []; const note = (what) => { const by = new Error().stack;
    if (/onMove/.test(by)) reads.push(what + ' ' + (by.match(/js\\/(?:row_|drag_)\\w+\\.js:\\d+/) || [])[0]); };
  for (const [of, names] of [[Element.prototype, ['clientHeight', 'clientWidth', 'scrollHeight', 'scrollTop', 'clientTop']],
    [HTMLElement.prototype, ['offsetHeight', 'offsetWidth', 'offsetTop', 'offsetLeft', 'innerText']]]) for (const name of names) {
    const was = Object.getOwnPropertyDescriptor(of, name);
    Object.defineProperty(of, name, { ...was, get() { note(name); return was.get.call(this); } }); }
  for (const name of ['getBoundingClientRect', 'getClientRects']) { const was = Element.prototype[name];
    Element.prototype[name] = function () { note(name); return was.call(this); }; }
  const style = window.getComputedStyle; window.getComputedStyle = (...a) => { note('getComputedStyle'); return style(...a); };
  return true; })()"""                                                       # each read of the layout as the hand moves (a push measures anew)
SHEET = """((s) => ['gap', 'lit', 'unlit', 'join', 'home'].map((n) => parseInt(s.getPropertyValue(`--drag-${n}`))))(
  document.getElementById('sessions').style)"""                              # the table as the sheet has it
LAYER = """((k, held) => { const e = document.querySelector(k), b = getComputedStyle(e, '::before'), n = e.querySelector('.name');
  return { scale: b.scale, opacity: b.opacity, inset: b.top, name: n ? getComputedStyle(n).scale : 'none',
    words: getComputedStyle(e).scale }; })(%r)"""                            # a box that opens, and the words over it
RUNS = """document.getAnimations().filter((a) => a.effect.target && a.effect.target.closest('#sessions .list-body')
  && !(a instanceof CSSTransition) && !(a instanceof CSSAnimation)).map((a) => [a.effect.getTiming().duration,
    a.effect.getTiming().easing, Math.round(a.currentTime)])"""              # the movement after a drop
MOVES = """document.getAnimations().filter((a) => a.effect.target && a.effect.target.closest('#sessions .list-body')
  && a.effect.getKeyframes().some((k) => ('transform' in k) || ('scale' in k && k.scale !== '1' && k.scale !== 'none'))).length"""


GLIDES = """() => { const g = window.glide = { from: 0, last: 0, begun: 0, back: 0, done: false }; let key = null, y = 0;
  const real = Element.prototype.animate, set = new Set();                   // each drawing of the list begins them once
  Element.prototype.animate = function (...a) { if (!set.has(performance.now())) { set.add(performance.now()); } return real.apply(this, a); };
  const look = () => { const runs = document.getAnimations().filter((a) => a.effect.target && a.effect.target.matches('.row[data-key]')
      && !(a instanceof CSSTransition) && !(a instanceof CSSAnimation) && a.playState === 'running'), now = performance.now();
    if (runs.length && !g.from) { g.from = now; setTimeout(() => eval(%s), 60); }
    if (g.from) { const e = document.querySelector(`#sessions .row[data-key="${key}"]`) || runs[0].effect.target;  // one row, downwards
      if (!key) { key = e.dataset.key; y = -1e9; } const at = e.getBoundingClientRect().top; if (at < y - 1) g.back += 1; y = at;
      if (runs.length) g.last = now - g.from; else if (now - g.from > 600) { g.begun = set.size; g.done = true; return; } }
    requestAnimationFrame(look); }; look(); return true; }"""                # one drop, frame by frame


def test_every_time_is_the_tables(tmp_path, request):
    # Catches: a time or a curve written elsewhere, that a change of the table leaves behind.
    table = (WEB / "js" / "drag_motion.js").read_text(encoding="utf-8")
    times = [int(ms) for ms in re.findall(r"^  \w+: (\d+),", table, re.M)]   # as written there
    assert times == [160, 100, 120, 220, 180]                                # what the person agreed to
    drag = (WEB / "order.css").read_text(encoding="utf-8").split("html.row-held,")[0]  # the sheet's part of the drag
    assert "--drag-gap" in drag and not re.findall(r"\b\d+ms\b|\bease\b", re.sub(r"/\*.*?\*/", "", drag, flags=re.S))
    for name in ("row_slide", "row_drag", "drag_follow", "drag_landing", "drag_hold"):
        assert not re.findall(r"duration: \d|cubic-bezier|\"ease", (WEB / "js" / f"{name}.js").read_text(encoding="utf-8")), name

    async def checks(person, app):
        page = person.page
        await unfolded(person)
        assert await page.eval(SHEET) == times                               # given to the sheet
        order = await pushed(page)
        hand = await onto(page, order[5], order[4])
        spans = await page.eval("""['.row:not(.held):not(.to-group)', '.to-group'].map((s) => getComputedStyle(
          document.querySelector(`#sessions .list-body ${s}[data-key]`)).transitionDuration.split(', ')[1])""")
        assert spans == ["0.12s", "0.1s"]                                    # back; up
        await hand.let_go()
        runs = await until(page, f"((r) => r.length && r)({RUNS})")
        assert {(one[0], one[1]) for one in runs} == {(220, re.search(r'CURVE = "(.*)"', table)[1])}, runs
        await at_rest(page)
    run_pair(tmp_path, request, SCENES, checks)


def test_nothing_is_read_while_the_hand_moves(tmp_path, request):
    # Catches: a layout forced at each move, which a long list pays with a stutter.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await group(page, order[8], order[9], name="Open")                   # a group to go into and out of
        hand = await onto(page, order[7], order[6])                          # lifted, on a target
        await page.eval(WATCH)
        await hand.move(hand.x, hand.y - 130, 40)                            # targets and gaps
        await hand.move(hand.x, hand.y + 330, 80)                            # and into the group
        assert await page.eval("window.reads") == []
        assert await page.eval("!!document.querySelector('#sessions.ordering .held')")  # it was held all the way
        await page.eval("(function onMove() { return document.querySelector('.held').offsetHeight; })()")
        assert await page.eval("window.reads.length") == 1                   # the watch does see a read
        await person.key("Escape")
        await hand.let_go()
        await at_rest(page)
    run_pair(tmp_path, request, SCENES, checks)


def test_the_target_opens_the_held_one_shrinks_and_no_other_row_moves(tmp_path, request):
    # Catches: words that change size, and shiver; a target that is hidden under what is held on it; a list that gives way.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        rest = [await box(page, key) for key in order[:4]]
        hand = await onto(page, order[5], order[4], 0.7)
        await asyncio.sleep(0.25)                                            # as it is then
        held, lit = await page.eval(LAYER % "#sessions .held"), await page.eval(LAYER % "#sessions .to-group")
        small = [float(part) for part in held["scale"].split()]              # across, down
        assert max(small) < 1 and lit["scale"] == "1" and lit["opacity"] == "1" and float(lit["inset"][:-2]) <= -3, (held, lit)
        assert {one[part] for one in (held, lit) for part in ("name", "words")} == {"none"}  # no word is scaled
        assert [await box(page, key) for key in order[:4]] == rest           # they stand still
        await hand.move(hand.x, (await box(page, order[4]))[1] + 1, 3)       # off it, at the gap
        await asyncio.sleep(0.25)
        assert await page.eval(LIT) is None
        assert (await page.eval(LAYER % "#sessions .held"))["scale"] == "1"  # lifted: larger again
        await person.key("Escape")
        await hand.let_go()
        await at_rest(page)
    run_pair(tmp_path, request, SCENES, checks)


def test_a_push_meanwhile_does_not_begin_the_movement_anew(tmp_path, request):
    # Catches: rows that hesitate halfway because a session said something.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        hand = await onto(page, order[5], order[4])
        await page.eval("(" + GLIDES % json.dumps(COMMAND.format(json.dumps("rename"), json.dumps(
            {"session": order[9], "label": "said something"}))) + ")()")     # a push, 60 ms after they set off
        await hand.let_go()
        last, begun, back = await until(page, "window.glide.done && [window.glide.last, window.glide.begun, window.glide.back]")
        assert begun > 1 and back == 0 and last < 220 + 50, (last, begun, back)  # drawn again, and on from there
        await until(page, "[...document.querySelectorAll('#sessions .name')].some((e) => e.textContent === 'said something')")
        await at_rest(page)
        rest = [await box(page, key) for key in order[4:8]]
        await asyncio.sleep(0.4)
        assert [await box(page, key) for key in order[4:8]] == rest          # they stand, none left on its way
    run_pair(tmp_path, request, SCENES, checks)


def test_with_less_motion_only_colours_change(tmp_path, request):
    # Catches: a box that grows, a row that glides, for a person who asked for none of it; a drop that then waits.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
        order = await pushed(page)
        hand = await onto(page, order[5], order[4])
        held, lit = await page.eval(LAYER % "#sessions .held"), await page.eval(LAYER % "#sessions .to-group")
        assert [one[part] for one in (held, lit) for part in ("scale", "inset")] == ["1", "0px"] * 2, (held, lit)
        assert await page.eval(LIT) is not None and await page.eval(MOVES) == 0
        await page.eval(f"""(() => {{ window.most = 0; const look = () => {{ window.most = Math.max(window.most, {MOVES});
          requestAnimationFrame(look); }}; look(); return true; }})()""")    # at every frame from here
        await hand.let_go()
        await until(page, "!!document.querySelector('.group-field')")
        await asyncio.sleep(0.3)
        assert await page.eval("window.most") == 0
        await person.key("Escape")
    run_pair(tmp_path, request, SCENES, checks)
