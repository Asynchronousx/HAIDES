"""The key menu's messages go five seconds after they were said, or at the next key press, in headless Chrome on the
fake app with the scene `whole` at 1440×900, the guide's row selected and the keys in the list. Every time is read
from the page's own stamps (`performance.now()` of each write to the message line), never the test's clock. Messages:
a refused `hide` (`d` twice: the fake app stops no session) and `o` with no file highlighted, which the page says
within the same key press. No session is started.

M1. The menu shown: a message's words are gone (an empty write) 5.0 to 5.5 s after its own write.
M2. The menu hidden by its setting: the line alone goes at five seconds as before, and its words empty too.
M3. A key press clears a message at once; a message said by that same press (`o`) stays its five seconds.
M4. A new message restarts the time: the words go five seconds after the newer one.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_message_clears.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as the page sends it
from tests.e2e.peek_page import attach_guide                                 # the guide selected and attached
from tests.e2e.test_menu_hidden import WATCH, manager, say_with_d_twice      # the line's watcher; the list's keys
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HIDE = "hide: the fake app stops no session"                                 # the refused `hide`
OPEN = "open: no file is highlighted: rest the pointer on one in Files or the Diff tab"  # `o`, said by its own press
KEYS = "(() => { window.__keys = []; window.addEventListener('keydown', () => window.__keys.push(performance.now()), true); return 1; })()"
WORDS = "window.__words.slice()"                                             # every write: [stamp, text]
SAID = "document.getElementById('keymenu').hasAttribute('data-said')"        # the line alone drawn (menu hidden)


def life(words: list, text: str) -> float | None:
    """How long the last write of `text` stood, in the page's milliseconds: from it to the next empty write."""
    at = max((i for i, (_t, w) in enumerate(words) if w == text), default=None)  # its last write
    end = next((t for t, w in words[at + 1:] if w == ""), None) if at is not None else None  # the next empty write
    return None if end is None else end - words[at][0]                       # its life, or None while it stands


async def gone(page, count: int) -> list:
    """Wait until the line has been written `count` times and ends empty; every write."""
    return await until(page, f"(w => w.length >= {count} && w[w.length - 1][1] === '' && w)({WORDS})", 10.0)


async def messages(person, _app) -> dict:
    """M1, then M3 and M4 with the menu shown, then M2 with it hidden."""
    page, seen = person.page, {}                                             # the page; per step
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # a row the fake runs
    await manager(person); await asyncio.sleep(0.5)                          # the keys in the list
    await page.eval(WATCH); await page.eval(KEYS)                            # the stamps from now on
    await say_with_d_twice(person)                                           # M1: a refused `hide`
    seen["m1"] = await gone(page, 2)                                         # said, then gone
    await say_with_d_twice(person)                                           # M3: another one
    await until(page, f"window.__words[window.__words.length - 1][1] === {json.dumps(HIDE)}", 10.0)
    await asyncio.sleep(1.0)                                                 # a second of its five
    await person.key("Shift")                                                # a key press that says nothing
    seen["m3_clear"] = [await gone(page, 4), await page.eval("window.__keys.slice()")]  # gone at once
    await person.key("o")                                                    # says its words in the same press
    await until(page, f"window.__words[window.__words.length - 1][1] === {json.dumps(OPEN)}", 5.0)
    await asyncio.sleep(2.5)                                                 # half its time
    await person.key("o")                                                    # M4: cleared, said again
    seen["m4"] = await gone(page, 8)                                         # «open» twice, each emptied after
    await command(page, "setting", {"name": "quick_commands", "value": "asked"})  # M2: the menu hidden
    await until(page, "window.__ade.state().settings.values.quick_commands === 'asked'")
    await asyncio.sleep(0.5); await page.eval("window.__words.length = 0, 1")  # from now on
    await say_with_d_twice(person)                                           # said with the menu hidden
    seen["m2_drawn"] = await until(page, SAID, 10.0)                         # the line alone drawn
    seen["m2"] = await gone(page, 2)                                         # gone
    seen["m2_after"] = await page.eval(SAID)                                 # the line alone gone too
    return seen                                                              # for the assertions


def test_messages_go_after_five_seconds_or_at_the_next_key(tmp_path, request):
    """M1 to M4 in one run."""
    seen = run_pair(tmp_path, request, ("whole",), messages)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: a message that stays until the next one with the menu shown (the old rule), or goes too soon.
    assert [w for _t, w in seen["m1"]] == [HIDE, ""] and 5000 <= life(seen["m1"], HIDE) <= 5500, seen["m1"]
    # Catches: a key press that leaves an old message standing.
    words, keys = seen["m3_clear"]                                           # the writes; the presses' stamps
    assert [w for _t, w in words[-2:]] == [HIDE, ""] and abs(words[-1][0] - keys[-1]) <= 100, (words, keys)
    # Catches: a message said by a press cleared by that same press (the clear heard after the page acts on it).
    m4 = seen["m4"]                                                          # every write since M1
    opens = [i for i, (_t, w) in enumerate(m4) if w == OPEN]                 # the two `o` messages
    assert len(opens) == 2 and m4[opens[0] + 1][1] == "" and m4[opens[1] + 1][1] == "", m4
    first_life = m4[opens[0] + 1][0] - m4[opens[0]][0]                       # cleared by the second `o`
    assert 2400 <= first_life <= 3500, m4                                    # at the press, not at five seconds
    # Catches: a new message that keeps the old one's end (it would go after 2.5 s here).
    assert 5000 <= life(m4, OPEN) <= 5500, m4
    # Catches: the line alone with the menu hidden left standing, or its words left in the line.
    assert seen["m2_drawn"] is True and seen["m2_after"] is False
    assert [w for _t, w in seen["m2"]] == [HIDE, ""] and 5000 <= life(seen["m2"], HIDE) <= 5500, seen["m2"]
