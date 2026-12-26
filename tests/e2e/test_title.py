"""The window's title (`js/title`), in headless Chrome on the fake app with the scene `notice_stack` (the stand-in of
`test_notify_page`: no desktop notification is ever made). No session is started.

- With no session needing you the title is the page's own name, «HAIDES»; with one, «HAIDES, 1 needs you»; with
  two, «HAIDES, 2 need you» (the Sessions head's own words).
- With two needing you, the backend stopped (the fake app ended): the banner's words name the product alone, «the
  HAIDES backend stopped: restart HAIDES», never the title with its count.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_title.py [--shots DIR]
"""
import asyncio                                                               # the run, the app's end
import json                                                                  # every value, printed
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import moved                                      # a row's next event
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_notify_page import install                               # no desktop notification ever made
from tests.e2e.test_settings import scene_app                                # the fake app with scenes
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notice_stack import FIRST, SECOND                    # two rows that come to need you

pytestmark = pytest.mark.browser                                             # collected only with --e2e
READ = "[window.__ade.state().need_you, document.title]"                     # the count pushed, the title drawn
STOPPED = "document.documentElement.dataset.link === 'stopped' && document.body.dataset.linkWords"  # the banner


async def checks(person, app) -> dict:
    """The title at 0, 1 and 2; then the backend ended and the banner's words."""
    page, seen = person.page, {}                                             # the page; what was found
    await install(person, "granted")                                         # the stand-in, the page reloaded
    seen["0"] = await until(page, f"(r => r[0] === 0 && r)({READ})")         # nobody needs you
    await moved(page, FIRST, "needs")                                        # one
    seen["1"] = await until(page, f"(r => r[0] === 1 && r[1] !== 'HAIDES' && r)({READ})")
    await moved(page, SECOND, "needs")                                       # two
    seen["2"] = await until(page, f"(r => r[0] === 2 && r[1].includes('2') && r)({READ})")
    app.send_signal(signal.SIGTERM)                                          # the backend ends
    seen["ended"] = await asyncio.wait_for(app.wait(), 10)                   # cleanly
    seen["banner"] = await until(page, STOPPED, 45.0)                        # from 30 s: the banner
    seen["title_then"] = await page.eval("document.title")                   # the count still there
    await person.shot("title-banner-stopped")
    return seen                                                              # for the assertions


def test_the_title_counts_who_needs_you_and_the_banner_names_the_product(tmp_path, request):
    """One run, every value read, then judged."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app("notice_stack")                           # the scene's fakes
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, app)                                 # the checks
        finally:
            await person.stop()                                              # Chrome ends
            if app.returncode is None:                                       # not ended by the check
                app.send_signal(signal.SIGTERM)                              # the fake app ends
                assert await asyncio.wait_for(app.wait(), 10) == 0           # cleanly
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a title that never counts, says «need» for one, or keeps a count that went.
    assert (seen["0"], seen["1"], seen["2"]) == ([0, "HAIDES"], [1, "HAIDES, 1 needs you"], [2, "HAIDES, 2 need you"])
    # Catches: the banner built from the title as it stands («restart HAIDES, 2 need you»).
    assert seen["ended"] == 0 and seen["title_then"] == "HAIDES, 2 need you"
    assert seen["banner"] == "the HAIDES backend stopped: restart HAIDES"
