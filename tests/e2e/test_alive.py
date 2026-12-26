"""What works is the accent whole and its aura breathes, in one phase; what needs you glows, still; an idle dot is
quieter. In headless Chrome on the fake app with the scene `alive` at 1440×900. No session is started: a selected row
attaches the fake app's `cat`.

B1. Every working mark, the three working rows' dots, the two running subagents' `◐` in the strip, help's legend dot
    and the notice's dot (a line drawn for a working row), is the accent, opacity 1, no animation and no `text-shadow`
    of its own; its aura is a layer of its own (`::after`, the mark's glyph in no colour, over it, no touch), whose
    static `text-shadow` is the aura's full form (`--s8`, the accent at 80 %) and whose opacity breathes by the one
    animation `breath`: 2.4 s, ease-in-out, endless; sampled over a period, the rows' and the strip's marks keep
    opacity 1 at every moment while their layer's opacity goes from about 0 to about 1 (the person: «at a first
    glance i need to look carefully to understand if they're working or not»). Only opacity moves: nothing repaints.
B2. One phase: every breath's `startTime` modulo its period is the same, also for a dot whose row went back to work a
    second later (two restarts), for a notice drawn later, and for the dots of the bar hidden and shown again.
B3. A subagent's tool dot stays green and still; the cards' spinner is the accent.
B4. An orange dot glows, still (`--s8`, the orange at 80 %), its colour the orange; a dim one has no glow and is
    quieter (a share of `dim`).
B5. Under `prefers-reduced-motion: reduce`: no animation, the mark at opacity 1 with no shadow of its own, its layer
    still with the aura at half (the breath's middle: `--s4`, the accent at 40 %); the working row's second line says
    «working».

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_alive.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import IN, TO_TERM                               # where the keys are; to the terminal
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.switcher_page import chord                                    # the switch's chord on the page
from tests.e2e.test_dots import QUIET                                        # an idle dot's quieter tone
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.alive import NAMES, NEEDS, ONE, RUNNING, THREE, TURN, TWO  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MARKS = """(() => [...document.querySelectorAll('.alive')].filter((e) => e.getClientRects().length).map((e) => {
  const cs = getComputedStyle(e), ly = getComputedStyle(e, '::after'), row = e.closest('.row');
  const where = row ? 'row' : e.closest('#strip') ? 'strip' : e.closest('#notice') ? 'notice' : e.closest('#panel') ?
    'legend' : 'other';
  return {where, name: row ? row.querySelector('.name').textContent : null, colour: cs.color, opacity: cs.opacity,
    own: cs.textShadow, moving: cs.animationName, glyph: e.textContent,
    layer: {content: ly.content, colour: ly.color, position: ly.position, events: ly.pointerEvents, shadow: ly.textShadow,
      opacity: ly.opacity},
    timing: ly.animationTimingFunction, count: ly.animationIterationCount,
    breath: e.getAnimations({subtree: true}).filter((a) => a.animationName === 'breath').map((a) => {
      const p = Number(a.effect.getTiming().duration), ph = ((a.startTime % p) + p) % p;
      return {play: a.playState, period: p, layer: a.effect.pseudoElement, off: Math.round(Math.min(ph, p - ph))};
    })}; }))()"""  # every mark at work: the mark itself, its layer, the layer's breath
BREATHS = """((d) => d.getAnimations({subtree: true}).filter((a) => ['breath', 'breath-ground'].includes(a.animationName)).map((a) => {
  const p = Number(a.effect.getTiming().duration), ph = ((a.startTime % p) + p) % p;
  return {name: a.animationName, off: Math.round(Math.min(ph, p - ph))}; }))"""  # a dot's breaths: by name, phase
DOT = """(n => { const r = [...document.querySelectorAll('#sessions .row')].find((e) =>
  e.querySelector('.name').textContent === n), d = r.querySelector('.dot'), cs = getComputedStyle(d);
  const b = BREATHS(d); return {cls: d.className, colour: cs.color, shadow: cs.textShadow,
    layer: getComputedStyle(d, '::after').content,
    words: r.querySelector('.words').textContent, breath: b.length, names: b.map((x) => x.name),
    offs: b.map((x) => x.off)}; })""".replace("BREATHS", BREATHS)  # one row's dot by name; its breaths, either name
MARKED = """(() => { const d = document.querySelector('#app > .switcher .switch-entry.marked .dot');
  if (!d) return null; const cs = getComputedStyle(d), b = BREATHS(d); return {cls: d.className, colour: cs.color,
    shadow: cs.textShadow, layer: getComputedStyle(d, '::after').content, names: b.map((x) => x.name),
    offs: b.map((x) => x.off)}; })()""".replace(
    "BREATHS", BREATHS)                                                      # the switcher's marked entry's dot
SAMPLES = """(async () => { const marks = [...document.querySelectorAll('#sessions .alive, #strip .alive')]
  .filter((e) => e.getClientRects().length), out = marks.map((e) => ({where: e.closest('.row') ? 'row' : 'strip',
  opacity: new Set(), own: new Set(), shadow: new Set(), layer: []}));
  for (let i = 0; i < 13; i++) { marks.forEach((e, k) => { const cs = getComputedStyle(e), ly = getComputedStyle(e, '::after');
    out[k].opacity.add(cs.opacity); out[k].own.add(cs.textShadow); out[k].shadow.add(ly.textShadow);
    out[k].layer.push(+ly.opacity); });
    await new Promise((r) => setTimeout(r, 200)); }
  return out.map((m) => ({where: m.where, opacity: [...m.opacity], own: [...m.own], shadows: [...m.shadow],
    layers: new Set(m.layer).size, low: Math.min(...m.layer), top: Math.max(...m.layer)})); })()"""  # 13 moments, 200 ms
                                                                             # apart: over a whole period
SPIN = """(() => { const c = document.createElement('div'); c.className = 'pane-card'; c.dataset.kind = 'attaching';
  c.innerHTML = '<div class="pane-card-title">x</div>'; document.body.append(c);
  const v = getComputedStyle(c.firstChild, '::before').color; c.remove(); return v; })()"""  # the spinner's colour
TOOL = """(() => { const d = document.querySelector('#session-tab .agent-view .item.tool .dot');
  return d && {colour: getComputedStyle(d).color, moving: d.getAnimations().length}; })()"""  # the tool's dot
NOTICE = """(async (k) => { const n = await import(new URL('js/notice.js', document.baseURI).href);
  n.render(window.__ade.state(), [{key: k, kind: 'finished'}]); return 1; })"""  # a line drawn for a row at work


def tone(key: str, value: str) -> str:
    """A page condition: the row `key` pushed with the tone `value`."""
    return f"window.__ade.state().rows.some((r) => r.key === {key!r} && r.tone === {value!r})"


async def roles(page) -> dict:
    """The roles read here, as computed."""
    return {n: await page.eval(f"{ROLE}({n!r})") for n in ("accent", "green", "orange", "dim", "ground")}


async def again(page, key: str, value: str) -> None:
    """A restart of a working row (the scene moves it on), until it is pushed with the tone `value`."""
    assert (await command(page, "restart", {"session": key}))["ok"]          # read at once by the restart
    await until(page, tone(key, value), 10.0)                                # pushed


async def switched(person) -> dict | None:
    """The switcher opened from the terminal, its mark moved down to a working entry; that entry's dot, then closed."""
    page = person.page                                                       # page 1
    await page.eval(TO_TERM); await until(page, f"{IN}('#term')")            # the keys in the terminal
    await chord(page); await until(page, f"{IN}('.switcher')")               # the box holds them
    marked = None                                                            # not read yet
    for _ in range(6):                                                       # at most every entry once
        marked = await page.eval(MARKED)                                     # the marked entry's dot
        if marked and "alive" in marked["cls"].split():                      # a working one
            break                                                            # read
        await person.key("ArrowDown"); await asyncio.sleep(0.3)              # the next entry
    await person.key("Escape"); await until(page, f"{IN}('#term')")         # closed, the keys back
    return marked                                                            # as drawn while marked


