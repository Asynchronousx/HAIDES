"""The «ready» mark (18 December), in headless Chrome on the fake app with the scene `ready_mark`: the row `HERE` in the
pane, the row `FINISH` ends its turn while nobody looks at it. The stand-in of `test_notify_page` is installed first
(no desktop notification is ever made).

Checked in one run, every value read, then judged: the ready row's mark is the round `●` of every state (never the
hollow one), in its own green, the value picked on the board in each of the four palettes (within 6 a channel),
never the accent, orange nor the palette's green; its glow is the orange dot's (the same radius, the same colour at
80 %) and nothing moves on it, neither the dot nor its `::after`; its second line says its folder and «ready»; the
notice's line carries the same mark and the word «ready»; the filter `ready` keeps that row alone, `working` drops it,
`turn` finds the idle rows and not it; opened by a click (Help, open over the terminal, closes), it is an idle row
again. The pictures of the built page are taken here
(`--shots DIR`): the list and the notice's line in each palette, and Help's legend.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_ready_mark.py [--shots DIR]
"""
import base64                                                                # the crop's bytes
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import attach, lines_until                        # a row in the pane; the notice's lines
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_notify_page import install, restart                      # the stand-in; a row moved on
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.ready_mark import FINISH, HERE, IDLE, NEEDS, WORKS   # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PALETTES = ("haides", "haides-light", "dark", "light")                       # the four built in
PICKED = {"haides": [75, 163, 95], "haides-light": [1, 92, 47], "dark": [66, 200, 101],  # column 5 of the board,
          "light": [3, 91, 62]}                                              # as picked (corrections X1)
RGBA = r"""((css) => { const d = document.createElement('div'); d.style.color = css; document.body.append(d);
  const c = getComputedStyle(d).color; d.remove(); let m = c.match(/^rgba?\(([^)]*)\)$/);
  if (m) { const v = m[1].split(/[\s,/]+/).filter(Boolean).map(Number);
    return [v[0], v[1], v[2], v.length > 3 ? v[3] : 1]; }
  m = c.match(/^color\(srgb ([^)]*)\)$/);
  if (m) { const v = m[1].split(/[\s/]+/).filter(Boolean).map(Number);
    return [...v.slice(0, 3).map((x) => Math.round(x * 255)), v.length > 3 ? v[3] : 1]; }
  return c; })"""                                                            # a colour as [r, g, b, alpha]
DOT = r"""((key) => { const d = document.querySelector(`#sessions .row[data-key="${key}"] .dot`); if (!d) return null;
  const cs = getComputedStyle(d), ly = getComputedStyle(d, '::after'), s = cs.textShadow;
  const at = s.search(/\s-?[\d.]+px\s-?[\d.]+px\s-?[\d.]+px$/);
  return {cls: d.className, glyph: d.textContent, colour: RGBA(cs.color), shadow: at > 0 ? RGBA(s.slice(0, at)) : s,
    blur: at > 0 ? s.slice(at).trim().split(/\s+/)[2] : null, moving: cs.animationName, layer: ly.content,
    layer_moving: ly.animationName, animations: d.getAnimations({subtree: true}).length,
    where: [...d.closest('.row').querySelector('.where').children].map((e) => e.textContent).filter(Boolean).join(' ')}; })"""   # a row's dot as drawn, its second line
ROLES = "(() => Object.fromEntries(['accent', 'orange', 'green'].map((n) => [n, RGBA(`var(--${n})`)])))()"
NOTICE = """(async (key, number) => { const notice = await import(new URL('js/notice.js', document.baseURI).href);
  notice.render(window.__ade.state(), [{key, kind: 'finished', number}]); return 1; })"""  # a line, by the page's code
PAINTED = """(name => window.__ade.state().settings.values.palette === name
  && getComputedStyle(document.documentElement).getPropertyValue('--ready').trim()
     === window.__ade.state().settings.vars['--ready'])"""                   # the palette set, its green in the sheet
SHOWN = """(text => { const s = window.__ade.state().search;
  const drawn = [...document.querySelectorAll('#sessions .row')].map((r) => r.dataset.key); return s.text === text && JSON.stringify(drawn) === JSON.stringify(s.keys) && drawn; })"""
