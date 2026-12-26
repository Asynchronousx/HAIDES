"""The icons that stand beside words on the line over the session and at the key menu's right end are on the middle of
those words' capitals, in a font that has as much room over its letters as under them and in one that has not, at two
sizes («the ? button and the enlarge one aren't aligned with the upper bar text»; js/head_caps). In the session list the
sign and the chevron of each CLI's heading, and the chevron of each group's line, are on the middle of their words, in
every font, size and scale of the screen (groups.css). In headless Chrome on
the fake app with six accounts of five CLIs, so that the line says whose the session is. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_icons_on_words.py [--shots DIR]
"""
import json                                                                  # every value, printed
from functools import partial                                                # the same steps on other screens

import pytest                                                                # the `browser` marker

from tests.e2e import cdp                                                    # how the browser is started
from tests.e2e.groups_page import group, pushed                              # a group as a caller makes it; the order
from tests.e2e.lead_page import SIGN, allows                                 # the setting; the sign over the session
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX = ("whole", "tests.fakes.clis.five_accounts")                            # the scenes, in this order
CAPITAL = ("whole", "tests.fakes.clis.unnamed_accounts")                  # every heading's word begins with a capital
FONTS = ("Hack Nerd Font Mono", "Liberation Mono")                           # the app's own; one that stands higher
FAMILIES = (*FONTS, "Adwaita Mono", "Source Code Pro", "Nimbus Mono PS", "MesloLGS Nerd Font Mono")  # as a PC offers;
                                                                             # one that is missing is the page's next one
PART = {"x": 24, "y": 90, "width": 320, "height": 1200, "scale": 1}           # the list, in a picture of the page
READ = 0.05                                                                  # px: how finely the edge of an ink is read in a picture
INK = """(async (png, left, top) => { const scale = devicePixelRatio, out = [];
  const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0)), map = await createImageBitmap(new Blob([bytes]));
  const pen = new OffscreenCanvas(map.width, map.height).getContext('2d'); pen.drawImage(map, 0, 0);
  const middle = (box, line) => { const x = Math.floor((box.left - left) * scale), y = Math.floor((line.top - top) * scale);
    const w = Math.ceil(box.width * scale), h = Math.floor(line.height * scale), d = pen.getImageData(x, y, w, h).data;
    const rows = [...Array(h).keys()].map((r) => Math.max(...[...Array(w).keys()].map((c) => Math.abs(d[4 * (r * w + c) + 1] - d[1]))));
    const full = Math.max(...rows), cover = rows.map((v) => (full && v > full * 0.08 ? v / full : 0));
    const from = cover.findIndex(Boolean), to = cover.findLastIndex(Boolean);
    return top + (y + (from + 1 - cover[from] + to + cover[to]) / 2) / scale; };
  const list = document.querySelector('#sessions .list-body').getBoundingClientRect();
  for (const el of document.querySelectorAll('#sessions .group-line')) { const line = el.getBoundingClientRect();
    if (line.top < list.top || line.bottom > list.bottom - 30) continue;
    const word = el.querySelector('.group-name'); if (!/^[A-Z]/.test(word.textContent)) continue; const letter = document.createRange(); letter.setStart(word.firstChild, 0); letter.setEnd(word.firstChild, 1);
    const at = middle(letter.getBoundingClientRect(), line), sign = el.querySelector('.group-sign svg');
    out.push(['chevron', el.dataset.key, +(middle(el.querySelector('.group-mark svg').getBoundingClientRect(), line) - at).toFixed(2)]);
    if (sign && /^cli:(claude@|$)/.test(el.dataset.key)) out.push(['sign', el.dataset.key,
      +(middle(sign.getBoundingClientRect(), line) - at).toFixed(2)]); }
  return out; })"""                                                          # px an icon stands under the middle of the ink of
                                                                             # its line's first capital, read in a picture:
                                                                             # Claude's sign, as high above its middle as under
OFF = """(() => { const pen = document.createElement('canvas').getContext('2d'), out = {};
  const middle = (el) => { const words = [...el.childNodes].find((n) => n.nodeType === 3), r = document.createRange();
    r.selectNodeContents(words); const st = getComputedStyle(el); pen.font = `${st.fontWeight} ${st.fontSize} ${st.fontFamily}`;
    const m = pen.measureText('H'); return r.getBoundingClientRect().top + m.fontBoundingBoxAscent - m.actualBoundingBoxAscent / 2; };
  const lines = { line: ['#whose .whose-word', '#whose .cli-sign, #controls .icon'],
    menu: ['.menu-shell .with-icon', '.menu-right .icon'] };
  for (const [name, [word, icons]] of Object.entries(lines)) { const at = middle(document.querySelector(word));
    out[name] = [...document.querySelectorAll(icons)].map((i) => i.getBoundingClientRect()).filter((b) => b.width)
      .map((b) => +(b.top + b.height / 2 - at).toFixed(2)); }
  return out; })()"""                                                        # px an icon's middle stands under the capitals'


