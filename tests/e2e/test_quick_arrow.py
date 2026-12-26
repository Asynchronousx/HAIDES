"""The arrow in the window's lower right corner, the pointer's way to the quick commands while the setting keeps them
closed (the owner: «i just need a way to get that bar back»; the grip there was before stood under the strip's words and
read as a line under one of them). In headless Chrome on the fake app with the scene `whole`, a session with helpers in
front, so that the strip stands at the foot; no session is started.

1. In every layout (the list shown and hidden, a file open, the Diff tab, the shell's drawer) at 100 % and at 140 % it is as
   large as the arrows of the Files tree (the owner: «it needs to match the files arrow»), its middle on the bottom line and
   24 px from the window's edge, as the top bar's last sign («without being too close to the border»), or beside an open
   file in the middle of the 24 px of margin; dim, and no text, no cell of the terminal, no thumb and no line of a frame is
   under it.
2. A press opens the quick commands as the reserved chord does: the keys in the list, the setting unchanged. The arrow
   stays under the pointer, level with their words, points down, and stands off their last one, the shell's: close to it,
   it read as a list of the shell's. A press on it closes them, and the keys are back in the session. It follows the
   chord and Esc as well, whatever «Edge peek» says.
3. None with the setting `always`, under a panel and in the session alone.
4. A message said while they are closed (the owner: it «should be at the same exact size of the bottom bar. Now it isn't
   and it creates strange overlap with things») takes the place that they take when they are open: as high, its words
   where they stand then, over the whole of the helpers' strip with its rule; the arrow is level with the words.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_quick_arrow.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide, move, window                   # the guide attached; the pointer
from tests.e2e.test_menu_arrow import pictures                               # where the pictures go
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ARROW = """(() => { const a = document.querySelector('.quick-arrow');
  if (!a || a.hidden || !a.getClientRects().length) return null;
  const r = a.getBoundingClientRect(), at = [r.left + r.width / 2, r.top + r.height / 2], hit = document.elementFromPoint(...at);
  return {title: a.title, label: a.getAttribute('aria-label'), open: a.getAttribute('aria-expanded'), at,
    sign: a.querySelector('[data-icon]').dataset.icon, right: innerWidth - r.right, w: r.width, h: r.height,
    drawn: a.querySelector('.icon').getBoundingClientRect().width, last: Math.min(...[...document.querySelectorAll('#topbar .icon')].map((e) => {
      const b = e.getBoundingClientRect(); return innerWidth - b.left - b.width / 2; })),
    files: [...document.querySelectorAll('#files .tree-line .chev .icon')].filter((e) => e.getClientRects().length).map((e) => e.getBoundingClientRect().width)[0] || null,
    foot: innerHeight - at[1], top: a.contains(hit), colour: getComputedStyle(a).color}; })()"""  # as drawn
UNDER = """(() => { const a = document.querySelector('.quick-arrow'), r = a.getBoundingClientRect(), found = [];
  const meets = (b) => b.width && b.height && b.left < r.right - .5 && b.right > r.left + .5 && b.top < r.bottom - .5 && b.bottom > r.top + .5;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), range = document.createRange();
  for (let n = walk.nextNode(); n; n = walk.nextNode()) { if (!n.data.trim() || a.contains(n)) continue;
    range.selectNodeContents(n); if ([...range.getClientRects()].some(meets) && n.parentElement.checkVisibility({visibilityProperty: true}))
      found.push(n.data.trim().slice(0, 30)); }
  for (const e of document.querySelectorAll('#term .xterm-screen, #strip .entry, #strip .more, .scroll-thumb, #filepane'))
    if (e.checkVisibility({visibilityProperty: true}) && [...e.getClientRects()].some(meets)) found.push(e.className);
  return found; })()"""                                                      # what the arrow is drawn over
DIM = ("(() => { const d = document.createElement('div'); d.style.color = 'var(--dim)'; document.body.append(d); "
       "const c = getComputedStyle(d).color; d.remove(); return c; })()")    # the role as drawn
OPEN = "!document.getElementById('keymenu').hidden && !document.getElementById('keymenu').getAnimations().length"
SHUT = "document.getElementById('keymenu').hidden"
KEYS = "document.getElementById('app').dataset.keys"                         # where the keys are (js/keys_here)
SETTING = "window.__ade.state().settings.values"                             # the person's settings, as pushed
SHELL = """(() => { const w = document.querySelector('#keymenu .menu-right .word') || document.querySelector('#keymenu .menu-right .ctl');
  const n = document.createRange(); n.selectNodeContents(document.querySelector('#keymenu .menu-right')); const r = n.getBoundingClientRect();
  return {end: r.right, mid: innerHeight - (r.top + r.bottom) / 2}; })()"""  # where the shell's word ends, and its middle


SAY = ("import(performance.getEntriesByType('resource').find((e) => e.name.includes('/keymenu.js')).name)"
       ".then((m) => (m.say(\"outside the session's folder: shown in the file manager\"), 1))")  # as the page says one
LINE = """(() => { const box = (e) => e.getBoundingClientRect(), from = (r) => innerHeight - (r.top + r.bottom) / 2, words = document.createRange();
  words.selectNodeContents(document.querySelector('#keymenu .said')); const line = box(document.getElementById('keymenu')), at = words.getBoundingClientRect();
  return {high: line.height, low: innerHeight - line.bottom, wide: line.width, words: [at.left, from(at)], arrow: from(box(document.querySelector('.quick-arrow'))),
    strip: innerHeight - box(document.getElementById('strip')).top}; })()"""   # the message's line, its words, the arrow, the strip's top


async def setting(page, name: str, value: str) -> None:
    """One of the person's settings, pushed and drawn."""
    assert (await command(page, "setting", {"name": name, "value": value}))["ok"]
    await until(page, f"{SETTING}[{json.dumps(name)}] === {json.dumps(value)}"); await asyncio.sleep(0.4)


