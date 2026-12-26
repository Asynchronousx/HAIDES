"""A sign made of cells (`js/cells`, cells.css): each cell is a whole number of the screen's own pixels. A made-up drawing
in sizes of 9, 12, 16, 18 and 20 cells stands on the fake app's page at places that are no whole pixel, at the zooms
100, 110, 125 and 140 % and on screens of 1, 1.25, 1.5 and 2, at rest, lit (as under the pointer) and lit with the
growth off (pressed, or less motion). Each picture is read pixel by pixel: the ink is the drawing itself, every cell
the same whole number of pixels, no pixel between the ink and the ground, and lit it is the larger size, whole too.
A page that has a sign drawn already follows another zoom and another screen.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_cells.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e import cdp                                                    # the browser's flags
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES, ZOOMS, SCREENS = (20, 18, 16, 12, 9), (100, 110, 125, 140), (1, 1.25, 1.5, 2)  # cells; the app's; the screen's
PLACES = ((10, 10), (60.3, 10.4), (110.5, 9.7), (160.77, 10.13))             # left and top, in the page's pixels
STATES = ("rest", "lit", "pressed")                                          # a row of signs each


def drawing(cells: int) -> "list[str]":
    """A picture with no two sides alike: a frame one cell wide, its corner open, and a mark inside."""
    rows = [["b" if 0 in (x, y) or cells - 1 in (x, y) else "." for x in range(cells)] for y in range(cells)]
    rows[0][0], rows[2][3], rows[cells - 3][2] = ".", "e", "b"               # which way it stands is seen
    return ["".join(row) for row in rows]                                    # as the table of a sign


TABLE = [drawing(n) for n in SIZES]                                          # finest first
PUT = """(async (table, places) => { const { cellSign } = await import('./js/cells.js');
  const over = document.createElement('div'); over.id = 'cells-try';
  over.style.cssText = 'position:fixed;inset:0;z-index:999;background:#fff;color:#000';
  ['rest', 'lit', 'pressed'].forEach((state, n) => places.forEach(([x, y]) => { const at = document.createElement('div');
    at.style.cssText = `position:absolute;left:${x}px;top:${y + 50 * n}px;--lit:${state === 'rest' ? 'no' : 'yes'};`
      + (state === 'pressed' ? '--grow:1' : ''); at.append(cellSign(table, 'icon', 'try')); over.append(at); }));
  document.body.append(over); return 1; })"""                                # the signs, over the whole window
READ = """(async (png, places) => { const scale = devicePixelRatio, out = [];
  const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0)), map = await createImageBitmap(new Blob([bytes]));
  const pen = new OffscreenCanvas(map.width, map.height).getContext('2d'); pen.drawImage(map, 0, 0);
  for (const n of [0, 1, 2]) for (const [x, y] of places) { const long = Math.floor(42 * scale);
    const d = pen.getImageData(Math.floor((x - 8) * scale), Math.floor((y + 50 * n - 8) * scale), long, long).data;
    out.push([...Array(long).keys()].map((r) => [...Array(long).keys()].map((c) => (
      { 0: '#', 255: '.' }[d[4 * (r * long + c) + 1]] || '?')).join(''))); }
  return out; })"""                                                          # each sign's surroundings, a letter a pixel


def inked(rows: "list[str]") -> "list[str]":
    """The picture cut to its ink."""
    lines = [i for i, row in enumerate(rows) if row.strip(".")]              # those with any
    columns = [i for i in range(len(rows[0])) if any(row[i] != "." for row in rows)]
    if not lines:
        return []                                                            # nothing drawn
    return [row[columns[0]:columns[-1] + 1] for row in rows[lines[0]:lines[-1] + 1]]


def cells_of(rows: "list[str]") -> "tuple[int, int] | None":
    """Which size of the drawing a picture is, and the pixels a cell has; None when it is none, pixel for pixel."""
    ink = inked(rows)                                                        # the sign alone
    for cells in SIZES:                                                      # each size
        by, over = divmod(len(ink), cells)                                   # the pixels a cell would have
        want = [row for row in drawing(cells) for _ in range(by)]            # as many lines a cell
        if ink and not over and ink == ["".join(("." if c == "." else "#") * by for c in row) for row in want]:
            return cells, by                                                 # the drawing itself
    return None                                                              # blurred, uneven, or not there


async def screen(page, scale: float) -> None:
    """The window on a screen of another scale, as the protocol makes believe."""
    await page.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800,
                                                           "deviceScaleFactor": scale, "mobile": False})


async def checks(person, _app) -> dict:
    """The signs put on the page once, then each zoom read; last, whether they follow another screen."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # drawn
    await page.send("Emulation.clearDeviceMetricsOverride")                  # the screen Chrome was started on
    scale = await page.eval("devicePixelRatio")                              # its scale
    await page.eval(f"{PUT}({json.dumps(TABLE)}, {json.dumps(PLACES)})")     # once: they follow what comes
    for zoom in ZOOMS:                                                       # as by the chords
        await command(page, "zoom", {"percent": zoom})
        await settle(0.4)                                                    # drawn again
        box = await page.eval("document.querySelector('#cells-try svg').getBoundingClientRect().width")
        got = await page.send("Page.captureScreenshot", {"format": "png"}, timeout=60)
        read = await page.eval(f"{READ}({json.dumps(got['data'])}, {json.dumps(PLACES)})")
        found = [cells_of(rows) for rows in read]                            # each sign
        seen[zoom] = {"box": round(box * scale, 2), "at": {                  # in the screen's pixels, and by state
            state: found[n * len(PLACES):(n + 1) * len(PLACES)] for n, state in enumerate(STATES)}}
    await person.shot("cells")                                               # for the eye
    await screen(page, 3)                                                    # moved to a finer one
    await settle(0.4)                                                        # told, and drawn again
    seen["moved"] = await page.eval("document.querySelector('#cells-try svg').getAttribute('viewBox')")
    return {"scale": scale, **seen}