async def checks(person, _app) -> dict:
    """How far each icon stands from the words, in each font at each size."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager: both lines drawn
    await person.key("ArrowDown")                                            # a session in front: the line has words
    await allows(page); await until(page, SIGN)                              # with the sign that lets it lead
    for family in FONTS:                                                     # one after the other, as a person changes it
        await command(page, "font", {"family": family})                      # in Settings
        for percent in (100, 140):                                           # the size it starts with, and a large one
            await command(page, "zoom", {"percent": percent})                # by the chords or in Settings
            await until(page, "document.querySelector('#whose .whose-word') && !!document.querySelector('.menu-shell .with-icon')")
            await settle(0.8)                                                # drawn, and measured again
            seen[f"{family} {percent}"] = await page.eval(OFF)               # every icon of the two lines
    return seen                                                              # for the assertions


def test_icons_stand_on_the_words_beside_them_in_any_font(tmp_path, request):
    """Both lines, two fonts, two sizes: never a pixel away from the words."""
    seen = run_pair(tmp_path, request, SIX, checks)                          # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for name, lines in seen.items():                                         # a font at a size
        # Catches: an icon gone from the two lines (nothing would be judged): the CLI's sign, Cerberus, `?`, the wide
        # view;
        # the shell's.
        assert (len(lines["line"]), len(lines["menu"])) == (4, 1), (name, lines)
        # Catches: icons left on the line's own middle, 1.75 px under the words in Liberation Mono at 140 %.
        assert max(abs(off) for off in lines["line"] + lines["menu"]) < 0.8, (name, lines)


async def headings(person, _app, scales: tuple[int, ...], style: str = "retro") -> dict:
    """The same of the list's headings and groups, folded and open, at each scale of the screen; 0: the browser's own.
    `style`: in small squares or as thin lines."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the list drawn
    assert (await command(page, "style", {"value": style}))["ok"]            # the signs in this hand
    order = await pushed(page)                                               # its sessions
    await group(page, order[4], order[5], name="HAIDES release")             # one open
    await group(page, order[7], order[8], name="Hotfix", folded=True)        # one folded, with a dot
    assert (await command(page, "setting", {"name": "by_cli", "value": "on"}))["ok"]  # under headings
    assert (await command(page, "group-set", {"group": "cli:codex", "folded": True}))["ok"]  # one of them folded
    for scale in scales:                                                     # screens
        await page.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1400,
                                                               "deviceScaleFactor": scale, "mobile": False})
        for family in FAMILIES:                                              # as a person changes it
            await command(page, "font", {"family": family})                  # in Settings
            for percent in (100, 120, 140):                                  # the sizes
                await command(page, "zoom", {"percent": percent})            # by the chords
                await settle(0.4)                                            # drawn
                got = await page.send("Page.captureScreenshot", {"format": "png", "clip": PART}, timeout=60)
                call = f"{INK}({json.dumps(got['data'])}, {PART['x']}, {PART['y']})"  # the picture, read by the page
                seen[f"{family} {percent} x{scale}"] = await page.eval(call)  # each icon against its word
    await person.shot("headings")                                            # for the eye
    return seen                                                              # for the assertion


@pytest.mark.parametrize("screen, style", ((None, "retro"), (1.25, "retro"), (1.5, "retro"), (None, "minimal")))
def test_a_headings_sign_and_chevron_stand_on_the_middle_of_its_words(tmp_path, request, monkeypatch, screen, style):
    """Six fonts, three sizes, four scales of the screen: within half a pixel, as drawn. A screen at 125 or 150 % is the
    browser's own, as a real one is (one that is only emulated is laid out otherwise); there a drawing of whole pixels
    may be one of the screen's away."""
    if screen is not None:                                                   # as on such a screen
        monkeypatch.setattr(cdp, "FLAGS", (*cdp.FLAGS, f"--force-device-scale-factor={screen}"))
    seen = run_pair(tmp_path, request, CAPITAL, partial(headings, scales=(1, 2) if screen is None else (0,), style=style))
    print(f"seen: {json.dumps(seen)}")                                       # before any is judged
    for name, icons in seen.items():                                         # a font at a size on a screen
        kinds = [one[0] for one in icons]                                    # what was found there
        # Catches: a list with nothing to judge.
        assert kinds.count("sign") >= 2 and kinds.count("chevron") >= 3, (name, icons)
        # Catches: a sign or a chevron on the line's own middle: up to 2 px under the words where a font stands high.
        assert max(abs(one[2]) for one in icons) <= (0.5 if screen is None else 1 / screen) + READ, (name, icons)
