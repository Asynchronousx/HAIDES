"""No sign made of cells has a soft edge, wherever the page puts it, also where the browser smooths every edge whatever
the sheet asks, as the one on a Mac does: the top bar, the list's heads, its headings by CLI and its groups, the line
over the session, the key menu, every panel and every menu. A sign that is moved after the layout (`translate`) by a
part of a pixel is soft there; one that the layout places stands on whole pixels. The page is told to smooth them, then
each sign is read in a picture of the window: the ground and the sign's own tones, no colour between them. In headless
Chrome on the fake app with accounts of five CLIs, in two fonts whose capitals stand half a pixel apart, on a screen of
one pixel a pixel and on one of two, as a Mac has them. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_signs_sharp.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e import cdp                                                    # the browser's flags
from tests.e2e.capitals_page import HIDDEN, dots, menus, panels              # every panel and menu, opened in turn
from tests.e2e.groups_page import group, pushed                              # a group as a caller makes it; the order
from tests.e2e.lead_page import SIGN, allows                                 # the setting; the sign over the session
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.five_accounts", "tests.fakes.clis.stopping")  # five CLIs, sessions that can hide
GUIDE = "0000000d"                                                           # the session with seven pages
FONTS = ("Hack Nerd Font Mono", "Adwaita Mono")           # their capitals: half a pixel apart
SMOOTH = """(() => { const s = document.createElement('style'); s.textContent = `.icon.cells, .icon.cells * { shape-rendering:
  auto !important } * { box-shadow: none !important; text-shadow: none !important }`; document.head.append(s); return 1; })()"""
SOFT = """(async (png, root) => { const scale = devicePixelRatio, out = [];
  const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0)), map = await createImageBitmap(new Blob([bytes]));
  const pen = new OffscreenCanvas(map.width, map.height).getContext('2d'); pen.drawImage(map, 0, 0);
  const whole = (e, b) => { for (let p = e.parentElement; p; p = p.parentElement) { const c = p.getBoundingClientRect();
    if (getComputedStyle(p).overflow !== 'visible' && (b.top < c.top || b.bottom > c.bottom || b.left < c.left || b.right > c.right))
      return false; } return b.top >= 1 && b.bottom < innerHeight - 1; };
  for (const at of document.querySelectorAll(root)) for (const e of at.querySelectorAll('svg.cells:not(.lined)')) {
    const b = e.getBoundingClientRect(); if (!b.width || !e.checkVisibility({ visibilityProperty: true }) || !whole(e, b)) continue;
    const x = Math.round(b.left * scale), y = Math.round(b.top * scale) - 1, w = Math.round(b.width * scale), h = Math.round(b.height * scale) + 2;
    const d = pen.getImageData(x, y, w, h).data, seen = [];
    const near = (one, all) => all.some((had) => had.every((v, n) => Math.abs(v - one[n]) <= 12));
    for (let r = 0; r < h; r++) { const row = [];
      for (let c = 0; c < w; c++) { const i = 4 * (r * w + c), one = [d[i], d[i + 1], d[i + 2]]; if (!near(one, row)) row.push(one); }
      if (row.length > 1) row.forEach((one) => { if (!near(one, seen)) seen.push(one); }); }
    const tones = new Set([...e.querySelectorAll('path')].filter((p) => p.getClientRects().length).map((p) => getComputedStyle(p).fill));
    out.push([e.dataset.icon, e.parentElement.className.toString(), seen.length - 1 - tones.size]); }
  return out; })"""                                                          # per sign: what, where, colours too many: a
                                                                             # line of one colour alone tells nothing


async def soft(page, root: str) -> list:
    """Every sign under `root` that is in sight whole, with the number of colours that are neither ground nor tone."""
    got = await page.send("Page.captureScreenshot", {"format": "png"}, timeout=60)
    return await page.eval(f"{SOFT}({json.dumps(got['data'])}, {json.dumps(root)})")


async def checks(person, _app) -> dict:
    """The window with its list by CLI and two groups, then every panel and menu, in each font."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the manager, a session with pages in front
    await page.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "mobile": False,
                                                           "deviceScaleFactor": 0})  # 0: the screen Chrome was started on
    for key in HIDDEN:                                                       # rows for the history
        assert (await command(page, "hide", {"session": key}))["ok"]
    order = await pushed(page)                                               # the sessions left
    await group(page, order[4], order[5], name="HAIDES release")             # a group inside a heading
    assert (await command(page, "setting", {"name": "by_cli", "value": "on"}))["ok"]  # under headings
    await allows(page); await until(page, SIGN)                              # the sign that lets it lead
    await page.eval(SMOOTH)                                                  # as a Mac's browser draws
    for family in FONTS:                                                     # one after the other, as in Settings
        await command(page, "font", {"family": family}); await settle(0.8)   # drawn, the capitals measured again
        found = seen[family] = {"window": await soft(page, "body")}          # nothing open over it
        await person.shot(f"sharp-{family.split()[0].lower()}")

        async def look(name: str) -> None:                                   # what is open now
            found[name] = await soft(page, "#panel, #tb-menu, .popup-menu" if name != "lens" else "#sessions")
        await panels(person, look); await menus(person, look); await dots(person, look)
        await command(page, "widths", {"bar": 360})                          # the bar as before
    return {"scale": await page.eval("devicePixelRatio"), "seen": seen}


@pytest.mark.parametrize("screen", (1, 2))
def test_no_sign_has_a_soft_edge_wherever_it_stands(tmp_path, request, monkeypatch, screen):
    """The window, every panel and every menu in three fonts."""
    monkeypatch.setattr(cdp, "FLAGS", (*cdp.FLAGS, f"--force-device-scale-factor={screen}"))
    got = run_pair(tmp_path, request, SCENES, checks)                        # one run
    print(f"seen: {json.dumps(got)}")                                        # before any is judged
    assert got["scale"] == screen                                            # really that screen
    for family, places in got["seen"].items():
        # Catches: a window or a panel with nothing to judge.
        assert len(places["window"]) >= 14 and sum(map(len, places.values())) >= 60, (family, {k: len(v) for k, v in places.items()})
        # Catches: signs moved by half a pixel after the layout: soft above and below on a Mac's screen at 100 %.
        mixed = [(name, *one) for name, signs in places.items() for one in signs if one[2] > 0]
        assert not mixed, (family, screen, mixed)