# the filter's words pushed and its rows drawn: the keys drawn
IN_VIEW = """(() => { const box = document.getElementById('panel').getBoundingClientRect();
  const r = document.querySelectorAll('.panel-help .help-legend .help-row')[2].getBoundingClientRect();
  return r.top >= box.top && r.bottom <= box.bottom; })()"""                # Help's «ready» line inside the panel
LEGEND = """(() => [...document.querySelectorAll('.panel-help .help-legend .help-row')].map((e) =>
  [e.firstElementChild.className, e.lastElementChild.textContent]))()"""    # Help's legend lines as drawn


def dot(key: str) -> str:
    """The page expression that reads the row `key`'s dot."""
    return f"(() => {{ const RGBA = {RGBA}; return {DOT}({json.dumps(key)}); }})()"  # one expression


async def finished(person) -> None:
    """The stand-in, the manager unfolded, `HERE` in the pane, then `FINISH` ends its turn: wait for its mark."""
    page = person.page                                                       # page 1
    await install(person, "granted")                                         # no desktop notification ever made
    await unfolded(person)                                                   # the manager at 1440x900
    await attach(page, HERE)                                                 # another row looked at
    await until(page, f"window.__ade.state().rows.some((r) => r.key === {json.dumps(FINISH)} && r.words === "
                      "'working')", 10.0)                                    # read once while it works
    await restart(page, FINISH)                                              # its turn ends, unseen
    await until(page, f"window.__ade.state().rows.some((r) => r.key === {json.dumps(FINISH)} && r.tone === "
                      "'ready')", 10.0)                                      # stamped and pushed


async def crop(person, key: str) -> None:
    """The row `key` at twice its size, as drawn now: `mark-2x.png` among the pictures."""
    box = await person.page.eval(f"""(r => [r.left, r.top, r.width, r.height])(document.querySelector(
      '#sessions .row[data-key="{key}"]').getBoundingClientRect())""")    # the row's box
    clip = dict(zip(("x", "y", "width", "height"), box), scale=2)            # twice its size
    shot = await (await person.front()).send("Page.captureScreenshot", {"format": "png", "clip": clip})
    (person.dir / "mark-2x.png").write_bytes(base64.b64decode(shot["data"]))  # beside the other pictures


async def palettes(person, seen: dict) -> None:
    """In each palette: the ready dot, the roles beside it, the list's picture and the notice's line's picture."""
    page = person.page                                                       # page 1
    for n, name in enumerate(PALETTES, 1):                                   # each palette
        assert (await command(page, "palette", {"name": name}))["ok"]       # set
        await until(page, f"{PAINTED}({name!r})")                           # set, and drawn in it
        roles = await page.eval(f"(() => {{ const RGBA = {RGBA}; return {ROLES}; }})()")  # accent, orange, green
        seen["palettes"][name] = {"dot": await page.eval(dot(FINISH)), "roles": roles}
        await person.shot(f"ready-{name}")                                   # the list with the four kinds
        await page.eval(f"{NOTICE}({json.dumps(FINISH)}, {900 + n})")        # its line again, in this palette
        seen["notices"][name] = await lines_until(page, [FINISH])            # as drawn
        await person.shot(f"notice-{name}")                                  # the notice's line
    assert (await command(page, "palette", {"name": "haides"}))["ok"]       # as it was
    await until(page, "window.__ade.state().settings.values.palette === 'haides'")


async def filtered(page, text: str) -> list:
    """The rows drawn under the filter `text`."""
    assert (await command(page, "filter", {"text": text}))["ok"]            # the filter's words
    return await until(page, f"{SHOWN}({json.dumps(text)})")                 # the rows left, as drawn


