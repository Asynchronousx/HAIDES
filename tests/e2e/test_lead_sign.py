"""The sign of the session that leads the others, Cerberus, read pixel by pixel where it stands over a session, in
headless Chrome on the fake app: at the zooms 100, 110, 125 and 140 %, on screens of 1, 1.25, 1.5 and 2, in a dark
palette and a light one; off, under the pointer, and on. Each picture is one of his drawings, every cell the same whole
number of pixels and every letter one colour: off he is grey, under the pointer teal and a little larger, his eyes the
ground both times; on he is teal at rest, his eyes the palette's red. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_lead_sign.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e import cdp                                                    # the browser's flags
from tests.e2e.lead_page import LEAD, ROLE, ROWS, SCENES, SIGN, allows, in_front, leads  # the sign, and who leads
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import move                                         # the pointer
from tests.e2e.test_cells import SCREENS, ZOOMS                              # the same screens and zooms
from tests.e2e.test_window import until                                      # a page condition
from tests.unit.test_cerberus_cells import SIZES                             # his drawings

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WINDOW = "1280,860"                                                          # in the page's pixels, on every screen
AWAY = (700, 500)                                                            # nothing answers there
READ = """(async (png) => { const box = [...document.querySelectorAll('.lead-ctl .icon')].find((e) => e.getClientRects().length)
    .getBoundingClientRect(), scale = devicePixelRatio, room = 5;
  const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0)), map = await createImageBitmap(new Blob([bytes]));
  const pen = new OffscreenCanvas(map.width, map.height).getContext('2d'); pen.drawImage(map, 0, 0);
  const w = Math.ceil((box.width + 2 * room) * scale), h = Math.ceil((box.height + 2 * room) * scale);
  const d = pen.getImageData(Math.floor((box.left - room) * scale), Math.floor((box.top - room) * scale), w, h).data;
  return [...Array(h).keys()].map((y) => [...Array(w).keys()].map((x) => `rgb(${d.slice(4 * (y * w + x), 4 * (y * w + x) + 3).join(', ')})`)); })"""


def read_as(rows: "list[list[str]]") -> "tuple[int, dict] | None":
    """How high the picture of a sign is, and the colour of each of its letters; None when it is none of the drawings."""
    ground = rows[0][0]                                                      # what it stands on
    lines = [y for y, row in enumerate(rows) if set(row) != {ground}]
    across = [x for x in range(len(rows[0])) if any(row[x] != ground for row in rows)]
    ink = [row[across[0]:across[-1] + 1] for row in rows[lines[0]:lines[-1] + 1]]
    for size in SIZES:                                                       # which one it is
        by, over = divmod(len(ink), len(size))
        if over or not by or len(ink[0]) != by * len(size[0]):
            continue
        said: dict = {}                                                      # a letter → the colours it is drawn in
        for y, row in enumerate(ink):
            for x, colour in enumerate(row):
                said.setdefault(size[y // by][x // by], set()).add(colour)
        if said["."] == {ground} and all(len(one) == 1 for one in said.values()):
            return len(ink), {letter: one.pop() for letter, one in said.items()}
    return None                                                              # blurred, uneven, or another drawing


async def look(page) -> list:
    """The sign over the session as a picture has it."""
    await settle(0.4)                                                        # its colour, soft both ways, has come
    got = await page.send("Page.captureScreenshot", {"format": "png"}, timeout=60)
    return read_as(await page.eval(f"{READ}({json.dumps(got['data'])})"))


async def checks(person, _app) -> dict:
    """Each palette at each zoom: off, pointed at, on."""
    page, seen = person.page, {}
    await unfolded(person)
    await page.send("Emulation.clearDeviceMetricsOverride")                  # the screen Chrome was started on
    lead = (await page.eval(ROWS))["lead"]
    await in_front(page, lead); await allows(page); await until(page, SIGN)
    for palette in ("haides", "haides-light"):
        await command(page, "palette", {"name": palette})
        await until(page, f"window.__ade.state().settings.values.palette === {json.dumps(palette)}")
        ink = {name: await page.eval(f"{ROLE}({json.dumps(name)})") for name in ("dim", "accent", "accent-word", "red", "ground")}
        for zoom in ZOOMS:
            await command(page, "zoom", {"percent": zoom}); await move(page, *AWAY)
            one = seen[f"{palette} {zoom}"] = {"ink": ink, "off": await look(page)}
            await person.shot(f"lead-sign-{palette}-{zoom}")
            await move(page, *(await page.eval(SIGN))["at"]); one["pointed"] = await look(page)
            await leads(page, lead); await move(page, *AWAY); one["on"] = await look(page)
            await command(page, "lead-off"); await until(page, f"{LEAD} === null")
    return {"scale": await page.eval("devicePixelRatio"), "looks": seen}


@pytest.mark.parametrize("scale", SCREENS)
def test_he_is_one_of_his_drawings_in_every_state(tmp_path, request, monkeypatch, scale):
    """Chrome is started on a screen of each scale (`test_cells` says why)."""
    monkeypatch.setattr(cdp, "FLAGS", (*cdp.FLAGS, f"--force-device-scale-factor={scale}",
                                      f"--window-size={WINDOW}"))
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(json.dumps(seen["looks"]))                                         # before any is judged
    assert seen["scale"] == scale
    for name, one in seen["looks"].items():
        ink, off, pointed, on = (one[k] for k in ("ink", "off", "pointed", "on"))
        assert off and pointed and on, (name, one)                           # Catches: a cell cut or blurred at its edge
        # Catches: a state in another one's colour, an eye lit where nobody leads, or dark where one does.
        assert [off[1]["#"], pointed[1]["#"], on[1]["#"]] == [ink["dim"], ink["accent-word"], ink["accent"]], name
        assert [off[1]["e"], pointed[1]["e"], on[1]["e"]] == [ink["ground"], ink["ground"], ink["red"]], name
        assert [off[1]["b"], pointed[1]["b"], on[1]["b"]] == [ink["dim"], ink["accent-word"], ink["red"]], name  # wider where he leads
        assert len(set(on[1].values())) == 5, name                           # his ears and his muzzles in tones of their own
        # Catches: a sign that does not grow, or one that is as large at rest as under the pointer.
        assert 1 < pointed[0] / off[0] <= 1.35 and on[0] == off[0], name
