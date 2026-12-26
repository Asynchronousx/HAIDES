"""What can be pressed answers the pointer: a word, a row, an icon or an edge drawn with a hand changes a colour or a
ground while the pointer is on it, in headless Chrome on the fake app.

1. The walk: every surface the reader's guard opens (`tests/e2e/test_reader_guard.py`: the list and its modes, the
   panels, the pane, a session of another coding CLI) and five it does not, and on each everything that takes a press,
   found and not listed, one of each kind. The pointer goes on it for real, and what the element itself looks like is
   compared with its look without the pointer. What does not answer is named, and only three may: the open tab, the
   shown subagent, and the selected row (a list's or a panel's; the value chosen among several, the switcher's marked
   entry, the row whose menu is open). An edge that is dragged may answer with the line it drags.
   `tests/unit/test_sheets_hover.py` holds the same for what no surface here opens, from the sheets alone.
2. The words, in the four built-in palettes: a closed tab, a section's name, the branch, a subagent's name and an entry
   of the key menu take the accent as a word takes it, at 4.5:1 or more on the ground; the numbers and the keys beside
   them keep their colours, and no box moves; the open tab and the shown subagent do not change. The change takes
   120 ms, and no time at all when the person asks for less motion.
3. A pointer that stays on the Diff's tab while its numbers change: the same element, never grey again.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_words_hover.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from ade.model.palette import contrast                                       # the ratio the palettes are held to
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_closing_page import TWO, asks, with_window               # the question of a closing window
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_reader_guard import DRAWN, GUIDE, SEEN, TAKES, Surfaces  # the surfaces, what takes a press
from tests.e2e.test_reader_guard import another_cli, list_and_modes, listening, pane, panels  # how each is opened
from tests.e2e.test_row_hover import hexed, channels                         # a computed colour as `#rrggbb`
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MORE = {"a fold": ".choice-fold", "the way back": ".order-back", "the strip's list": "#strip .strip-row",
        "the corner's arrow": ".quick-arrow", "a closing window": ".closing .act"}  # what the reader's guard does not open
# One of each kind that has a hand and was not judged yet: its place in the page, by names and classes.
KINDS = """((seen) => { const name = (e) => [e.tagName.toLowerCase(), e.id && '#' + e.id, ...[...e.classList].sort()
    .map((c) => '.' + c)].filter(Boolean).join('').replace(/#aria-\\d+/, ''), found = new Map();
  const path = (e) => e === document.body ? '' : `${path(e.parentElement)} ${name(e)}`.trim();
  for (const e of window.__takes) { if (!/pointer|resize|grab/.test(getComputedStyle(e).cursor)) continue;
    const kind = path(e); if (!seen.includes(kind) && !found.has(kind)) found.set(kind, e); }
  window.__kinds = [...found.values()]; return [...found.keys()]; })"""
# A point where a press lands on the element itself, not on a control inside it or over it; null: there is none.
SPOT = """((i) => { const e = window.__kinds[i]; if (!e.isConnected) return null;
  e.scrollIntoView({block: 'nearest', inline: 'nearest'}); const mine = (x, y) => { const at = document
    .elementFromPoint(x, y); return at && e.contains(at) && !window.__takes.some((o) => o !== e && e.contains(o)
    && o.contains(at)); };
  for (const r of e.getClientRects()) for (const v of [0.5, 0.25, 0.75, 0.08, 0.92]) for (const h of [0.5, 0.25, 0.75,
    0.1, 0.9, 0.02, 0.98]) { const x = r.left + r.width * h, y = r.top + r.height * v; if (mine(x, y)) return [x, y]; }
  return null; })"""
# How it is drawn now: its own colours, grounds, lines and marks, and its parts'; an edge's also its line's.
LOOK = """((i) => { const e = window.__kinds[i], of = ['color', 'backgroundColor', 'backgroundImage', 'boxShadow',
    'borderTopColor', 'borderRightColor', 'borderBottomColor', 'borderLeftColor', 'textDecorationLine', 'outlineStyle',
    'opacity', 'visibility', 'fill', 'stroke', 'transform'];
  const line = e.matches('[role=separator]') ? [e.parentElement, ...e.parentElement.children] : [];
  return [e, ...e.querySelectorAll('*'), ...line].map((x) => [null, '::before', '::after'].map((part) => {
    const c = getComputedStyle(x, part); return of.map((p) => c[p]).join(';'); }).join('/')).join('|'); })"""
MAY = """((i) => { const e = window.__kinds[i]; return e.matches('.tab.shown') ? 'the open tab'
  : e.matches('#strip .entry.on') ? 'the shown subagent' : !e.matches('.ctl') && e.matches('.row.selected, .open-row, '
  + '.chosen, .on, .marked, .menu-open') ? 'the selected row' : e.matches(
  '[aria-haspopup][aria-expanded="true"]') ? 'the control of an open menu' : ''; })"""    # who need not
AWAY = (-20, -20)                                                            # off the page: nothing under the pointer
KEEP = """(window.__at = [...document.querySelectorAll('body *')].filter((e) => e.scrollHeight > e.clientHeight
  || e.scrollWidth > e.clientWidth).map((e) => [e, e.scrollTop, e.scrollLeft]), 1)"""  # how far each list is scrolled
BACK = "(window.__at.forEach(([e, top, left]) => { e.scrollTop = top; e.scrollLeft = left; }), 1)"  # and again


PALETTES = ("haides", "haides-light", "dark", "light")                       # the four built in
WORDS = {"a closed tab": ".tab-diff", "another": ".tab-shell", "a section": "#sessions .label-sessions",
         "the files": "#files .label", "the pages": "#tabs .tab-pages", "the branch": "#files .branch > span",
         "a subagent": "#strip .entry:not(.on)", "a key's word": "#keymenu .key"}  # alone on the ground, pressed
KEPT = {"the open tab": ".tab.shown", "the shown subagent": "#strip .entry.on"}  # bright and bold say it
# The word `sel` as drawn: its colour, those of its parts that state their own (numbers, marks, a key's letter), its
# transition, its middle; and every box of the lines the words stand in.
WORD = """((sel) => { const e = document.querySelector(sel), c = getComputedStyle(e), r = e.getBoundingClientRect();
  const own = [...e.querySelectorAll('.added, .removed, .counts, .mark, .key-key')];
  const lines = document.querySelectorAll('#tabs :not(.cli-sign, .cli-sign *), .section-head *, #strip .strip-line *, #keymenu *');
  const box = (x) => { const b = x.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; };
  return {ink: getComputedStyle(e.querySelector('.tab-text') || e).color, own: own.map((x) =>
      getComputedStyle(x).color), weight: c.fontWeight, line: c.textDecorationLine, boxes: [...lines].map(box),
    fade: [c.transitionProperty, c.transitionDuration], at: [r.left + Math.min(r.width / 2, 12),
      r.top + r.height / 2]}; })"""
# The Diff's tab under a still pointer while its numbers change eight times: at every frame its colour, and whether it
# is the element it was; then its numbers, drawn and said.
CHANGING = """(async () => { const m = await import('./js/topline.js'), s = window.__ade.state(), first =
    document.querySelector('.tab-diff'), inks = new Set(); let same = true, n = 0;
  const frame = () => new Promise((done) => requestAnimationFrame(done));
  for (let i = 1; i <= 8; i++) { m.render({...s, rows: s.rows.map((r) => r.key === s.view.selected
      ? {...r, counts: {added: 100 + i, removed: 7}, counts_seen: false} : r)});
    for (let f = 0; f < 4; f++) { await frame(); const now = document.querySelector('.tab-diff'); n++;
      same = same && now === first; inks.add(getComputedStyle(now.firstChild).color); } }
  const seen = {same, frames: n, inks: [...inks], text: first.textContent, said: first.getAttribute('aria-label')};
  m.render(s); return {...seen, back: first.textContent}; })()"""


async def move(page, x: float, y: float) -> None:
    """The pointer to `x`, `y`, no button held."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})


async def less_motion(page, on: bool) -> None:
    """The person's wish for less motion, as the desktop tells the page."""
    value = "reduce" if on else "no-preference"                              # the media feature's two values
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": value}]})


class Answers(Surfaces):
    """The same surfaces; on each, what takes a press and does not answer the pointer."""

    def __init__(self, person):
        """`person`: the driver of the page."""
        super().__init__(person)
        self.judged = []                                                     # the kinds, as they came
        self.still, self.hid = {}, set()                                     # who did not answer; who had no place yet

    async def seen(self, name: str) -> None:
        """Wait until the surface `name` is drawn, then put the pointer on one of each new kind of it."""
        await until(self.page, SEEN % json.dumps({**DRAWN, **MORE}[name]), 15); await settle(0.35)  # its lists filled
        await self.page.eval(KEEP)                                           # the walk scrolls to what it judges
        await self.page.eval(f"({TAKES}, 1)")                                # what takes a press now
        for i, kind in enumerate(await self.page.eval(f"{KINDS}({json.dumps(self.judged)})")):  # the new ones
            await self.judge(name, i, kind)
        await move(self.page, *AWAY); await self.page.eval(BACK)             # no pointer, the lists where they were

    async def judge(self, name: str, i: int, kind: str) -> None:
        """The kind number `i` of this surface: its look without the pointer, then with it."""
        await move(self.page, *AWAY)                                         # no pointer
        spot = await self.page.eval(f"{SPOT}({i})")                          # where a press lands on it
        if spot is None:                                                     # behind another: elsewhere, or never
            return self.hid.add(kind)
        self.judged.append(kind)                                             # once
        rest = await self.page.eval(f"{LOOK}({i})")                          # as drawn alone
        await move(self.page, *spot)                                         # on it
        if await self.page.eval(f"{LOOK}({i})") != rest:                     # something changed at once
            return
        await settle(0.2)                                                    # or after a fade
        if await self.page.eval(f"{LOOK}({i})") == rest:                     # nothing did
            who = await self.page.eval(f"{MAY}({i})")                        # one that need not
            self.still.setdefault(who or name, []).append(kind)


async def beyond(s: Answers) -> None:
    """Five things the reader's guard does not open: a fold of New session, the order's way back, the strip's list, the
    arrow of a hidden key menu, the question of a closing window."""
    await command(s.page, "select", {"session": GUIDE, "now": True}); await to_list(s.page)  # the guide again
    await s.person.key("n"); await s.seen("a fold"); await s.left("a fold", "Escape")  # folded, as it opens
    await to_list(s.page); await s.person.key("m"); await until(s.page, SEEN % "'.row-move'")  # each row's controls
    await click(s.person, "#sessions .row.selected .row-move:not(.idle)"); await s.seen("the way back")  # one step
    await click(s.person, ".order-back"); await s.left("the way back", "Escape")  # the usual order, the mode left
    await click(s.person, "#strip .more"); await s.seen("the strip's list")  # the subagents that have no room
    await s.left("the strip's list", "Escape")                               # as every list
    await command(s.page, "setting", {"name": "quick_commands", "value": "asked"})  # and what shows it again,
    await command(s.page, "edge-peek", {"value": "off"})                     # while the edge itself shows nothing
    await s.seen("the corner's arrow")
    await with_window(s.person); await asks(s.page, TWO); await s.seen("a closing window")  # the page again, asked


async def every(person, _app) -> dict:
    """Every surface of the page, once."""
    await listening(person.page); await less_motion(person.page, True)       # who listens to a press; no fades
    s = Answers(person)                                                      # what is found
    await list_and_modes(s); await panels(s); await pane(s); await another_cli(s); await beyond(s)  # one page for all
    return {"still": s.still, "never": sorted(s.hid - set(s.judged)), "count": len(s.judged),
            "kinds": s.judged}


def test_what_takes_a_press_answers_the_pointer(tmp_path, request):
    """Catches: a word, a row, an icon or an edge that looks the same with the pointer on it, on any surface,
    whoever adds it."""
    scenes = ("whole", "file_pane", "account", "shell", "tests.fakes.clis.described")  # two coding CLIs
    seen = run_pair(tmp_path, request, scenes, every)                        # one start of the page
    print(json.dumps({**seen, "kinds": None}, indent=1, ensure_ascii=False))  # every value but the long list
    assert set(seen["still"]) == {
        "the open tab", "the shown subagent", "the selected row", "the control of an open menu"}  # and nobody else
    assert seen["never"] == []                                               # each had a place to be pressed somewhere
    assert seen["count"] > 120                                               # the walk is the whole page's


async def words(person, _app) -> dict:
    """Each word at rest and under the pointer, in the four palettes; the same two values with less motion; the Diff's
    tab under a still pointer while its numbers change."""
    page, seen = person.page, {}                                             # page 1; palette → word → both looks
    await unfolded(person, GUIDE); await until(page, SEEN % json.dumps("#strip .entry:not(.on)"), 15)  # all drawn
    await until(page, SEEN % json.dumps(".tab-diff .added"), 15)             # its numbers too
    for palette in PALETTES:                                                 # each
        await command(page, "palette", {"name": palette})
        await until(page, f"window.__ade.state().settings.values.palette === '{palette}'")
        pushed = await page.eval("(({vars: v}) => [v['--accent-word'], v['--accent'], v['--ground']])"
                                 "(window.__ade.state().settings)")          # the word's colour, the lines', the ground
        seen[palette] = {"pushed": pushed}
        for name, sel in {**WORDS, **KEPT}.items():                          # one after the other
            await move(page, *AWAY); await settle(0.2); rest = await page.eval(f"{WORD}({json.dumps(sel)})")
            await move(page, *rest["at"]); await settle(0.2); on = await page.eval(f"{WORD}({json.dumps(sel)})")
            seen[palette][name] = {"rest": rest, "on": on}
    await command(page, "palette", {"name": "haides"})                       # as it was
    await until(page, "window.__ade.state().settings.values.palette === 'haides'")
    await move(page, *seen["haides"]["a closed tab"]["rest"]["at"]); await settle(0.25)  # and it stays there
    seen["changing"] = await page.eval(CHANGING); await less_motion(page, True)
    seen["still"] = {name: (await page.eval(f"{WORD}({json.dumps(sel)})"))["fade"][1] for name, sel in WORDS.items()}
    return seen


def test_a_word_that_can_be_pressed_takes_the_accent_under_the_pointer_alone(tmp_path, request):
    """Catches: a word that stays grey, one that does not read, a number or a mark lit with it, a word that grows, moves
    or is underlined, the open session's name still (a double press renames it), a tab made anew under a still pointer."""
    seen = run_pair(tmp_path, request, ("whole",), words)                    # one start of the page
    for palette in PALETTES:                                                 # each on its own ground
        word, accent, ground = seen[palette]["pushed"]                       # what was sent
        assert contrast(word, ground) >= 4.5 and (word == accent) == (palette != "haides-light")  # it reads
        for name in (*WORDS, *KEPT):                                         # each word
            rest, on = seen[palette][name]["rest"], seen[palette][name]["on"]
            ink = {look: hexed(channels(seen[palette][name][look]["ink"])) for look in ("rest", "on")}
            print(palette, name, ink)                                        # before any is judged
            assert ink["on"] == (word if name != "the shown subagent" else ink["rest"]), (palette, name)  # lit; or as it was
            assert ink["rest"] != word, (palette, name)                      # never at rest
            assert {**on, "ink": ""} == {**rest, "ink": ""}, (palette, name)  # and nothing else changed
            assert name in KEPT or {float(t[:-1]) for t in rest["fade"][1].split(", ")} == {0.12}, (palette, name)
    assert set(seen["still"].values()) == {"0s"}                             # less motion: at once
    held = seen["changing"]                                                  # the pointer on the Diff's tab
    assert held["same"] and held["frames"] == 32 and [hexed(channels(ink)) for ink in held["inks"]] == [
        seen["haides"]["pushed"][0]]                                         # one element, never grey
    assert (held["text"], held["said"]) == ("Diff +108,-7", "Diff, 108 lines added, 7 removed")  # its last numbers
    assert held["back"] != held["text"]                                      # then the state's own again
