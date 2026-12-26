"""The peeked list's arrow keeps the list: while the left bar is the edge peek's, the Sessions head draws the arrow
that keeps it (`panel-left-open`, «Keep the left bar») in the chevron's place, and one press shows the bar
for real, as `›` at the line's left end does. On the fake app (scene `whole`, the guide's row attached: the session
alone; or `head_need` for the head's room), headless Chrome at 1440×900 unless said; no session is started.

1. In the peek the head draws one arrow, the keep arrow; the chevron is not drawn (C1).
2. A real press on it: the bar's wing is set, `#bar` is in the flow with no peek class, the window is no longer the
   session alone, the selection, the rows and the pane's session are the same, the list holds the keys, the head's
   arrow is the chevron again (C2). From the press on, in every frame `#bar` is drawn with no animation and the first
   row stays where it was, and the slide out is never set (C3). Then `fold`: the session alone; `fold` again: the
   list is back (C4).
3. Over an open panel the same press shows the bar beside the panel, which stays open (C9).
4. In a window under the bar's narrow rule (680 px) the press shows the bar for real, whether the view lacked the bar
   or the narrow rule alone hid it (C7).
5. At the bar's narrowest width with twelve rows needing you, the peeked head keeps «n need you» whole and the keep
   arrow inside its content edge (C8).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_keep.py
"""
import asyncio                                                               # the browser and the app's process

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import attach_guide, focus, move, peeked, settled, window  # the peek's rig
from tests.e2e.shell_tab_page import click                                   # a real press on a drawn element
from tests.e2e.test_peek_focus import IN_FLOW                                # a region shown for real, in the grid
from tests.e2e.test_peek_over_panel import OPEN, opened                      # a panel taking the centre
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), r = h.getBoundingClientRect();
  const pad = parseFloat(getComputedStyle(h).paddingRight), shown = (e) => !!e && e.getClientRects().length > 0;
  const need = h.querySelector(':scope > .label-need'), nb = need.getBoundingClientRect();
  const arrows = [...h.querySelectorAll(':scope > .bar-keep, :scope > .bar-hide')].filter(shown).map((c) => {
    const b = c.getBoundingClientRect(); return {icon: c.querySelector('svg').dataset.icon, title: c.title,
      width: Math.round(b.width), right: b.right}; });
  return {edge: r.right - pad, arrows, last: h.lastElementChild.classList.contains('bar-hide'),
    chevron: getComputedStyle(h.querySelector(':scope > .bar-hide')).display,
    need: shown(need) ? {text: need.innerText.trim(), whole: need.scrollWidth <= need.clientWidth,
      inside: nb.left >= r.left - 0.5 && nb.right <= r.right + 0.5} : null}; })()"""  # the head's end as drawn
KEEP_AT = """(() => { const r = document.querySelector('#sessions .section-head > .bar-keep').getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })()"""               # the keep arrow's middle
WHAT = """(() => { const s = window.__ade.state(); return {selected: s.view.selected, session: s.terminal.session,
  rows: [...document.querySelectorAll('#sessions .row')].map((r) => r.dataset.key)}; })()"""  # what must not move
KEPT = """(() => { const bar = document.getElementById('bar'); return {wings: window.__ade.state().view.wings,
  peek: bar.classList.contains('peek'), hidden: bar.hidden,
  alone: document.getElementById('app').hasAttribute('data-alone')}; })()"""  # the bar and the window after
RECORD = """(() => { const bar = document.getElementById('bar');
  const row = () => document.querySelector('#sessions .row').getBoundingClientRect().left;
  const rec = window.__handover = {start: row(), frames: [], marks: [], on: true};
  rec.obs = new MutationObserver((list) => { for (const m of list) rec.marks.push([m.attributeName, m.oldValue,
    m.attributeName === 'class' ? bar.className : String(bar.hidden)]); });
  rec.obs.observe(bar, {attributes: true, attributeOldValue: true, attributeFilter: ['class', 'hidden']});
  const tick = () => { if (!rec.on) return; rec.frames.push({shown: getComputedStyle(bar).display !== 'none',
    anims: bar.getAnimations().length, row: row()}); requestAnimationFrame(tick); };
  requestAnimationFrame(tick); return 1; })()"""                             # per frame and per mutation, from now
STOP = """(() => { const rec = window.__handover; rec.on = false; rec.obs.disconnect();
  return {start: rec.start, frames: rec.frames, marks: rec.marks}; })()"""   # the record, ended
ALONE = "document.getElementById('app').hasAttribute('data-alone')"         # the session alone
BAR_BACK = "!document.getElementById('bar').hidden && window.__ade.state().view.wings.includes('bar')"
KEEP = [{"icon": "panel-left-open", "title": "Keep the left bar", "width": 24}]  # C1: the one arrow in a peek
HIDE = [{"icon": "bar-hide", "title": "Hide the left bar", "width": 24}]    # the arrow shown for real


async def peek_left(page, middle: "tuple[int, int]" = (720, 450)) -> dict:
    """From `middle`, rest at the left edge; the peek waited for and its slide ended; the head as drawn in it."""
    await move(page, *middle); await move(page, 0, middle[1])                # in the middle, then at the edge
    assert await peeked(page, "left")                                        # the list over the centre
    await settled(page, "left")                                              # in place
    await asyncio.sleep(0.3)                                                 # the head fitted to its room
    return await page.eval(HEAD)                                             # as drawn


async def keep(person) -> None:
    """The pointer into the peek, on the keep arrow, and a real press there."""
    x, y = await person.page.eval(KEEP_AT)                                   # where it is drawn
    await move(person.page, x, y)                                            # inside the peek: it stays
    await (await person.front()).mouse(x, y)                                 # pressed and released


def arrows(head: dict) -> list:
    """The head's drawn arrows without their place: icon, title, width."""
    return [{k: a[k] for k in ("icon", "title", "width")} for a in head["arrows"]]  # what C1 and C2 compare