async def checks(person, _app) -> dict:
    """B1-B6, on one page."""
    page, seen = person.page, {}                                             # page 1; what was found
    await unfolded(person)                                                   # the manager, nothing selected
    seen["roles"] = await roles(page)                                        # the tones
    seen["roles"]["quiet"] = await page.eval(QUIET)                          # an idle dot's
    await command(page, "select", {"session": ONE})                          # the row with subagents
    await until(page, "document.querySelectorAll('#strip .mark.alive').length === 2", 15.0)  # B1: its strip
    await asyncio.sleep(0.6)                                                 # every breath started
    seen["first"] = await page.eval(MARKS)                                   # rows and strip
    seen["samples"] = await page.eval(SAMPLES)                               # B1: over one period
    await person.shot("alive-dots")                                          # for a person to judge
    seen["spin"] = await page.eval(SPIN)                                     # B3
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # the legend
    await until(page, "!!document.querySelector('#panel .alive')")
    await asyncio.sleep(0.3)                                                 # its breath started
    seen["legend"] = [m for m in await page.eval(MARKS) if m["where"] == "legend"]
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await command(page, "wing", {"wing": "bar", "shown": False})             # B2: the bar hidden
    await until(page, "document.getElementById('bar').hidden")
    await asyncio.sleep(1.0)                                                 # a second away
    await command(page, "wing", {"wing": "bar", "shown": True})              # and shown again
    await until(page, "!document.getElementById('bar').hidden")
    await again(page, TWO, "ready"); await again(page, TWO, "alive")         # its turn ended unselected (ready),
                                                                             # back to work a second later
    await page.eval(f"{NOTICE}({THREE!r})")                                  # a notice drawn now
    await asyncio.sleep(0.4)                                                 # its breath started
    seen["later"] = await page.eval(MARKS)                                   # every mark again
    seen["needs"] = await page.eval(f"{DOT}({NAMES[NEEDS]!r})")              # B4
    seen["turn"] = await page.eval(f"{DOT}({NAMES[TURN]!r})")
    await command(page, "show-subagent", {"agent": RUNNING[0]})              # B3: a running subagent's items
    seen["tool"] = await until(page, f"({TOOL})", 15.0)
    await command(page, "show-subagent", {})                                 # `main` again
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    await asyncio.sleep(0.3)                                                 # B5
    seen["reduced"] = await page.eval(MARKS)
    seen["reduced-row"] = await page.eval(f"{DOT}({NAMES[ONE]!r})")
    await page.send("Emulation.setEmulatedMedia", {"features": []})          # back
    return seen


