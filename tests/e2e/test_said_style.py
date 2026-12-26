"""The one look of what is said at the window's foot (`js/keymenu`, centre.css), that of the line of a session just hidden
(`js/hidden_said`), in headless Chrome on the fake app with the scene `hidden`, the quick commands closed, at 1440×900.

S1. Each tone has its hue on a faint ground of it over the whole line: yellow warns, the text's colour is only so, green
    after a check worked, red after a trash is gone for good; as large as the hidden session's line and at its place, the
    words over 4.5:1 on that ground, in the four palettes.
S2. With the quick commands open the same, in their place.
S3. The history's «forget» and «forget all» ask for their second press in red; then the foot names what is gone.
S4. A sign after a warning is the next message's no more: each one starts clean.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_said_style.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hidden import GONE, HELD, sid                        # the scene's hidden sessions

pytestmark = pytest.mark.browser                                             # collected only with --e2e
TONES = {"say": "yellow", "news": "text", "done": "ready", "gone": "red"}    # what the page calls → its hue
SIGNS = {"say": None, "news": None, "done": "check", "gone": "trash"}        # and its sign
SAY = "import('./js/keymenu.js').then((m) => (m.%s('made-up words'), 1))"    # as every module does
LINE = """(() => { const k = document.getElementById('keymenu'), s = k.querySelector('.said'), own = getComputedStyle(s).backgroundColor;
  const r = (k.hidden ? k : s).getBoundingClientRect(), i = s.querySelector('.icon'), probe = document.createElement('span');
  const as = (value) => { probe.style.color = value; return getComputedStyle(probe).color; }; document.body.append(probe);
  const x = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const light = (c) => { x.fillStyle = c; x.fillRect(0, 0, 1, 1); const [R, G, B] = [...x.getImageData(0, 0, 1, 1).data]
    .map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * R + 0.7152 * G + 0.0722 * B; };
  const ground = k.hidden ? getComputedStyle(k).backgroundColor : own, colour = getComputedStyle(s).color;
  const [a, b] = [light(colour), light(ground)].sort((m, n) => n - m), hue = 'var(--HUE)';
  const out = { words: s.textContent, sign: i ? i.dataset.icon : null, box: [r.left, r.top, r.width, r.height].map(Math.round),
    hue: colour === as(`color-mix(in srgb, ${hue} 85%, var(--text))`), ground: ground === as(`color-mix(in srgb, ${hue} 12%, var(--ground))`),
    reads: Math.round((a + 0.05) / (b + 0.05) * 100) / 100 }; probe.remove(); return out; })()"""
WAY_BACK = """(() => { const r = document.querySelector('.hidden-line').getBoundingClientRect();
  return [r.left, r.top, r.width, r.height].map(Math.round); })()"""         # the line it takes after
NOTE = "getComputedStyle(document.querySelector('#panel %s')).color"         # the words of a first press
OPEN = "(document.querySelector('#sessions .section-head .history-ctl').click(), 1)"
PRESS = "(document.querySelector('#panel %s').click(), 1)"


async def toned(page) -> dict:
    """Each tone as it is drawn now."""
    out = {}
    for call, hue in TONES.items():
        assert await page.eval(SAY % call) == 1
        await settle(0.15); out[call] = await page.eval(LINE.replace("HUE", hue))
    return out


async def forgotten(person) -> dict:
    """One session forgotten, then all of them: the first presses' colour, and what the foot says after."""
    page, seen = person.page, {"red": await person.page.eval(f"{ROLE}('red')")}
    await page.eval(OPEN); await until(page, "document.querySelectorAll('#panel .history-row').length > 0", 10.0)
    seen["name"] = await page.eval(f"document.querySelector('#panel [data-sid=\"{sid(GONE[0])}\"] .name').textContent")
    one = f'.history-row[data-sid="{sid(GONE[0])}"] .history-trash'          # its CLI lists it no more
    await page.eval(PRESS % one); await settle(0.3)
    seen["asks"] = await page.eval(NOTE % ".history-sub.twice"); await person.shot("said-03-asks")
    await page.eval(PRESS % one); await until(page, "document.querySelector('#keymenu .said').textContent !== ''", 10.0)
    seen["one"] = await page.eval(LINE.replace("HUE", "red")); await person.shot("said-04-gone")
    await person.key("Escape"); assert (await command(page, "restore", {"session_id": sid(HELD)}))["ok"]  # its CLI would refuse
    await page.eval(OPEN); await until(page, f"document.querySelectorAll('#panel .history-row').length === {len(GONE) - 1}", 10.0)
    await page.eval(PRESS % ".history-forget-all"); await settle(0.3)
    seen["asks_all"] = await page.eval(NOTE % ".history-note.twice")
    await page.eval(PRESS % ".history-forget-all")
    await until(page, "document.querySelector('#keymenu .said').textContent.includes('session')", 10.0)
    seen["all"] = await page.eval(LINE.replace("HUE", "red"))
    return seen


async def checks(person, _app) -> dict:
    """Everything read, in one walk."""
    page, seen = person.page, {"closed": {}, "open": {}}
    await unfolded(person)
    assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]
    for palette in ("haides-light", "dark", "light", "haides"):              # the default last: it stays
        assert (await command(page, "palette", {"name": palette}))["ok"]; await settle(0.6)
        seen["closed"][palette] = await toned(page)
    await page.eval("import('./js/keymenu.js').then((m) => (m.say(''), 1))")  # it stands above a message, never over it
    await page.eval("document.querySelector('.hidden-line').hidden = false"); seen["back"] = await page.eval(WAY_BACK)
    await page.eval("document.querySelector('.hidden-line').hidden = true")
    seen["forgotten"] = await forgotten(person)
    await page.eval(SAY % "say"); seen["clean"] = await page.eval(LINE.replace("HUE", "yellow"))
    assert (await command(page, "setting", {"name": "quick_commands", "value": "always"}))["ok"]; await settle(0.6)
    seen["open"] = await toned(page); await person.shot("said-05-open")
    return seen


def test_what_is_said_at_the_foot_has_one_look(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden",), checks)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for palette, tones in {**seen["closed"], "open": seen["open"]}.items():
        for call, one in tones.items():
            # Catches: a tone in another's hue, on the window's own ground, without its sign, or too faint to read.
            assert (one["hue"], one["ground"], one["sign"]) == (True, True, SIGNS[call]), (palette, call, one)
            assert one["words"] == "made-up words" and one["reads"] >= 4.5, (palette, call, one)
    # Catches: a message larger or smaller than the line of a session just hidden, or at another place.
    assert {tuple(one["box"]) for one in seen["closed"]["haides"].values()} == {tuple(seen["back"])}, seen["back"]
    gone = seen["forgotten"]
    # Catches: what nothing brings back asked for in the yellow of what can be undone; or gone with no word.
    assert gone["asks"] == gone["asks_all"] == gone["red"]
    assert (gone["one"]["words"], gone["one"]["sign"], gone["one"]["ground"]) == (f"{gone['name']} is removed for good", "trash", True)
    assert (gone["all"]["words"], gone["all"]["sign"]) == (f"{len(GONE) - 1} sessions are removed for good", "trash")
    assert (seen["clean"]["sign"], seen["clean"]["hue"]) == (None, True)     # Catches: the trash left before a warning
