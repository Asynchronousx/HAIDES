"""A row under the pointer stands on a band: in the left bar's two lists (a session, a line of the Files tree)
the row under the pointer stands on one flat petrol band across the whole bar (the accent mixed into
the ground, 8%); its name and its sign answer by the one rule (test_pointer_rule). On the fake app with the scene
`whole` at 1440×900, the guide's row attached, `docs` unfolded, `README.md` open; no session is started.

1. The bar shown, then a peek of it: for a session, a folder's line and a nested line that are neither
   selected nor open, from one picture of the page, the pixels 2 px inside the bar's two edges at the row's middle
   are the band's colour (±2 a channel) and the same two a row above and a row below are the ground; no box of the
   bar moved (its rows, lists and heads, and the bar); of its words the name alone changes. The selected session's
   row and the open file's row: no band, no change. The pointer gone: no band. A peek's rows stand where the bar's do.
2. The four built-in palettes: the band 1.10:1 or more on the ground, never stronger than the raised ground by more
   than 0.03, and every colour of a row's words 4.5:1 or more on it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_hover.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts
import re                                                                    # a colour's numbers

import pytest                                                                # the `browser` marker

from ade.model.palette import contrast                                       # the ratio the palettes are held to
from tests.e2e.look_a_page import ACCENT                                     # every element lit by the accent
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import attach_guide, move, peeked, settled, window  # the peek's rig
from tests.e2e.test_peek_focus import IN_FLOW                                # a region shown for real, in the grid
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = {"session": '#sessions .row[data-key="0000000a"]', "dir": '#files .tree-line[data-path="docs"]',
        "nested": '#files .tree-line[data-path="docs/style.md"]'}
KEPT = {"selected": "#sessions .row.selected", "open": "#files .tree-line.open-row"}  # rows with their own look
SPOT = """(sel => { const r = document.querySelector(sel).getBoundingClientRect(),
  b = document.getElementById('bar').getBoundingClientRect(), mid = r.top + r.height / 2;
  const y = Math.round(mid), h = Math.round(r.height), xs = [Math.floor(b.left) + 2, Math.ceil(b.right) - 3];
  return {at: [r.left + r.width / 2, mid], x: [r.left, r.right], rest: [b.left + 4, mid],
    points: [y, y - h, y + h].flatMap((v) => xs.map((x) => [x, v]))}; })"""  # a row: its middle, edges, neighbours
BOXES = """(() => [...document.querySelectorAll('#bar, #bar .section-head, #bar .list-body, #sessions .row, '
  + '#files .tree-line')].map((e) => e.getBoundingClientRect())
  .map((r) => [r.left, r.top, r.width, r.height]))()"""                     # every box of the bar
LOOK = """(sel => { const e = document.querySelector(sel), c = getComputedStyle(e);
  const said = (n) => [...n.childNodes].some((t) => t.nodeType === 3 && t.textContent.trim());
  return {ground: c.backgroundColor, shadow: c.boxShadow, outline: c.outlineStyle, clip: c.clipPath,
    words: [e, ...e.querySelectorAll('*')].filter(said).map((n) => getComputedStyle(n).color)}; })"""  # ground, words
PIXELS = """(async (png, points) => { const img = new Image(); img.src = 'data:image/png;base64,' + png;
  await img.decode(); const cx = new OffscreenCanvas(img.width, img.height).getContext('2d'); cx.drawImage(img, 0, 0);
  const k = window.devicePixelRatio, at = (x, y) => cx.getImageData(Math.round(x * k), Math.round(y * k), 1, 1).data;
  return points.map(([x, y]) => [...at(x, y)].slice(0, 3)); })"""          # the picture's pixels at `points`
VARS = "(() => window.__ade.state().settings.vars)()"                        # the palette as pushed
AWAY = (900, 600)                                                            # over the centre, off every list
PALETTES = ("haides", "haides-light", "dark", "light")                       # the built-in four
WORDS = ("--text", "--dim", "--orange", "--green", "--red", "--yellow")      # the colours of a row's words


def channels(css: str) -> "list[int]":
    """A computed colour's red, green and blue, 0 to 255 (`rgb(…)` or `color(srgb …)`)."""
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", css)][:3]         # the first three numbers
    return [round(n * 255) if css.startswith("color(") else round(n) for n in nums]  # as bytes


def hexed(rgb) -> str:
    """Three bytes as `#rrggbb`."""
    return "#" + "".join(f"{v:02x}" for v in rgb)                            # the palette module's format


