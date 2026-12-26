"""The New panel keeps what was typed when it is asked for again while open, in headless Chrome at 1440×900 on the
fake app with the scene `folders_offer` (four known folders). No session is started. The head's `+` opens the panel; a
prompt typed; the second folder of the list of `in` chosen by a press; the head's `+` pressed again → the prompt's text
whole, the second folder still chosen, the prompt has the keys. The same with a list left open.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_new_kept.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds, press_folder, press_line   # New session, as it is drawn
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome; a head press
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORDS = "made-up first prompt, kept"                                         # what the person types
PROMPT = "document.activeElement.id === 'new-first-prompt'"                  # the prompt has the keys
KNOWN = "window.__ade.state().panels.folders.map((f) => f.shown)"            # the folders New session knows


async def left(page) -> dict:
    """What the person has in the panel: the words, the folder, where the keys are."""
    text = await page.eval("document.getElementById('new-first-prompt').value")
    drawn = await page.eval(NEW)
    return {"text": text, "folder": drawn["folder"], "focus": drawn["focus"]}


async def checks(person, _app) -> dict:
    """`+`, a prompt, the second folder; `+` again; `+` with a list open."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager
    await press_head(person, ".plus"); await until(page, PROMPT, 5.0)        # the panel, its prompt focused
    await person.type(WORDS)                                                 # the prompt typed
    seen["second"] = (await page.eval(KNOWN))[1]
    await press_folder(person, seen["second"])                               # chosen by a press
    seen["before"] = await left(page)                                        # as the person left it
    await press_head(person, ".plus"); await frames(page)                    # asked for again
    seen["after"] = await left(page)                                         # kept, or built again
    await press_line(person, "model"); await holds(page, "p.open === 'model'")
    await press_head(person, ".plus"); await frames(page)                    # over an open list
    seen["listed"] = await left(page)
    return seen


def test_the_new_panel_asked_for_again_keeps_the_prompt_and_the_folder(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    kept = {"text": WORDS, "folder": seen["second"], "focus": "new-first-prompt"}  # what the person left
    assert seen["before"] == kept                                            # the setting of the case
    # Catches: the panel built again at a second ask (the typed prompt lost, the first folder chosen again), or the
    # keys left on the `+`.
    assert seen["after"] == kept
    assert seen["listed"] == kept                                            # Catches: keys that stay in an open list
