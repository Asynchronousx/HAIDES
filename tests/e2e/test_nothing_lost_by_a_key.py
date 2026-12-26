"""Three small ways to stand before nothing, in headless Chrome on the fake app: a name that is refused stays in its
field, in the list and over the session; Tab with no session leaves the start screen; a page that is older than the
backend's last start says so in words.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_nothing_lost_by_a_key.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a session of the scene
LONG = "x" * 81                                                              # one sign too many for a name
FIELD = "(f => f ? [f.value.length, f.selectionStart, document.activeElement === f] : null)(document.querySelector(%r))"
OLDER = """(() => { const real = window.fetch; window.fetch = () => { window.fetch = real;
  return Promise.resolve(new Response('not found', {status: 404})); }; })()"""


async def refused_name(person, page, opened: str, field: str) -> list:
    """`LONG` typed over the name and sent: what the field holds then; mended by a few erased signs, and sent again."""
    await double_press_on(person, opened); await until(page, f"!!document.querySelector('{field}')", 5.0)
    await page.send("Input.insertText", {"text": LONG}); await person.key("Enter"); await settle(0.6)
    kept = await page.eval(FIELD % field)
    for _ in range(3):
        await person.key("Backspace")
    await person.key("Enter"); await settle(0.6)
    return [kept, await page.eval(FIELD % field),
            await page.eval(f"window.__ade.state().rows.find((r) => r.key === '{ROW}').name.length")]


async def body(person, _app) -> dict:
    """Tab first, with nothing selected; then the names; then the page grown old."""
    page, seen = person.page, {}
    await unfolded(person); await to_list(page)
    seen["before"] = await page.eval("(s => [s.view.selected, s.view.tab])(window.__ade.state())")
    await person.key("Tab"); await settle(0.5)
    seen["tab"] = [await page.eval("window.__ade.state().view.tab"), await page.eval(SAID),
                   await page.eval("(document.querySelector('.pane-card') || {}).offsetHeight > 0")]
    await unfolded(person, ROW)
    seen["list"] = await refused_name(person, page, f'#sessions .row[data-key="{ROW}"] .name', ".rename-field")
    seen["over"] = await refused_name(person, page, "#tabs .tab-session .tab-text", ".name-field")
    await to_list(page); await page.eval(OLDER); await person.key("p"); await settle(0.4)
    seen["older"] = await page.eval(SAID)
    return seen


def test_a_key_never_leaves_its_person_before_nothing(tmp_path, request):
    # Catches: a long name to be typed again for one sign too many; an empty pane with no word after Tab; «SyntaxError:
    # Unexpected token …» on the message line.
    seen = run_pair(tmp_path, request, ("shell",), body)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["before"][0] is None and seen["tab"][0] == seen["before"][1] and seen["tab"][2], seen
    assert "no session is selected" in seen["tab"][1], seen
    for where in ("list", "over"):
        assert seen[where] == [[81, 81, True], None, 78], seen
    assert "started again since this page was opened" in seen["older"], seen