def test_what_works_breathes_in_one_phase_and_what_needs_you_glows(tmp_path, request):
    """B1-B5."""
    seen = run_pair(tmp_path, request, ("alive",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role = seen["roles"]                                                     # the tones
    first, later = seen["first"], seen["later"]                              # B1, B2
    # Catches: a working mark in green or still, one left out, or another mark given the class.
    assert sorted((m["where"], m["name"]) for m in first) == [
        ("row", NAMES[ONE]), ("row", NAMES[THREE]), ("row", NAMES[TWO]), ("strip", None), ("strip", None)]
    assert [m["where"] for m in seen["legend"]] == ["legend"]
    for m in first + seen["legend"] + later:                                 # every mark at work
        _marked_whole_with_a_layer(m, role["accent"])                        # B1, B2
    _sampled(seen["samples"])                                                # B1, over a period
    # Catches: the notice's dot not drawn at work, or the marks of the bar shown again missing from the count.
    assert sorted(m["where"] for m in later) == ["notice", "row", "row", "row", "strip", "strip"]
    # Catches: the tool dot of a subagent's items turned to the accent or moving; the spinner left purple.
    assert seen["tool"] == {"colour": role["green"], "moving": 0} and seen["spin"] == role["accent"]
    needs, turn = seen["needs"], seen["turn"]                                # B4
    # Catches: an orange dot with no glow or another, a glow on a dot that does not need you, or a breathing orange.
    assert needs["cls"] == "dot orange" and needs["shadow"].endswith(" 0px 0px 8px") and needs["breath"] == 0
    assert needs["shadow"].startswith("color(srgb") and "/ 0.8)" in needs["shadow"], needs
    assert needs["colour"] == role["orange"], needs                          # unchanged: orange, still, its glow
    assert (turn["cls"], turn["shadow"], turn["breath"]) == ("dot dim", "none", 0)
    # Catches: an idle dot as bright as a working one (only the hue told them apart), or its tone not the quieter one.
    assert turn["colour"] == role["quiet"] != role["dim"], (turn, role)
    # Catches: a breath kept under reduced motion, a mark left half lit or with a shadow of its own, an aura gone or at
    # its top while still, or the words alone no longer saying it.
    assert seen["reduced"] and all((m["breath"], m["opacity"], m["own"]) == ([], "1", "none")
                                   for m in seen["reduced"]), seen["reduced"]
    for m in seen["reduced"]:                                                # each mark, still: its layer at half
        layer = m["layer"]                                                   # the mark's `::after`
        assert layer["opacity"] == "1" and layer["shadow"].endswith(" 0px 0px 4px") and "/ 0.4)" in layer["shadow"], m
    assert (seen["reduced-row"]["words"], seen["reduced-row"]["colour"]) == ("working", role["accent"])


def _marked_whole_with_a_layer(m: dict, accent: str) -> None:
    """B1, B2 for one working mark: the accent whole and still, its aura a layer of its own that breathes in phase."""
    # Catches: a mark of another colour, a faded mark, or a mark that animates or paints its own aura (a `text-shadow`
    # of the mark repaints the row at every frame).
    assert (m["colour"], m["opacity"], m["moving"], m["own"]) == (accent, "1", "none", "none"), m
    # Catches: no layer, a layer that is not the mark's own glyph, that shows a glyph of its own, takes a touch, moves
    # the row, or carries another aura than the orange dot's form in the accent.
    layer = m["layer"]                                                       # the mark's `::after`
    assert (layer["content"], layer["position"], layer["events"]) == (f'"{m["glyph"]}"', "absolute", "none"), m
    assert layer["colour"] == "rgba(0, 0, 0, 0)" and layer["shadow"].endswith(" 0px 0px 8px"), m
    assert layer["shadow"].startswith("color(srgb") and "/ 0.8)" in layer["shadow"], m
    # Catches: a second animation, another period, pace or count, or the breath left on the mark itself.
    assert (m["timing"], m["count"]) == ("ease-in-out", "infinite"), m
    assert [(b["play"], b["period"], b["layer"]) for b in m["breath"]] == [("running", 2400, "::after")], m
    # Catches: two marks out of step (a breath started with its row, its class, or its region shown again).
    assert m["breath"][0]["off"] == 0, m


def _sampled(samples: list) -> None:
    """B1 over a period: the rows' and the strip's marks, 13 moments each."""
    # Catches: a working mark that fades at its breath's low point (darker than an idle dot, the person's remark), a
    # mark with a shadow of its own at any moment, an aura whose form moves (a repaint), a layer that stands still or
    # never reaches its top; a mark left out of the sampling.
    assert sorted(m["where"] for m in samples) == ["row", "row", "row", "strip", "strip"], samples
    for m in samples:                                                        # each mark, 13 moments
        assert (m["opacity"], m["own"], len(m["shadows"])) == (["1"], ["none"], 1), m
        assert m["shadows"][0].endswith(" 0px 0px 8px") and m["layers"] >= 3 and m["low"] < 0.1 and m["top"] > 0.9, m
