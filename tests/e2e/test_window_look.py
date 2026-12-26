"""What the page tells the host window for its next start (`js/window_look` through the bridge's `look`), in headless
Chrome on the fake app with the scene `whole` at 1440×900 and a stand-in host window with every call (`topbar_page`),
which records each `look` value. No session is started.

- On the card of nothing selected: one look with the palette's ground, accent and dim as pushed, the bar's height
  (36) and `mark`, the card's mark as drawn (whole CSS pixels) with the page's inner width and height (`w`, `h`: 1440
  and 900), read once the last look sent carries the page's final size.
- A palette change: ONE look more, with that palette's four colours.
- `style` `minimal`, then `retro`: `data-style="minimal"` on the root, then no attribute; each word in the next look.
- Two palette changes inside 500 ms: the last one's colours are sent when the 500 ms end (none lost, the last wins),
  and never more than two looks for the two.
- At a zoom of 125 % the bar's height sent is 45; back at 100 %, 36.
- The card gone (a session attached): a look with no `mark`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_window_look.py [--shots DIR]
"""
import asyncio                                                               # the run, the pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide, window                         # the guide attached; the app and page
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import host, with_host                            # the stand-in and its records

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COLOURS = """(v => ({ground: v['--ground'], accent: v['--accent'], dim: v['--dim'], text: v['--text']}))(window.__ade.state().settings.vars)"""
CARD = """(e => { if (!e || e.closest('[hidden]')) return null; const r = e.getBoundingClientRect();
  return {x: Math.round(r.left), y: Math.round(r.top), size: Math.round(r.width), w: innerWidth, h: innerHeight}; })(
  document.querySelector('#pane .card-mark-box > :first-child'))"""        # the card's mark as drawn, its viewport
LOOKS = "window.__host.looks.length"                                         # how many were sent
SETTLED = f"""(m => !!m && (l => !!l.length && JSON.stringify(l[l.length - 1].mark) === JSON.stringify(m))(
  window.__host.looks))({CARD})"""                                           # the last look sent: the mark as drawn now


async def palette(page, name: str) -> dict:
    """Push the palette `name`; its four colours once pushed."""
    assert (await command(page, "palette", {"name": name}))["ok"]           # as the settings send it
    await until(page, f"window.__ade.state().settings.values.palette === {json.dumps(name)}")  # pushed
    return await page.eval(COLOURS)                                          # as pushed


async def checks(person) -> dict:
    """The card, a palette, two palettes at once, the zoom, the card gone."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_host(page, "all")                                             # every call, recorded
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, SETTLED, 10.0)                                         # the last look: the page's final size
    seen["card"] = {"looks": (await host(page))["looks"], "colours": await page.eval(COLOURS), "mark": await page.eval(CARD)}
    n = await page.eval(LOOKS)                                               # sent so far
    seen["dark"] = {"colours": await palette(page, "dark")}                  # another palette
    await asyncio.sleep(1.2)                                                 # past the limiter
    seen["dark"]["looks"] = (await host(page))["looks"][n:]                  # what it sent
    n = await page.eval(LOOKS)                                               # sent so far
    assert (await command(page, "palette", {"name": "light"}))["ok"]         # one change
    seen["twice"] = {"colours": await palette(page, "haides-light")}         # and another at once
    await asyncio.sleep(1.2)                                                 # past the limiter
    seen["twice"]["looks"] = (await host(page))["looks"][n:]                 # what the two sent
    await command(page, "zoom", {"percent": 125})                            # larger
    await until(page, "getComputedStyle(document.documentElement).getPropertyValue('--topbar').trim() === '45px'")
    await asyncio.sleep(1.2)                                                 # sent
    seen["zoom"] = (await host(page))["looks"][-1]                           # the last
    await command(page, "zoom", {"percent": 100})                            # back
    await asyncio.sleep(1.2)                                                 # sent
    seen["back"] = (await host(page))["looks"][-1]                           # the last
    seen["style"] = []                                                       # the root's attribute, what was sent
    for word in ("minimal", "retro"):                                        # there and back
        assert (await command(page, "style", {"value": word}))["ok"]         # as the settings send it
        await until(page, f"window.__ade.state().settings.values.style === {json.dumps(word)}")  # pushed
        await asyncio.sleep(1.2)                                             # past the limiter
        seen["style"] += [await page.eval("document.documentElement.dataset.style ?? null"), (await host(page))["looks"][-1]["style"]]
    await attach_guide(page)                                                 # a session: the card gone
    await asyncio.sleep(1.2)                                                 # sent
    seen["gone"] = (await host(page))["looks"][-1]                           # the last
    return seen                                                              # for the assertions


def test_the_page_tells_the_shell_its_colours_bar_and_mark(tmp_path):
    """One run, every value read, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden as it starts
            return await checks(person)
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    card = seen["card"]                                                      # the first looks
    # Catches: nothing sent, colours computed instead of pushed, the bar's height missing, or the card's mark off.
    assert card["looks"] and card["mark"] and (card["mark"]["w"], card["mark"]["h"]) == (1440, 900), card
    assert card["looks"][-1] == {**card["colours"], "style": "retro", "bar": 36, "mark": card["mark"]}, card
    # Catches: a palette change sent twice, never, or with the old colours.
    assert seen["dark"]["looks"] == [
        {**seen["dark"]["colours"], "style": "retro", "bar": 36, "mark": card["mark"]}], seen["dark"]
    # Catches: a change inside the 500 ms dropped (the shell keeping older colours), or one send per change and more.
    twice = seen["twice"]                                                    # the two changes
    assert 1 <= len(twice["looks"]) <= 2 and twice["looks"][-1] == {
        **twice["colours"], "style": "retro", "bar": 36, "mark": card["mark"]}, twice
    # Catches: a choice of how the signs are drawn that the next start screen does not know, or an attribute that stays.
    assert seen["style"] == ["minimal", "minimal", None, "retro"], seen["style"]
    # Catches: a bar's height that does not follow the zoom.
    assert (seen["zoom"]["bar"], seen["back"]["bar"]) == (45, 36), (seen["zoom"], seen["back"])
    # Catches: a mark kept after the card went.
    assert "mark" not in seen["gone"], seen["gone"]
