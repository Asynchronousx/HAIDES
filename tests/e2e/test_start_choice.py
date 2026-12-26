"""A start says the model and the effort chosen, in headless Chrome on the fake app with the scene `start_choice` (a
launch prints its redacted line in the pane, waits for Enter, and lists one new session): the value `model` of New
session reads «Auto» the first time; its list holds the models, then the effort; a press in each is what the value says,
what a forced push leaves, what stays through the keys of the list without anything else moving, and what the launch
runs; the panel opened again shows them, its list closed. A start with nothing chosen: `test_auto_row.py`; by the keys
only: `test_auto_keys.py`. A restart of the app keeps them: `tests/usecases/test_last_choice_kept.py` (the fake app's
store is in memory).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_choice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import VALUE, choose                              # what the value says; a press in each row
from tests.e2e.new_session_page import NEW, holds, press_line                # the panel as drawn; a press on a value
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command, settle                              # a command, as a click sends it; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
KEYS = ("ArrowLeft", "ArrowRight", "ArrowDown", "ArrowRight", "ArrowLeft", "ArrowUp", "Escape")  # in the open list


async def keys(person, seen: dict) -> None:
    """The list opened and looked through by the keys: the light moves, nothing is taken until ↵."""
    page, steps = person.page, []                                            # the page; what each key left
    await press_line(person, "model"); await holds(page, "p.focus === 'model'")
    for key in KEYS:                                                         # one key at a time
        await person.key(key); await settle(0.1); now = await page.eval(NEW)
        steps.append([key, now["focus"], now["folder"], await page.eval(VALUE)])
    seen["keys"] = steps                                                     # judged by the test


async def checks(person, app) -> dict:
    """The first time, then a choice, a push, the keys, the start, the panel again."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().settings.models.length === 4")   # the lists pushed
    await page.eval(OPEN); seen["first"] = await holds(page, "p.lines.length > 2")  # the very first time
    await person.shot("start-choice-01-first")
    await choose(person, "sonnet", "high")                                   # a press in each row
    seen["chosen"] = await page.eval(NEW)
    shown = await page.eval("window.__ade.state().view.branch_shown")        # a value a push will change
    await command(page, "toggle-branch")                                     # a push forced
    await until(page, f"window.__ade.state().view.branch_shown === {json.dumps(not shown)}")
    seen["pushed"] = await page.eval(NEW)                                    # the presses stay
    await press_line(person, "model"); seen["list"] = (await holds(page, "p.open === 'model'"))["boxes"]
    await person.shot("start-choice-02-list"); await person.key("Escape")
    await keys(person, seen)                                                 # the list's keys
    await page.eval("(document.querySelector('.first-prompt').focus(), 1)")
    await person.key("Enter")                                                # from the prompt: the launch runs
    seen["screen"] = await until(page, "(s => s.includes('--settings') && s)(window.__ade.screen())", 15.0)
    seen["panel-closed"] = await until(page, "document.getElementById('panel').hidden")
    await until(page, "document.activeElement.classList.contains('xterm-helper-textarea')")  # the keys, by itself
    await person.key("Enter")                                                # the launch's one line: it ends
    seen["kept"] = await until(page, "(v => v.last_model && [v.last_model, v.last_effort])(window.__ade.state().settings.values)", 15.0)
    await page.eval(OPEN); seen["again"] = await holds(page, "p.lines.length > 2")  # again
    await press_line(person, "model"); seen["again-open"] = (await holds(page, "p.open === 'model'"))["boxes"]
    return seen                                                              # for the assertions


def test_every_start_says_a_model_and_an_effort(tmp_path, request):
    """The value `model` and what it starts, on the fake app."""
    seen = run_pair(tmp_path, request, ("start_choice",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    models, efforts = ["auto", "haiku", "sonnet", "opus", "fable"], ["auto", "low", "medium", "high", "xhigh", "max"]
    marked = [["model", [f"*{m}" if m == "sonnet" else m for m in models]],
              ["effort", [f"*{e}" if e == "high" else e for e in efforts]]]  # the list with the two chosen
    first, chosen = seen["first"], seen["chosen"]                            # the very first time; a press in each row
    # Catches: a list open unasked, a value chosen for the person, or the keys elsewhere than in the prompt.
    assert first["lines"] == ["in: ~/project-1", "with: Claude Code", "model: Auto"], first
    assert first["open"] is None and first["focus"] == "new-first-prompt", first
    # Catches: a press that the value does not say, a list left open after the last choice, the keys left in it.
    assert chosen["lines"][2] == "model: sonnet · high" and chosen["open"] is None, chosen
    assert chosen["focus"] == "new-first-prompt" and seen["list"] == marked, [chosen, seen["list"]]
    assert seen["pushed"] == chosen                                          # catches: a push undoing a press
    # Catches: a look through the list that chooses, that moves the folder, or that leaves the list before Esc.
    assert [one[1] for one in seen["keys"]] == ["model", "model", "effort", "effort", "effort", "model", "model"], seen["keys"]
    assert {(one[2], one[3]) for one in seen["keys"]} == {("~/project-1", "sonnet · high")}, seen["keys"]
    # Catches: a launch run with another model or effort than shown, or the two flags after the settings.
    assert "claude --bg --model sonnet --effort high --settings " in seen["screen"] and seen["panel-closed"]
    # Catches: a start that worked not kept as the person's last choice, or the panel not opening on it, closed.
    assert seen["kept"] == ["sonnet", "high"]
    assert seen["again"]["lines"][2] == "model: sonnet · high" and seen["again"]["open"] is None, seen["again"]
    assert seen["again-open"] == marked, seen["again-open"]
