"""The account's name over the session in front (`js/change_account`), by keys and at the moment of the press: what
`test_change_account` looks at with the pointer.

1. A session that comes to rest while the menu stands open goes in one press; one whose turn begins meanwhile asks for a
   second one. The line counts what is under way at the press, not at the opening.
2. ↵ held down is one press: it says what the second one stops, and nothing moves.
3. After a move by keys the keys are on the name again.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_change_account_keys.py [--shots DIR]
"""
import json

import pytest

from tests.e2e.pair_rig import run_pair, unfolded
from tests.e2e.pane_page import settle
from tests.e2e.test_change_account import CALM, GUIDE, LINES, ROWS, SCENES, WHOSE, front, press
from tests.e2e.test_window import until

pytestmark = pytest.mark.browser
# `what` is done while the page's last push says that the session works; the real one is back before anything is drawn.
AT_WORK = """(async () => { const { getState, setState } = await import('./js/store.js'), real = getState();
  setState({ ...real, rows: real.rows.map((r) => r.name === %s ? { ...r, tone: 'alive',
    actions: [...new Set([...r.actions, 'stop'])] } : r) }); %s; setState(real); return 1; })()"""
THERE = "(({rows}).find((r) => r[1] === {name}) || [])[3] === {source}"
ON = "document.activeElement && document.activeElement.id"
STOPS = "it stops here and goes on with"                                     # what a first press says of it
ASKS = "tidy the retry test"


def there(name: str, source: str) -> str:
    """Whether the session is on that account."""
    return THERE.format(rows=ROWS, name=json.dumps(name), source=json.dumps(source))


async def moments(person, _app) -> dict:
    """Both ways round, then the keys."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.viewport(1440, 900); await settle(1)
    calm = next(one for one in await page.eval(ROWS) if one[1] == CALM)
    await front(person, calm[0])
    opens = f"document.querySelector('{WHOSE}').click()"
    await page.eval(AT_WORK % (json.dumps(CALM), opens)); await until(page, LINES)  # it works; then it is at rest
    await press(person, "work"); await until(page, there(CALM, "claude@work"), 20); await settle(0.6)
    seen["one_press"] = True

    await page.eval(f"({opens}, 1)"); await until(page, LINES)               # at rest; then a turn begins
    line = "[...document.querySelectorAll('.popup-menu.accounts .popup-line')][0].click()"
    await page.eval(AT_WORK % (json.dumps(CALM), line)); await settle(0.4)
    seen["asks"] = (await page.eval(LINES) or {"under": None})["under"]
    seen["stayed"] = await page.eval(there(CALM, "claude@work"))
    await person.key("Escape"); await settle(0.3)

    asks = next(one for one in await page.eval(ROWS) if one[1] == ASKS)
    await front(person, asks[0]); await page.eval(f"(document.querySelector('{WHOSE}').focus(), 1)")
    await person.key("Enter"); await until(page, LINES); await person.key("ArrowDown")
    enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13}
    for repeat in (False, True, True, True):                                 # held down
        await page.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "autoRepeat": repeat, **enter})
    await page.send("Input.dispatchKeyEvent", {"type": "keyUp", **enter}); await settle(0.6)
    seen["held"] = [(await page.eval(LINES) or {"under": None})["under"],
                    await page.eval(there(ASKS, ""))]
    await person.key("Enter"); await until(page, there(ASKS, "claude@work"), 20); await settle(0.8)
    seen["focus"] = await page.eval(ON)
    return seen


def test_what_is_under_way_counts_at_the_press_and_the_keys_stay(tmp_path, request):
    """One page; what it saw printed first."""
    seen = run_pair(tmp_path, request, SCENES, moments)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    assert seen["one_press"] and seen["asks"] == f"«{CALM}» is at work: {STOPS} personal. Press again." and seen["stayed"]
    assert seen["held"] == [f"«{ASKS}» waits for your answer: {STOPS} work. Press again.", True]
    assert seen["focus"] == "whose"