async def kept(person) -> dict:
    """The session alone, its list peeked, the keep arrow pressed under a recorder; then `fold` twice."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # every wing hidden, the guide attached
    seen["alone"], seen["before"] = await page.eval(ALONE), await page.eval(WHAT)  # the session alone, as it is
    seen["peek"] = await peek_left(page)                                     # C1
    await page.eval(RECORD); await asyncio.sleep(0.2)                        # the recorder, some frames before
    await keep(person)                                                       # the press
    seen["in_flow"] = await until(page, f"{IN_FLOW}('bar')")                 # shown for real
    await until(page, BAR_BACK); await asyncio.sleep(0.8)                    # pushed; past any slide and its bound
    seen["record"] = await page.eval(STOP)                                   # C3
    seen["after"], seen["kept"] = await page.eval(WHAT), await page.eval(KEPT)  # C2
    seen["head"], seen["focus"] = await page.eval(HEAD), await focus(page)   # the chevron again; the keys
    await click(person, "#controls .fold-ctl")                               # `fold`, by its control
    seen["folded"] = await until(page, f"{ALONE} && document.getElementById('bar').hidden")  # alone again
    await command(page, "fold")                                              # `fold` once more, as its key sends it
    seen["back"] = await until(page, BAR_BACK)                               # the list back
    return seen                                                              # for the assertions


def test_the_peeked_list_s_arrow_keeps_it_in_every_frame_and_a_fold_still_folds(tmp_path):
    """C1, C2, C3, C4 on the session alone."""
    async def body():
        async with window(tmp_path) as person:                               # scene `whole`
            return await kept(person)                                        # the checks
    seen = asyncio.run(body())                                               # one run
    print(seen)                                                              # every value, before any is judged
    # Catches: the chevron drawn in the peek (a dead control: it hides a bar not shown), or both arrows drawn.
    assert seen["alone"] is True and arrows(seen["peek"]) == KEEP and seen["peek"]["chevron"] == "none"
    assert seen["peek"]["last"] is True                                      # the chevron still the head's last child
    # Catches: a press that leaves the bar peeked or hidden, the window still the session alone, or anything else moved.
    assert seen["in_flow"] is True                                           # in the grid
    assert seen["kept"] == {"wings": ["bar"], "peek": False, "hidden": False, "alone": False}
    assert seen["after"] == seen["before"] and seen["before"]["rows"]        # selection, rows, the pane's session
    assert arrows(seen["head"]) == HIDE and seen["focus"] == "sessions"      # the chevron again; the list has the keys
    # Catches: a frame without the list, a slide out and in, or the rows jumping at the handover.
    rec = seen["record"]                                                     # per frame, per mutation
    assert rec["frames"] and all(f["shown"] and f["anims"] == 0 for f in rec["frames"]), rec["frames"]
    assert all(abs(f["row"] - rec["start"]) <= 1 for f in rec["frames"]), rec["frames"]
    assert not any("peek-out" in str(value) for mark in rec["marks"] for value in mark), rec["marks"]
    # Catches: a fold that no longer hides the kept list, or a second fold that does not bring it back.
    assert seen["folded"] is True and seen["back"] is True


async def over_panel(person) -> dict:
    """The history open over the session alone, the list peeked over it, the keep arrow pressed."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the session alone
    seen["open"] = await opened(page, "history")                             # the history takes the centre
    seen["peek"] = await peek_left(page)                                     # the list over it
    await keep(person)                                                       # the press
    seen["in_flow"] = await until(page, f"{IN_FLOW}('bar')")                 # shown for real
    await until(page, BAR_BACK); await asyncio.sleep(0.5)                    # pushed and drawn
    seen["still_open"] = await page.eval(OPEN)                               # the panel stays
    seen["head"] = await page.eval(HEAD)                                     # the chevron again
    return seen                                                              # for the assertions