async def layouts(person, page) -> dict:
    """The arrow in each layout and at both sizes, with what it is drawn over."""
    seen = {}
    steps = (("list", "wing", {"wing": "bar", "shown": True}), ("file", "open-file", {"path": "README.md"}),
             ("file, no list", "wing", {"wing": "bar", "shown": False}), ("file, back", "wing", {"wing": "bar", "shown": True}),
             ("diff and file", "tab", {"tab": "diff"}), ("diff", "close-file", {}), ("shell", "shell", {}))
    for name, what, args in steps:
        assert (await command(page, what, args))["ok"], name
        for zoom in (100, 140):
            assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await asyncio.sleep(0.7)
            seen[f"{name} {zoom}"] = {**(await page.eval(ARROW) or {}), "under": await page.eval(UNDER)}
            await person.shot(f"quick-arrow-{name.replace(', ', '-').replace(' ', '-')}-{zoom}")
    await command(page, "shell", {})                                         # its drawer away again
    await command(page, "tab", {"tab": "session"}); await command(page, "zoom", {"percent": 100})
    await command(page, "wing", {"wing": "bar", "shown": True}); await asyncio.sleep(0.6)
    return seen


async def pressed(person, page, ends: str) -> dict:
    """A press on the arrow, and what stands once `ends` holds: the arrow, the keys, the setting."""
    await (await person.front()).mouse(*(await page.eval(ARROW))["at"])      # pressed and released
    await until(page, ends, 5.0); await asyncio.sleep(0.4)                   # its motion over
    return {"arrow": await page.eval(ARROW), "keys": await page.eval(KEYS),
            "setting": await page.eval(f"{SETTING}.quick_commands"), "shell": await page.eval(SHELL)}


async def checks(person) -> dict:
    """Every state once."""
    page, seen = person.page, {}
    await attach_guide(page)                                                 # its terminal, its helpers' strip
    await setting(page, "quick_commands", "always"); await command(page, "wing", {"wing": "bar", "shown": True})
    await asyncio.sleep(0.4); seen["always"] = await page.eval(ARROW)        # they stand there: none
    await setting(page, "quick_commands", "asked"); await move(page, 720, 450)
    seen["dim"], seen["layouts"] = await page.eval(DIM), await layouts(person, page)
    await page.eval(SAY); await asyncio.sleep(0.4); seen["said"] = await page.eval(LINE); await person.shot("quick-arrow-said")
    await pressed(person, page, OPEN); await page.eval(SAY); await asyncio.sleep(0.4); seen["said, open"] = await page.eval(LINE)
    await pressed(person, page, SHUT)
    await until(page, "!document.getElementById('keymenu').hasAttribute('data-said')", 8.0); await asyncio.sleep(0.3)  # its five seconds
    for peek in ("on", "off"):                                               # the edge's own way changes nothing here
        assert (await command(page, "edge-peek", {"value": peek}))["ok"]
        await until(page, f"{SETTING}.edge_peek === {json.dumps(peek)}")
        await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), 1)")
        await asyncio.sleep(0.4); seen[f"shut {peek}"] = await page.eval(ARROW)
        seen[f"opened {peek}"] = await pressed(person, page, OPEN); await person.shot(f"quick-arrow-open-{peek}")
        seen[f"closed {peek}"] = await pressed(person, page, SHUT)
    await person.key("q", CTRL); await until(page, OPEN, 5.0); await asyncio.sleep(0.4)
    seen["chord"] = await page.eval(ARROW)                                   # opened by the chord: it points down too
    await person.key("Escape"); await until(page, SHUT, 5.0); await asyncio.sleep(0.4); seen["esc"] = await page.eval(ARROW)
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # as `?` opens it
    await until(page, "!document.getElementById('panel').hidden"); await asyncio.sleep(0.4); seen["panel"] = await page.eval(ARROW)
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden"); await asyncio.sleep(0.4)
    seen["after"] = await page.eval(ARROW)
    assert (await command(page, "fold"))["ok"]                               # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')"); await asyncio.sleep(0.4)
    seen["alone"] = await page.eval(ARROW)
    return seen


