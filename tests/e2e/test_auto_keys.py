"""The value `model` of New session by the keys only, in headless Chrome on the fake app with the scene `start_choice` (a
launch prints its redacted line in the pane), at 1440×900. From the prompt Tab reaches it; ↵ opens its list with the keys
on the models, ↓ goes to the effort and ↑ back; ↵ on `auto` gives the keys to the effort; there → steps from `auto`, the
first, to `low`, and ↵ takes it: the list closes and the prompt has the keys; ↵ starts with `--effort low` and no
`--model`. No key leaves the panel or moves the folder.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_auto_keys.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds                            # the panel as drawn
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LAUNCHED = "(s => s.split('\\n').filter((l) => l.includes('claude --bg')).pop() || null)(window.__ade.screen())"
WALK = ("Tab", "Enter", "ArrowDown", "ArrowUp", "Enter", "ArrowRight", "Enter")  # the keys


async def checks(person, app) -> dict:
    """The walk, one key at a time, then Enter."""
    page, seen, steps = person.page, {}, []                                  # the page; what was found; per key
    await page.viewport(1440, 900)                                           # the study's window
    await until(page, "window.__ade.state().settings.models.length === 4")   # the lists pushed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    seen["start"] = await holds(page, "p.lines.length > 2 && p.focus === 'new-first-prompt'")
    for key in WALK:                                                         # one key at a time
        await person.key(key); await settle(0.15); now = await page.eval(NEW)
        steps.append([key, now["focus"], now["open"], now["lines"][2], now["folder"]])
    seen["steps"] = steps                                                    # the walk
    await person.shot("auto-keys-01-before-enter")
    await person.key("Enter")                                                # from the prompt: the launch runs
    seen["launched"] = await until(page, LAUNCHED, 15.0)                     # its own line, redacted
    return seen                                                              # for the assertions


def test_the_model_and_the_effort_by_the_keys_only(tmp_path, request):
    """Open the list, choose an effort, start: by the keys only."""
    seen = run_pair(tmp_path, request, ("start_choice",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    prompt, auto, low = "new-first-prompt", "model: Auto", "model: auto · low"  # where the keys begin; the two values
    # Catches: a walk that skips the value or leaves the list; an effort that is taken by a look; one that does not
    # begin on `auto`; a last choice that leaves the list open.
    assert [one[1:4] for one in seen["steps"]] == [["model", None, auto], ["model", "model", auto], ["effort", "model", auto],
        ["model", "model", auto], ["effort", "model", auto], ["effort", "model", auto], [prompt, None, low]], seen["steps"]
    assert {one[4] for one in seen["steps"]} == {seen["start"]["folder"]}    # catches: a key that changes the folder
    # Catches: the start without the effort chosen by the keys, or with a model nobody chose.
    assert seen["launched"].startswith("claude --bg --effort low --settings ") and "--model" not in seen["launched"]
