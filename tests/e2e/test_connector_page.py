"""A page the claude.ai artifacts connector published, in the menu of the session's pages: headless Chrome on the fake app with
the scene `worked_folders`, whose row `00000002` has a `frame-link` page, the recorded connector publish and a
connector read of another page. Both published pages are lines, in order, the read one is not; a press on the
connector's line hands its link to the browser.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_connector_page.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.pages_menu import URLS, open_pages, pages_drawn, press_page   # the pages over the session
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_files import opened_address                             # what the fake browser was handed
from tests.e2e.test_worktree_switch import opened, scene_app                 # the scene; row 2 open
from tests.fakes.scenes.worked_folders import FRAME, PUBLISHED               # the two pages' links

pytestmark = pytest.mark.browser                                             # collected only with --e2e


def test_a_connector_page_is_listed_and_opens(tmp_path, request):
    # Catches: a page the connector published missing from the menu (the line read `frame-link` only), a page the
    # session only read listed, or a press on the connector's line that does not hand its link to the browser.
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app("worked_folders")                         # the scene
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            await opened(person)                                             # row 00000002 selected, its Files drawn
            await pages_drawn(person.page, 2)                                # both pages counted
            await open_pages(person)                                         # the menu
            seen = {"urls": await person.page.eval(URLS)}                    # in order
            await person.shot("connector-page")
            await press_page(person, seen["urls"].index(PUBLISHED))          # the connector's line
            seen["opened"] = await opened_address(app)                       # what the browser was handed
            return seen
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())
    assert seen["urls"] == [FRAME, PUBLISHED]                                # the frame's page, then the publish's; no read
    assert seen["opened"] == PUBLISHED                                       # the browser, and nothing else