def test_over_an_open_panel_the_keep_arrow_shows_the_bar_beside_it(tmp_path):
    """C9: the bar shown for real beside the history, which stays open."""
    # Catches: the press closing the panel (only a row pressed in the peek does), or the bar left peeked over it.
    async def body():
        async with window(tmp_path) as person:                               # scene `whole`
            return await over_panel(person)                                  # the checks
    seen = asyncio.run(body())                                               # one run
    print(seen)                                                              # every value, before any is judged
    assert seen["open"] is True and arrows(seen["peek"]) == KEEP             # a panel; the keep arrow in the peek
    assert seen["in_flow"] is True and seen["still_open"] is True and arrows(seen["head"]) == HIDE


async def narrow(person) -> dict:
    """At 680×800: the keep arrow pressed while the view lacks the bar, then while only the narrow rule hides it."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the session alone
    await page.viewport(680, 800)                                            # narrower than the bar's rule (700)
    await until(page, "document.getElementById('bar').hidden && window.innerWidth === 680")  # narrow, hidden
    seen["peek"] = await peek_left(page, (340, 400))                         # the list peeked, narrow
    await keep(person)                                                       # the press: the view lacked the bar
    seen["first"] = await until(page, f"{IN_FLOW}('bar') && {BAR_BACK}")     # shown for real
    await page.viewport(1440, 900); await until(page, "window.innerWidth === 1440")  # wide
    await frames(page); await asyncio.sleep(0.3)                             # its resize drawn: the rule sees it wide
    await page.viewport(680, 800)                                            # narrow again: the rule hides it here
    seen["hidden_here"] = await until(page, "document.getElementById('bar').hidden && "
                                            "window.__ade.state().view.wings.includes('bar')")  # the page's own rule
    await asyncio.sleep(0.3)                                                 # drawn
    seen["peek_again"] = await peek_left(page, (340, 400))                   # peeked again
    await keep(person)                                                       # the press: the view had the bar
    seen["second"] = await until(page, f"{IN_FLOW}('bar')")                  # shown for real, at once
    return seen                                                              # for the assertions


def test_in_a_narrow_window_the_keep_arrow_shows_the_bar_for_real(tmp_path):
    """C7, both ways the narrow window may hide the bar."""
    # Catches: a keep that the narrow rule swallows (the bar asked for, never drawn in this page).
    async def body():
        async with window(tmp_path) as person:                               # scene `whole`
            return await narrow(person)                                      # the checks
    seen = asyncio.run(body())                                               # one run
    print(seen)                                                              # every value, before any is judged
    assert arrows(seen["peek"]) == KEEP and seen["first"] is True            # the view lacked the bar
    assert seen["hidden_here"] is True and arrows(seen["peek_again"]) == KEEP and seen["second"] is True


async def crowded(person) -> dict:
    """The scene `head_need` (twelve need you), the bar at the drag's floor (240), hidden, then peeked."""
    page = person.page                                                       # page 1
    assert (await command(page, "widths", {"bar": 240}))["ok"]               # the narrowest the drag allows
    assert (await command(page, "wing", {"wing": "bar", "shown": False}))["ok"]  # the bar not shown
    await until(page, "document.getElementById('bar').hidden && window.__ade.state().need_you === 12")
    await asyncio.sleep(0.5)                                                 # drawn
    return await peek_left(page)                                             # the head in the peek


def test_the_peeked_head_at_its_narrowest_keeps_need_you_whole_and_the_arrow_inside(tmp_path):
    """C8: the head gives way for the keep arrow as it does for the chevron."""
    # Catches: the head measuring the chevron it does not draw in a peek (an empty box): nothing gives way, «n need
    # you» is cut and the keep arrow runs past the head's end.
    async def body():
        async with window(tmp_path, "head_need") as person:                  # fourteen rows, twelve need you
            return await crowded(person)                                     # the head in the peek
    head = asyncio.run(body())                                               # one run
    print(head)                                                              # every value, before any is judged
    assert arrows(head) == KEEP and head["need"] is not None                 # the keep arrow; «n need you» drawn
    assert head["need"]["whole"] is True and head["need"]["inside"] is True  # whole, inside the head
    assert head["need"]["text"] in ("12", "12 need you")                     # the number, maybe its words
    assert head["arrows"][0]["right"] <= head["edge"] + 0.5                  # the arrow inside the content edge
