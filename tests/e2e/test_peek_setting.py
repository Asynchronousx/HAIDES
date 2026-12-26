"""The settings panel's line `Edge peek`, on the fake app with the scene `whole`: a line of the box «More» opens,
after `Open on`, `Corners` and `Quick commands` and the last of them, drawn as `Corners` is (the word, then `on` `off`,
the chosen one inverse); a press on the `off` of that line sends `edge-peek`, the backend pushes `off`, and the line
draws it inverse. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_setting.py
"""
import asyncio                                                               # the browser and the app's process

import pytest                                                                # the `browser` marker

from tests.e2e.peek_page import window                                       # the fake app and one page
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LINES = """[...document.querySelectorAll('.panel-settings .settings-box-more .settings-line')].map((l) => [l.innerText.replace(/\\s+/g, ' ').trim(),
  [...l.querySelectorAll('.settings-btn.chosen')].map((b) => b.innerText)])"""  # each line, its chosen value
PLACE = """(() => { const box = document.querySelector('.panel-settings .settings-box-more');
  const lines = [...box.querySelectorAll('.settings-line')];
  return [lines.length === 4,
          box.previousElementSibling.classList.contains('settings-box-more-row')]; })()"""  # its place
OFF_OF_PEEK = """(() => { const lines = [...document.querySelectorAll('.panel-settings .settings-box-more .settings-line')];
  const b = [...lines[3].querySelectorAll('.settings-btn')].find((e) => e.innerText.trim() === 'off');
  b.scrollIntoView({block: 'center'}); const r = b.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })()"""                 # where the press goes


async def setting_line(person) -> dict:
    """Open the settings panel as its key does, then «More»; read its lines; press `off` on Edge peek; read again."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.eval("(() => { document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})); return 1; })()")
    await until(page, "document.querySelectorAll('.panel-settings .settings-line').length >= 6")  # drawn
    await unfold(person, "More")                                             # the line is inside «More»
    seen["before"] = await page.eval(LINES)                                  # every line, as drawn
    seen["place"] = await page.eval(PLACE)                                   # before the switch, in «More»'s box
    x, y = await page.eval(OFF_OF_PEEK)                                      # that line's `off`
    await asyncio.sleep(0.3)                                                 # the scroll settles before the press
    await (await person.front()).mouse(x, y)                                 # pressed and released
    seen["pushed"] = await until(page, "window.__ade.state().settings.values.edge_peek === 'off' && 'off'")
    seen["after"] = await until(page, f"(l => l[3][1][0] === 'off' && l)({LINES})")  # drawn inverse
    return seen                                                              # for the assertions


def test_the_edge_peek_line_is_the_last_and_a_press_on_its_off_is_pushed(tmp_path):
    """`Edge peek on off` is the panel's last line, `on` chosen at a first start; `off` pressed: pushed, inverse."""
    # Catches: the line missing or not last (something above it moved), a press on the notifications' `off`
    # instead, or a choice sent and not drawn back from the pushed state.
    async def body():
        async with window(tmp_path) as person:                               # the scene `whole`
            return await setting_line(person)                                # the checks
    seen = asyncio.run(body())                                               # one run
    assert seen["before"][3] == ["Edge peek on off", ["on"]]                 # its line, `on` at a first start
    assert seen["before"][2] == ["Quick commands when asked always", ["always"]]          # the line before it
    assert seen["before"][1] == ["Corners square round", ["square"]]         # and the one before that
    assert seen["place"] == [True, True]                                     # before the switch, in «More»'s box
    assert seen["pushed"] == "off" and seen["after"][3] == ["Edge peek on off", ["off"]]  # pushed, inverse
    assert seen["after"][2] == ["Quick commands when asked always", ["always"]]           # the line before it untouched
    assert seen["after"][1] == ["Corners square round", ["square"]]          # nor the first
