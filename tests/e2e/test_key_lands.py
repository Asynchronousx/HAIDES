"""What a key types goes where the key went down, and a key of a letter still being composed is the composing's, in
headless Chrome on the fake app. The session runs `cat -v`: what reaches it comes back as text, a ↵ as `^M`.

L1. The keys are the session's; a field or a box is opened over it and ended with ↵, which gives them back: the name on
    the line over the session, the name in the top bar of the session alone, the name in the list, the filter, a menu
    under a right press, the box of Ctrl+Tab. Nothing of it is typed into the session, which may be asking its person
    something; nor by a ↵ held down a moment too long. A ↵ pressed in the session is the session's.
L2. ↵ and Esc of a word that is still being composed (Chrome says so on the event; on a Mac the key keeps its name)
    start no session, keep no name and close nothing; once the word stands, ↵ does.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_key_lands.py [--shots DIR]
"""
import asyncio                                                               # the wait for what must not come

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import BOX, double_press_on                      # a real double press; where a thing is
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.shell_page import attached                                    # the row attached
from tests.e2e.switcher_page import chord                                    # Ctrl+Tab
from tests.e2e.test_edit_mode import SENT, TAKE                              # the commands that the page sends
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a running row
LINE, BAR = "#tabs .tab-session .tab-text", "#topbar .name-above-text"      # its name over it, and in the top bar
LISTED = f'#sessions .row[data-key="{ROW}"] .name'                           # and in the list
KEYS = "document.querySelector('#term textarea')"                            # what takes the session's keys
TYPED = "window.__ade.screen().split('^M').length - 1"                       # how many ↵ the session got
HERE = "document.activeElement.closest('#term') ? 'session' : 'elsewhere'"  # who has the keys
NAME = f"window.__ade.state().rows.find((r) => r.key === '{ROW}').name"
WORD = "document.activeElement.value"                                       # what the field that has the keys holds
SETTLE_S = 0.6                                                               # a key is echoed in a tenth of it


async def ends(person, seen: dict, way: str, held: int = 0) -> None:
    """↵ ends it, held down for so many repeats; then how many ↵ the session got by it, and who has the keys."""
    page, before = await person.front(), await person.page.eval(TYPED)       # in front; those it had
    enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 36}
    for repeat in [False] + [True] * held:                                   # down, and again as long as it is held
        await page.send("Input.dispatchKeyEvent", {**enter, "type": "keyDown", "text": "\r", "autoRepeat": repeat})
    await page.send("Input.dispatchKeyEvent", {**enter, "type": "keyUp"})   # let go
    await asyncio.sleep(SETTLE_S)                                            # what must not come has had its time
    seen[way] = [await person.page.eval(TYPED) - before, await person.page.eval(HERE)]
    await person.page.eval(f"{KEYS}.focus() || true")                        # the session's again, for the next way


async def renamed(person, seen: dict, way: str, name: str, held: int = 0) -> None:
    """A double press on a name, another typed over it, ↵."""
    await double_press_on(person, name)
    await until(person.page, "document.activeElement.matches('.name-field, .rename-field')", 5.0)
    await person.type(f"by {way}"); await ends(person, seen, way, held)
    seen[way].append(await person.page.eval(NAME))


async def checks(person, _app) -> dict:
    """Each way out that gives the keys back, one after the other."""
    page, seen = person.page, {}
    await attached(person, ROW)                                              # its terminal live, the keys in it
    await ends(person, seen, "session")                                      # pressed in it: its own
    await renamed(person, seen, "line", LINE)
    await renamed(person, seen, "held", LINE, held=3)
    await renamed(person, seen, "list", LISTED)
    await page.eval("document.querySelector('.filter-ctl').click()")         # the filter, a word typed, ↵
    await until(page, "document.activeElement.matches('#sessions input')", 5.0)
    await person.type("list"); await asyncio.sleep(SETTLE_S); await ends(person, seen, "filter")
    x, y = await page.eval(BOX % repr(LISTED))                               # a menu under a right press on its row
    await (await person.front()).mouse(x, y, button="right")
    await until(page, "!!document.querySelector('.popup-menu')", 5.0)
    await person.key("ArrowDown"); await ends(person, seen, "menu")
    await page.eval("document.querySelector('.popup-menu') && document.body.click()")
    await chord(page); await asyncio.sleep(SETTLE_S); await ends(person, seen, "switcher")
    await attached(person, ROW); await command(page, "fold")                 # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    await page.eval(f"{KEYS}.focus() || true")
    await renamed(person, seen, "bar", BAR)
    return seen


def test_a_key_that_ends_a_field_or_a_box_is_not_typed_into_the_session_behind_it(tmp_path, request):
    """No ↵ reaches the session by any of the ways; the names were kept."""
    seen = run_pair(tmp_path, request, ("shell",), checks)
    print(seen)                                                              # every value, before any is judged
    # catches the ↵ of a rename that answers what the session is asking; the session's own ↵ kept from it
    assert {way: found[0] for way, found in seen.items()} == {**dict.fromkeys(seen, 0), "session": 1}, seen
    named = {way: seen[way][2] for way in ("line", "held", "list", "bar")}   # the name after each
    assert named == {way: f"by {way}" for way in named}, seen


async def acts(page) -> list:
    """Which of the two commands the page has sent since the last read."""
    return [name for name, _ in await page.eval(TAKE) if name in ("start", "rename")]


async def composed(person, _app) -> dict:
    """A word being composed in New session's prompt and in a name: ↵ and Esc in it, then the word and ↵."""
    page, seen = person.page, {}
    await attached(person, ROW); await page.eval(SENT)
    front = await person.front()
    for where, opens in (("prompt", lambda: page.eval("document.querySelector('.plus').click()")),
                         ("name", lambda: double_press_on(person, LINE))):
        await page.eval(TAKE); await opens()                                 # nothing recorded before
        await until(page, "document.activeElement.matches('textarea:not(.xterm-helper-textarea), .name-field')", 5.0)
        await asyncio.sleep(SETTLE_S)
        await front.send("Input.imeSetComposition", {"text": "ni", "selectionStart": 2, "selectionEnd": 2})
        for key in ("Enter", "Escape"):                                      # no character: the composing has them
            await front.key(key)
        await asyncio.sleep(SETTLE_S)
        seen[where] = [await page.eval(WORD), await acts(page)]
        await front.send("Input.insertText", {"text": "に"}); await front.key("Enter", 0, "\r")  # the word; then ↵
        await asyncio.sleep(SETTLE_S)
        seen[where].append(await acts(page))
        await person.key("Escape")
    return seen


def test_the_keys_of_a_word_being_composed_are_not_the_pages(tmp_path, request):
    """Neither starts a session, keeps a name or closes what is open; the word written, ↵ does its work."""
    seen = run_pair(tmp_path, request, ("shell",), composed)
    print(seen)
    # catches a session started with half its prompt; a name kept half; a panel closed with what was typed
    assert seen["prompt"][:2] == ["ni", []] and seen["name"][:2] == ["ni", []], seen
    assert seen["prompt"][2] == ["start"] and seen["name"][2] == ["rename"], seen
