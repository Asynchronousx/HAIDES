"""H4 (task p9c2e1): the left bar's heads' icons on their labels' line (the person, 9 December: «sessions label and
icons are disaligned»), in headless Chrome on the fake app with the scene `whole`, the guide attached (its Files
drawn). No session is started.

In each head of the bar, each icon (`svg.icon`: the Sessions head's controls and its chevron, the Files head's branch
opener) has its box vertically centred on the label's caps, within half a pixel, at 1440×900 and 1920×1154. The caps
are read from the pixels the browser drew (`Page.captureScreenshot`): the rows of the label's box where its ink stands
more than half-way from the palette's ground toward the text; their middle is the caps' middle. «Within half a pixel»
is strict: on BASE every icon stands exactly 0.5 px under the caps (a 9 px cap height on a whole-pixel line), the
offset the person saw.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_head_icons.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
BOX = """(id => (r => ({x: Math.floor(r.left), y: Math.floor(r.top), width: Math.ceil(r.width),
  height: Math.ceil(r.height) + 1, scale: 1}))(document.querySelector(`#${id} .section-head`).getBoundingClientRect()))"""
HEAD = """(async (png, box, id) => { const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
  const cx = new OffscreenCanvas(img.width, img.height).getContext('2d'); cx.drawImage(img, 0, 0);
  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)), s = window.__ade.state().settings;
  const bg = hex(s.ansi.background), fg = hex(s.ansi.foreground), half = Math.max(...fg.map((v, i) => Math.abs(v - bg[i]))) / 2;
  const head = document.querySelector(`#${id} .section-head`), l = head.querySelector(`.label-${id}`).getBoundingClientRect();
  const ink = []; const x0 = Math.round(l.left - box.x), w = Math.round(l.width);
  for (let y = 0; y < img.height; y += 1) { const d = cx.getImageData(x0, y, w, 1).data; let far = 0;
    for (let i = 0; i < d.length; i += 4) for (let c = 0; c < 3; c += 1) far = Math.max(far, Math.abs(d[i + c] - bg[c]));
    if (far > half) ink.push(y + box.y); }
  const caps = ink.length ? (ink[0] + ink[ink.length - 1] + 1) / 2 : null, r2 = (v) => Math.round(v * 100) / 100;
  const icons = [...head.querySelectorAll('svg.icon')].filter((e) => e.getClientRects().length && !e.closest('.wt-list'))
    .map((e) => { const b = e.getBoundingClientRect(); return [e.dataset.icon, r2(b.top + b.height / 2 - caps)]; });
  return {id, ink: ink.length ? [ink[0], ink[ink.length - 1]] : null, caps, icons}; })"""  # per head: icon − caps


async def heads(page) -> list:
    """Each head with an icon, Sessions and Files: its caps from the pixels, each icon's offset from them."""
    out = []                                                                 # per head
    for id_ in ("sessions", "files"):                                        # the two heads that hold icons
        box = await page.eval(f"{BOX}({id_!r})")                             # the head's region
        await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")
        shot = await page.send("Page.captureScreenshot", {"format": "png", "clip": box}, timeout=60)
        out.append(await page.eval(f"{HEAD}({json.dumps(shot['data'])}, {json.dumps(box)}, {id_!r})"))
    return out                                                               # Sessions, Files


async def two_sizes(person, _app) -> dict:
    """The manager with the two heads drawn, at 1440×900 then 1920×1154."""
    page, seen = person.page, {}                                             # the page; per size
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide: its Files
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden && "
                      "!document.getElementById('files').hidden", 10.0)      # the two heads drawn
    for w, h in ((1440, 900), (1920, 1154)):                                 # both sizes
        await page.viewport(w, h); await asyncio.sleep(0.8)                  # drawn, fitted
        seen[str(w)] = await heads(page)                                     # every head
        await person.shot(f"head-icons-{w}")
    return seen                                                              # for the assertions


def test_the_heads_icons_stand_on_their_labels_caps(tmp_path, request):
    """H4: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), two_sizes)                # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for size, (sessions, files) in seen.items():                             # 1440, 1920
        # Catches: a head with no caps or no icon to measure (the check would pass on nothing).
        assert sessions["caps"] and files["caps"] and len(sessions["icons"]) == 6 and files["icons"], (size, seen)
        # Catches: icons centred on the label's whole line box instead of its caps (BASE: 0.5 px under them).
        assert all(abs(off) < 0.5 for head in (sessions, files) for _n, off in head["icons"]), (size, sessions, files)