def near(a, b, by: int = 2) -> bool:
    """Two colours within `by` on every channel."""
    return max(abs(x - y) for x, y in zip(a, b)) <= by                       # each channel


def rgb(colour: str) -> "list[int]":
    """A pushed colour `#rrggbb` as three bytes."""
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]                     # red, green, blue


def share(v: dict) -> "list[int]":
    """The band expected from a palette's pushed values: the accent's 8% mixed into the ground, channel by channel."""
    g, a = rgb(v["--ground"]), rgb(v["--accent"])                            # the two colours' bytes
    return [round(y + (x - y) * 0.08) for x, y in zip(a, g)]                 # ground moved toward the accent


async def pixels(page, points: list) -> list:
    """The colours at `points` in one picture of the page, two frames after the last change."""
    await frames(page)                                                       # the hover drawn
    shot = await page.send("Page.captureScreenshot", {"format": "png"}, timeout=60)  # the whole page
    return await page.eval(f"{PIXELS}({json.dumps(shot['data'])}, {json.dumps(points)})")


async def state(page, sel: str, points: list) -> dict:
    """The row `sel` as drawn now: the pixels at `points`, every box of the bar, the row's look, the accent's count."""
    return {"px": await pixels(page, points), "boxes": await page.eval(BOXES),
            "look": await page.eval(f"{LOOK}({json.dumps(sel)})"), "accent": sorted(await page.eval(ACCENT))}


async def rows(page, rest=None) -> dict:
    """Each row of `ROWS` and `KEPT`: at rest (the pointer at `rest`, or at the row's own height in the peek's margin)
    and under the pointer; then the pointer gone."""
    seen = {}                                                                # per row
    for key, sel in {**ROWS, **KEPT}.items():                                # each row
        spot = await page.eval(f"{SPOT}({json.dumps(sel)})")                 # where it is
        await move(page, *(rest or spot["rest"]))                            # off the rows
        before = await state(page, sel, spot["points"])                      # at rest
        await move(page, *spot["at"])                                        # on it
        seen[key] = {"spot": spot, "rest": before, "on": await state(page, sel, spot["points"])}
    await move(page, *(rest or seen["session"]["spot"]["rest"]))             # the pointer gone
    seen["gone"] = [await pixels(page, seen[key]["spot"]["points"]) for key in ROWS]  # each row's pixels again
    return seen                                                              # for the assertions


async def ready(page) -> None:
    """The guide attached, the bar shown for real, `docs` unfolded, `README.md` open."""
    await attach_guide(page)                                                 # the guide's terminal
    await command(page, "wing", {"wing": "bar", "shown": True})              # the bar shown
    await until(page, f"{IN_FLOW}('bar')")                                   # in the grid
    await page.eval("(document.querySelector('#files .tree-line.dir[data-path=\"docs\"]').click(), 1)")
    await until(page, "!!document.querySelector('#files .tree-line[data-path=\"docs/style.md\"]')")  # unfolded
    await page.eval("(document.querySelector('#files .tree-line[data-path=\"README.md\"]').click(), 1)")
    await until(page, "!!document.querySelector('#files .tree-line.open-row')")  # the open file's row
    await move(page, *AWAY); await asyncio.sleep(0.4)                        # off the lists


def judge(seen: dict, ground: list, where: str) -> None:
    """The band at both edges of each row's middle, the ground a row above and below; nothing else changed."""
    for key in ROWS:                                                         # the rows under the pointer
        rest, on = seen[key]["rest"], seen[key]["on"]                        # without and with the pointer
        band = channels(on["look"]["ground"])                                # the band's colour
        # Catches: a band that stops short of an edge (a list's padding, a scroller's clip), or one that bleeds
        # into the rows above and below.
        assert all(near(px, band) for px in on["px"][:2]), (where, key, on["px"], band)
        assert all(near(px, ground) for px in on["px"][2:]), (where, key, on["px"], ground)
        assert all(near(px, ground) for px in rest["px"][:2]), (where, key, rest["px"])  # none at rest
        # Catches: a band that moves a box (a padding, a border, a margin).
        assert on["boxes"] == rest["boxes"], (where, key)
        # Catches: more lit than the name (its folder, its state, its mark), or nothing.
        lit = [now for was, now in zip(rest["look"]["words"], on["look"]["words"]) if was != now]
        assert len(lit) == 1 and len(on["look"]["words"]) == len(rest["look"]["words"]), (where, key, lit)
    for key in KEPT:                                                         # the rows with their own look
        # Catches: the band drawn over the selection's own look (two marks on one row).
        assert seen[key]["on"]["px"] == seen[key]["rest"]["px"], (where, key)
        assert seen[key]["on"]["look"] == seen[key]["rest"]["look"], (where, key)
    # Catches: a band left behind when the pointer goes (a trail of rows).
    assert seen["gone"] == [seen[key]["rest"]["px"] for key in ROWS], where


