"""A name that is being typed goes with its conversation when the session comes back under another key (`js/edit`
`follow`), in headless Chrome on the fake app with the scene `recorded`: a session of a terminal that is gone sleeps in
the list; the double press on its name opens it, which wakes it; its new row takes the field, with what stands in it,
its caret and the keys, and the rest of the name is typed there. ↵ then names the new row. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_rename_woken.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # the commands that the page sends
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes import recorded                                      # the scene's keys

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FIELD = """(f => f ? [f.closest('.row').dataset.key, f.value, f.selectionStart, document.activeElement === f] : null)(
  document.querySelector('#sessions .rename-field'))"""                      # in which row, what it holds, its keys
WOKEN = f"window.__ade.state().view.selected === {recorded.WOKEN_I!r}"       # the conversation under its new key
NAMED = f"(window.__ade.state().rows.find((r) => r.key === {recorded.WOKEN_I!r}) || {{}}).name"


async def checks(person, _app) -> dict:
    """The name typed before, over and after the wake."""
    page, seen = person.page, {}
    await unfolded(person); await page.eval(SENT)
    await until(page, "window.__ade.state().rows.filter((r) => r.recorded).length === 2", 15.0)
    await double_press_on(person, f'#sessions .row[data-key="{recorded.LOST_I}"] .name')
    await until(page, f"{FIELD} !== null", 5.0); await settle(0.4)
    await person.type("pay"); seen["typed"] = await page.eval(FIELD)
    for _ in range(12):                                                      # until the scene's CLI has it back
        await command(page, "restart", {"session": recorded.GO}); await settle(0.4)
        if await page.eval(WOKEN):
            break
    seen["woken"] = await page.eval(FIELD); await page.eval(TAKE)
    for letter in "slips":                                                   # the rest of it
        await person.type(letter); await settle(0.06)
    seen["then"] = [await page.eval(FIELD), [name for name, _ in await page.eval(TAKE)]]
    await person.key("Enter"); await until(page, f"{NAMED} === 'payslips'", 5.0)
    seen["kept"] = await page.eval(FIELD)
    return seen


def test_a_name_that_is_typed_goes_with_its_conversation(tmp_path, request):
    """The field, its words, its caret and the keys, in the new row; nothing else is done by the letters."""
    seen = run_pair(tmp_path, request, ("recorded",), checks)
    # Catches: a field that is gone with the old row, and `s` of the name that stops the session just woken.
    assert seen["typed"] == [recorded.LOST_I, "pay", 3, True], seen
    assert seen["woken"] == [recorded.WOKEN_I, "pay", 3, True], seen
    assert seen["then"] == [[recorded.WOKEN_I, "payslips", 8, True], []] and seen["kept"] is None, seen
