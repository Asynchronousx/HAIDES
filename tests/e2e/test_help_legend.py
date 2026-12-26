"""The dot explained in the help panel (the person: «agreed on those colour, but need explanation or
hovering»), in headless Chrome on the fake app with the scene `dots`: a section headed `The dot`, above the limits, its
seven lines each drawn with the real glyph in its real class, then (while
Settings allows it) the sign of the session that leads the others, then the line of the CLIs' signs (what it says: `test_new_session_read.py`), all reachable by the wheel at 1280×800. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_help_legend.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_dots import QUIET                                        # an idle dot's quieter tone
from tests.e2e.test_look import ROLE                                         # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LEGEND = """(() => { const box = document.getElementById('panel').getBoundingClientRect();
  const lines = [...document.querySelectorAll('.panel-help .help-legend .help-row')].filter((e) => e.offsetParent);
  return lines.map((e) => { const r = e.getBoundingClientRect(), mark = e.firstElementChild;
    return {glyph: mark.textContent, colour: getComputedStyle(mark).color, words: e.lastElementChild.textContent,
            inside: r.top >= box.top - 0.5 && r.bottom <= box.bottom + 0.5}; }); })()"""  # each line as drawn
HEADS = "[...document.querySelectorAll('.panel-help .field-head')].map((e) => e.firstElementChild.textContent)"
WHEEL_AT = "(r => [r.left + 40, r.top + r.height / 2])(document.getElementById('panel').getBoundingClientRect())"  # beside
# the column, where no list takes the wheel (a list of the panel scrolls itself under the pointer: `js/scroll`)


async def checks(person, _app) -> dict:
    """The help panel at 1280×800; the legend before and after the wheel."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager
    await page.viewport(1280, 800)                                           # the smaller window
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # `?`'s action
    await until(page, "document.querySelectorAll('.panel-help .help-legend .help-row').length === 9", 10.0)
    seen["heads"] = await page.eval(HEADS)                                   # the sections, in reading order
    seen["before"] = await page.eval(LEGEND)                                 # as first drawn
    x, y = await page.eval(WHEEL_AT)                                         # over the panel, beside its column
    for _ in range(12):                                                      # a notch at a time, bounded
        if all(line["inside"] for line in await page.eval(LEGEND)):          # every line in view
            break                                                            # reached
        await page.wheel(x, y, 120)                                          # down
        await asyncio.sleep(0.2)                                             # scrolled
    seen["after"] = await page.eval(LEGEND)                                  # after the wheel
    seen["roles"] = {name: await page.eval(f"{ROLE}({name!r})") for name in ("orange", "accent", "ready", "waiting", "dim")}
    seen["roles"]["quiet"] = await page.eval(QUIET)                          # the idle dots' quieter tone
    await person.shot("legend-01-help-panel")
    return seen                                                              # for the assertions


def test_the_dot_s_legend_in_the_help_panel(tmp_path, request):
    """Seven lines, each glyph in its role's colour, then the line of the CLIs' signs, which one CLI draws too; above the limits; reachable by the wheel."""
    seen = run_pair(tmp_path, request, ("dots",), checks)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role = seen["roles"]                                                     # the three roles
    # Catches: the legend missing, misplaced (under the commands, out of reach), or worded by another rule.
    assert seen["heads"] == ["Keys", "The dot", "Limits", "Commands"]        # above the limits
    # Catches: a legend drawn with glyphs or colours of its own rather than the list's (it would explain a dot the
    # list does not draw).
    assert [(line["glyph"], line["colour"], line["words"]) for line in seen["after"][:7]] == [
        ("●", role["orange"], "needs you"), ("●", role["accent"], "working"),
        ("●", role["ready"], "ready: finished, not looked at yet"),
        ("●", role["waiting"], "waiting: its turn is over, what it started runs on"),
        ("●", role["quiet"], "idle: your turn, or not running"), ("○", role["quiet"], "open in another terminal"),
        ("a dimmed name", role["dim"], "not running: ↵ or a click wakes it")]
    # Catches: the line of the CLIs' signs missing while the rows carry them, or the leading sign's while it is off.
    assert [line["words"] for line in seen["after"][7:]] == [
        "leads the others: it gives them work and reads their answers", "at the left of a session: the CLI it runs on"]
    # Catches: a legend the panel cannot scroll to at 1280×800 (the panel scrolls by the wheel, as before).
    assert all(line["inside"] for line in seen["after"])                     # every line in view