def test_the_row_under_the_pointer_stands_on_one_band_across_the_bar(tmp_path):
    """Every value read once, the bar shown and peeked, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # scene `whole`
            page = person.page                                               # page 1
            await ready(page)                                                # the bar, a file open
            ground = rgb((await page.eval(VARS))["--ground"])                # the ground's bytes
            shown = await rows(page, AWAY)                                   # the bar shown
            await command(page, "wing", {"wing": "bar", "shown": False})     # the bar not shown
            await until(page, "document.getElementById('bar').hidden")
            await move(page, 720, 450); await move(page, 0, 450)             # rest at the left edge
            assert await peeked(page, "left"); await settled(page, "left")   # the list peeked
            return ground, shown, await rows(page)                           # and in the peek
    ground, shown, peek = asyncio.run(body())                                # one run
    print(json.dumps({"ground": ground, "shown": shown, "peek": peek}))      # every value, before any is judged
    judge(shown, ground, "shown"); judge(peek, ground, "peek")               # the band, both ways
    for key in ("session", "dir", "nested"):                                 # a session and the lines
        # Catches: the band's tone counted as the accent: its name is one more place, and so is a sign beside it.
        assert 1 <= len(shown[key]["on"]["accent"]) - len(shown[key]["rest"]["accent"]) <= 2, key
    for key in ROWS:                                                         # each row
        # Catches: a peek's widened list that moves its rows off where the bar shown has them.
        assert peek[key]["spot"]["x"] == shown[key]["spot"]["x"], key


async def palettes(page) -> dict:
    """On each built-in palette: the pushed values, the band's colour under the pointer, its two edge pixels."""
    seen = {}                                                                # per palette
    for name in PALETTES:                                                    # the four
        assert (await command(page, "palette", {"name": name}))["ok"]        # as its row in the settings does
        await until(page, f"window.__ade.state().settings.values.palette === {json.dumps(name)}")
        await move(page, *AWAY); await asyncio.sleep(0.5)                    # drawn, off the lists
        spot = await page.eval(f"{SPOT}({json.dumps(ROWS['session'])})")     # the session's row
        await move(page, *spot["at"])                                        # on it
        px = await pixels(page, spot["points"][:2])                          # its two edge pixels
        look = await page.eval(f"{LOOK}({json.dumps(ROWS['session'])})")     # the band
        seen[name] = {"vars": await page.eval(VARS), "band": channels(look["ground"]), "px": px}
    return seen                                                              # for the assertions


def test_the_band_is_seen_quieter_than_the_selection_and_keeps_the_words_legible(tmp_path):
    """The tone's three conditions, on the four built-in palettes."""
    async def body():
        async with window(tmp_path) as person:                               # scene `whole`
            await ready(person.page)                                         # the bar shown
            return await palettes(person.page)                               # the four
    seen = asyncio.run(body())                                               # one run
    numbers = {}                                                             # per palette, written out
    for name, got in seen.items():                                           # each palette
        v, band = got["vars"], hexed(got["band"])                            # the pushed values; the band
        words = {k: [contrast(v[k], v["--ground"]), contrast(v[k], band), contrast(v[k], v["--raised"])] for k in WORDS}
        numbers[name] = {"band": band, "a": contrast(band, v["--ground"]), "px": got["px"], "words": words,
                         "raised": contrast(v["--raised"], v["--ground"]),  # (a); (b)'s bound
                         "short": sorted(k for k, (_g, b, _r) in words.items() if b < 4.5)}  # (c) not held
    print(json.dumps(numbers))                                               # every number, before any is judged
    for name, n in numbers.items():                                          # each palette
        # Catches: a tone off the accent's 8%, or a band the picture does not show at the bar's edges.
        assert near(seen[name]["band"], share(seen[name]["vars"]), 1), (name, n["band"])
        assert all(near(px, seen[name]["band"]) for px in n["px"]), (name, n["px"])
        # Catches: a band too faint to see (a), or one stronger than the selection's raised ground (b).
        assert n["a"] >= 1.10 and n["a"] <= n["raised"] + 0.03, (name, n["a"], n["raised"])
        # Catches: a word made hard to read by the band (c), in any of the four.
        assert n["short"] == [], (name, n["words"])
