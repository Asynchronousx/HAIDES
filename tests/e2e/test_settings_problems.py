"""A damaged or refused settings file is said on the page, in headless Chrome on the
fake app with the scene `settings_problems`: once in the key menu's message line after the start, and at the top of
the settings panel while the problems last. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_settings_problems.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.settings_page import into_view, unfold                       # a folding row; a row in view
from tests.e2e.test_settings import click, scene_app                         # a real click; the fake app
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SETTINGS = ("settings.json: 1 setting was left out, every other one is as you set it: size: must be from 9 to 24, not 99. "
            "A change keeps the file as found beside it, as settings.json.refused-<time>")  # and what a change does
KEYS = "keys.json is refused, the default key map applies: "                 # it names no way back to the list
TOP = "[...document.querySelectorAll('.settings-problems .problem')].map((e) => e.innerText)"  # the panel's top


async def checks(person) -> dict:
    """The key menu's line after the start; the panel's top; the line again after another push."""
    seen, page = {}, person.page                                             # what was found; the page
    seen["said"] = await until(page, "document.querySelector('#keymenu .said').innerText")  # once, after the start
    await person.key("q", CTRL)                                              # the manager: the key menu shown
    await until(page, "!document.getElementById('keymenu').hidden")          # unfolded
    await click(person, ".tb-settings")                                    # the key menu's button
    seen["top"] = await until(page, f"(() => {{ const t = {TOP}; return t.length && t; }})()")  # at the panel's top
    seen["first"] = await page.eval("document.querySelector('.panel-settings').firstElementChild.className")
    await person.shot("settings-problems-01")
    await page.eval("document.querySelector('#keymenu .said').textContent = ''")  # the line read and cleared
    await unfold(person, "More")                                             # Corners is inside «More»
    await into_view(page, ".settings-btn", "round")                          # in the panel's view
    await click(person, ".settings-btn", "round")                            # a change: another push
    seen["after"] = await until(page, f"(() => {{ const t = {TOP}; return t.length === 1 && t; }})()")  # the map's left
    seen["again"] = await page.eval("document.querySelector('#keymenu .said').innerText")  # said once, not again
    return seen                                                              # for the assertions


def test_problems_are_said_once_and_shown_while_they_last(tmp_path, request):
    """The two problems of the start: said once, drawn at the panel's top; a change ends the settings' one."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app("settings_problems")                      # the scene's fakes
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person)                                      # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    assert seen["said"].startswith(SETTINGS + "; " + KEYS)                  # both, in one line
    assert seen["top"][0] == SETTINGS and seen["top"][1].startswith(KEYS)    # each on its line
    assert seen["first"] == "settings-problems"                              # at the panel's top
    assert seen["after"][0].startswith(KEYS) and seen["again"] == ""         # the file written whole; said once
