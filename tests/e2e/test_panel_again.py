"""The control of a panel, pressed again, closes it, and what stood before stands again: the pane with the keys where
they were, the start card, or the panel it was opened over. The same for its key. In headless Chrome on the fake app.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_again.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import ROWS, SCENES                                 # sessions of five CLIs; which is whose
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_window import click_row, until                                   # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SEES = """(() => { const a = document.activeElement, p = document.getElementById('pane');
  return [p.dataset.panel || '', a.closest('#panel') ? 'panel' : a.closest('#sessions') ? 'list'
    : a.closest('#term, .pane-card') ? 'terminal' : 'elsewhere']; })()"""    # the open panel; where the keys are
LIT = """[...document.querySelectorAll('[data-opens].on')]
  .map((e) => e.dataset.opens + ' ' + e.getAttribute('aria-expanded'))"""    # the lit controls, as told
CARD = "(e => !!e && e.getClientRects().length > 0)(document.querySelector('.pane-card'))"  # the start card in the pane
GEAR, HELP, MARK, CLOCK = ".tb-settings", "#controls .help-ctl", "#topbar .mark-ctl", ".history-ctl"


async def checks(person, _app) -> dict:
    """Each control twice, one over another, each key twice."""
    page, seen = person.page, {}

    async def press(selector: str) -> list:
        """A press on that control, and what stands then."""
        await click(person, selector); await settle(0.4)
        return await page.eval(SEES)

    async def key(name: str) -> list:
        """A key, and what stands then."""
        await person.key(name); await settle(0.4)
        return await page.eval(SEES)

    await unfolded(person)
    seen["card"] = [await page.eval(CARD), await press(GEAR), await page.eval(LIT), await page.eval(CARD)]
    await person.shot("again-01-settings")
    seen["card back"] = [await press(GEAR), await page.eval(LIT), await page.eval(CARD)]
    await person.shot("again-02-back")
    for name, control in (("help", HELP), ("about", MARK), ("history", CLOCK)):  # the same rule for each
        seen[name] = [await press(control), await press(control)]
    seen["over"] = [await press(HELP), await press(GEAR), await press(GEAR), await press(HELP)]
    seen["round"] = [await press(GEAR), await press(HELP), await press(GEAR), await press(GEAR)]
    seen["esc"] = [await press(HELP), await press(GEAR), await key("Escape")]
    seen["keys"] = [await key(","), await key(","), await key("?"), await key("?"), await key("h"), await key("h")]
    await click_row(person, (await page.eval(ROWS))["lead"])                 # a session, its terminal with the keys
    await until(page, f"{SEES}[1] === 'terminal'")
    seen["terminal"] = [(await page.eval(SEES))[1], (await press(GEAR))[1], (await press(GEAR))[1]]
    return seen


def test_pressed_again_a_panel_closes_and_what_stood_before_stands(tmp_path, request):
    """One run."""
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp_path)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    none = ["", "list"]                                                      # no panel; the keys in the list again
    # Catches: a second press that opens the panel once more; a control that does not say its panel is open.
    assert seen["card"][:3] == [seen["card back"][2], ["settings", "panel"], ["settings true"]]
    assert seen["card back"][:2] == [none, []]
    for name in ("help", "about", "history"):
        assert seen[name] == [[name, "panel"], none], name
    # Catches: a panel that was open under it and is lost; two that lead to each other; Esc that closes less.
    here, there = ["help", "panel"], ["settings", "panel"]
    assert seen["over"] == [here, there, here, none] and seen["round"] == [there, here, there, none]
    assert seen["esc"] == [here, there, none]
    # Catches: the key that opens it and does nothing, or types, the second time.
    assert seen["keys"] == [there, none, here, none, ["history", "panel"], none]
    # Catches: the keys left in the list, or nowhere, when they were in the session.
    assert seen["terminal"] == ["terminal", "panel", "terminal"]