async def checks(person, _app) -> dict:
    """The mark in the list, the notice, the four palettes, the filter, Help's legend, then the row opened."""
    page, seen = person.page, {"palettes": {}, "notices": {}}                # the page; what was found
    await finished(person)                                                   # `FINISH` ready
    seen["notice"] = await lines_until(page, [FINISH])                       # its «finished» line, as the event drew it
    seen["rows"] = {key: await page.eval(dot(key)) for key in (NEEDS, WORKS, FINISH, IDLE)}  # each kind's dot
    await crop(person, FINISH)                                               # the mark at twice its size
    await palettes(person, seen)                                             # the four palettes
    seen["filter"] = {text: sorted(await filtered(page, text)) for text in ("ready", "working", "turn")}
    assert (await command(page, "filter", {}))["ok"]                         # the line closed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # `?`'s action
    await until(page, "document.querySelectorAll('.panel-help .help-legend .help-row').length === 9", 10.0)
    seen["legend"] = await page.eval(LEGEND)                                 # its lines
    await page.eval("(document.querySelectorAll('.panel-help .help-legend .help-row')[2]"
                    ".scrollIntoView({block: 'center'}), 1)")               # the legend in sight, for the picture
    await until(page, IN_VIEW)                                               # scrolled to it
    await person.shot("help-haides")                                         # Help with its legend
    await click_row(person, FINISH)                                          # a click: Help closes, it is looked at
    seen["opened"] = await until(page, f"(d => d && d.cls === 'dot dim' && d)({dot(FINISH)})", 10.0)
    return seen                                                              # for the assertions


def near(a: list, b: list, most: int) -> bool:
    """Every channel of `a` within `most` of `b`'s."""
    return all(abs(x - y) <= most for x, y in zip(a[:3], b[:3]))            # r, g, b


def test_a_session_finished_unseen_carries_a_lit_still_green_mark(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, ("ready_mark",), checks)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rows, mark = seen["rows"], seen["rows"][FINISH]                          # each kind; the ready row's
    # Catches: a ready row drawn as idle, as working, or with a shape of its own (a hollow dot, a check, an icon).
    assert (mark["cls"], mark["glyph"], mark["where"]) == ("dot ready", "●", "books ready"), mark
    assert [rows[k]["cls"] for k in (NEEDS, WORKS, IDLE)] == ["dot orange", "dot alive", "dot dim"]
    # Catches: a mark that moves (a breath of its own, the working dot's aura layer copied onto it).
    assert (mark["moving"], mark["layer"], mark["layer_moving"], mark["animations"]) == ("none", "none", "none", 0)
    # Catches: a glow of another size than the orange dot's, or none.
    assert mark["blur"] == rows[NEEDS]["blur"] and mark["blur"] is not None, (mark, rows[NEEDS])
    for name, got in seen["palettes"].items():                               # each palette
        colour, roles = got["dot"]["colour"], got["roles"]                   # the dot; accent, orange, green
        # Catches: a green other than the one picked on the board, or the accent, orange or the palette's own green.
        assert near(colour, PICKED[name], 6), (name, colour, PICKED[name])
        assert all(not near(colour, roles[role], 6) for role in roles), (name, colour, roles)
        # Catches: a glow in another colour than the dot's, or at another share than the orange dot's 80 %.
        assert got["dot"]["shadow"][:3] == colour[:3] and abs(got["dot"]["shadow"][3] - 0.8) < 0.01, (name, got)
    # Catches: a notice line that names the event without the list's mark, or with other words.
    line = seen["notice"][0]                                                 # the line the event drew
    assert (line["dot_cls"], line["dot"], line["words"]) == ("dot ready", "●", "ready"), line
    assert all(lines[0]["dot_cls"] == "dot ready" for lines in seen["notices"].values()), seen["notices"]
    # Catches: a filter word that misses the ready row, keeps it under `working`, or finds it under `turn`.
    assert seen["filter"] == {"ready": [FINISH], "working": [WORKS], "turn": [HERE, IDLE]}, seen["filter"]
    # Catches: Help that does not explain the mark, or explains it with another class than the list's.
    assert seen["legend"][2] == ["help-name dot ready", "ready: finished, not looked at yet"], seen["legend"]
    # Catches: a mark that stays once the row is looked at.
    assert (seen["opened"]["cls"], seen["opened"]["where"]) == ("dot dim", "books"), seen["opened"]
