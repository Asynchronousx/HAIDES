"""A message on the bottom line leaves the session's terminal its size, in headless Chrome on the fake app: a CLI draws its
screen again at every other size, so a row less for five seconds was its screen drawn twice. With the quick commands
always shown and with the line hidden until it is asked for; a short message, one longer than the window and one that
stays until a press; in a window of 1440 px at 100 % and at 140 %, and of 820 px. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_message_still.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # a session at work, in the pane
SAY = "((how, text) => import('./js/keymenu.js').then((m) => (m[how](text), 1)))"  # as a module of the page says it
SIZES = """(() => { window.__sizes = []; new ResizeObserver(() => window.__sizes.push(window.__ade.size()))
  .observe(document.getElementById('term')); return 1; })()"""               # each size the terminal had from here on
NOW = """(() => { const r = (e) => e.getBoundingClientRect(), k = document.getElementById('keymenu'), s = k.querySelector('.said');
  return {size: window.__ade.size(), high: r(document.getElementById('term')).height, words: s.textContent,
    drawn: s.getClientRects().length > 0 && r(s).bottom <= innerHeight + 0.5 && r(s).top > 0
      && s.scrollWidth <= s.clientWidth + 1,
    keys: r(k.querySelector('.menu-keys')).height, sizes: window.__sizes.length}; })()"""
WORDS = {"short": ("say", "made-up words"), "long": ("say", "made-up words that go on " * 12),
         "held": ("sayHeld", "made-up words that stay"), "done": ("done", "made-up words that worked")}  # how each is said


async def checks(person, _app) -> dict:
    """In each window, with each setting: before, while a message stands, after."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person, GUIDE); await settle(1.0)
    for value in ("always", "asked"):                                         # «Quick commands» in Settings
        assert (await command(page, "setting", {"name": "quick_commands", "value": value}))["ok"]
        for wide, zoom in ((1440, 100), (1440, 140), (820, 100)):
            await page.viewport(wide, 900); await command(page, "zoom", {"percent": zoom}); await settle(0.8)
            await page.eval(SIZES); await settle(0.2)                        # an observer says the first by itself
            case = seen[f"{value} {wide} {zoom}"] = {"before": await page.eval(NOW)}
            for name, (how, text) in WORDS.items():
                await page.eval(f"{SAY}({how!r}, {json.dumps(text.strip())})"); await settle(0.3)
                case[name] = await page.eval(NOW); await person.shot(f"message-{value}-{wide}-{zoom}-{name}")
                await page.eval(f"{SAY}('say', '')"); await settle(0.3)
            case["after"] = await page.eval(NOW)
    return seen


def test_a_message_leaves_the_terminal_its_size(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name, case in seen.items():
        before = case.pop("before")
        for said, now in case.items():
            # Catches: a row less while a message stands, or a size that came and went.
            assert (now["size"], now["high"], now["sizes"]) == (before["size"], before["high"], before["sizes"]), (name, said)
            # Catches: a message that is not drawn, is cut or stands outside the window.
            assert said == "after" or now["drawn"], (name, said, now)