@pytest.mark.parametrize("scale", SCREENS)
def test_every_cell_is_a_whole_number_of_the_screens_pixels(tmp_path, request, monkeypatch, scale):
    """Four zooms, four places, three states, on a screen of each scale: Chrome is started on it, since a scale that the
    protocol makes believe is laid out in the page's pixels and only then enlarged."""
    monkeypatch.setattr(cdp, "FLAGS", (*cdp.FLAGS, f"--force-device-scale-factor={scale}"))
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen)}")                                       # before any is judged
    assert seen.pop("scale") == scale                                        # really that screen
    # Catches: a sign that keeps the pixels of the screen it was first drawn on (22 px at 140 %, three of them each).
    assert seen.pop("moved") == "0 0 66 66"
    for zoom, one in seen.items():
        # Catches: a box of 22.5 of the screen's pixels, whose drawing is stretched over 22 or 23 of them.
        assert one["box"] == round(one["box"]), (zoom, one)
        # Catches: a blurred edge, a cell one pixel wider than the next, a sign that stayed as the last zoom had it.
        assert all(all(found) for found in one["at"].values()), (zoom, one)
        size = {state: {cells * by for cells, by in found} for state, found in one["at"].items()}  # in the screen's pixels
        assert all(len(sizes) == 1 for sizes in size.values()), (zoom, one)  # the same wherever it stands
        rest, lit, pressed = (sizes.pop() for sizes in size.values())
        # Catches: a size taken that leaves the box half empty; one that is larger than its box.
        assert one["box"] * 0.8 <= rest <= one["box"], (zoom, one)
        # Catches: a sign that does not grow under the pointer, or by half; one that stays large while it is pressed.
        assert 1 < lit / rest <= 1.3 and pressed == rest, (zoom, one)