def test_an_arrow_in_the_corner_opens_and_closes_the_quick_commands(tmp_path, request):
    """Every value read once, then judged."""
    async def body():
        async with window(tmp_path) as person:
            pictures(person, request)                                        # where the pictures go
            return await checks(person)
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an arrow beside quick commands that always stand there, under a panel, or in the session alone.
    assert (seen["always"], seen["panel"], seen["alone"]) == (None, None, None)
    # Catches: one smaller than the arrows of the Files tree, close to the window's edge or on a file's frame, off the bottom
    # line, lit at rest, or drawn over somebody's text.
    assert len(seen["layouts"]) == 14
    for name, a in seen["layouts"].items():
        scale = int(name.split()[-1]) / 100
        assert a.get("sign") == "chevron-up" and a["top"] and a["colour"] == seen["dim"], (name, a)
        off = 0 if "file" in name else 12 * scale                            # its box, from the window's edge
        assert abs(a["right"] - off) <= 0.5 and abs(a["w"] - 24 * scale) <= 1 and abs(a["foot"] - 20 * scale) <= 1, (name, a)
        assert abs(a["drawn"] - 16 * scale) <= 1 and a["files"] in (None, a["drawn"]), (name, a)
        assert off == 0 or abs(a["last"] - off - a["w"] / 2) <= 1, (name, a)  # in one column with the sign at the top
        assert a["under"] == [], (name, a)
    for peek in ("on", "off"):
        shut, opened, closed = seen[f"shut {peek}"], seen[f"opened {peek}"], seen[f"closed {peek}"]
        assert shut["title"].startswith("Show the quick commands · ") and shut["open"] == "false", shut
        # Catches: a press that changes the setting, leaves the keys in the session, or an arrow that leaves the pointer,
        # is covered, stands off their words' line, or close to the shell's.
        arrow = opened["arrow"]
        assert (opened["keys"], opened["setting"], arrow["sign"]) == ("list", "asked", "chevron-down"), opened
        assert arrow["at"][0] == shut["at"][0] and abs(arrow["at"][1] - shut["at"][1]) <= 2 and arrow["top"], opened
        assert (arrow["open"], arrow["label"]) == ("true", "Hide the quick commands"), opened
        assert abs(arrow["foot"] - opened["shell"]["mid"]) <= 1 and arrow["at"][0] - 6 - opened["shell"]["end"] >= 20, opened
        # Catches: a second press that does not close them, or keys that stay in the list.
        assert (closed["keys"], closed["arrow"]["sign"], closed["arrow"]["at"]) == ("term", "chevron-up", shut["at"]), closed
    # Catches: a message lower than the quick commands, so that the rule over the strip shows above its own; words or an
    # arrow at another height than while they are open.
    said, opened = seen["said"], seen["said, open"]
    assert abs(said["high"] - 36) <= 0.5 and (said["high"], said["low"], said["wide"]) == (opened["high"], opened["low"], opened["wide"]), seen["said"]
    assert said["strip"] <= said["high"] and opened["strip"] > opened["high"], (said, opened)
    assert all(abs(a - b) <= 1 for a, b in zip(said["words"], opened["words"])), (said, opened)
    assert abs(said["arrow"] - said["words"][1]) <= 1 and said["arrow"] == opened["arrow"], (said, opened)
    # Catches: an arrow that only knows its own presses.
    assert (seen["chord"]["sign"], seen["esc"]["sign"], seen["after"]["sign"]) == ("chevron-down", "chevron-up", "chevron-up")
