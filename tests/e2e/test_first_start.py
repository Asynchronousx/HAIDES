"""From the first start to the first session on a computer without Claude Code, by the keys alone, in headless Chrome: the
real backend over the real adapters, in this process, and the made-up CLI (`tests/programs/made_up_cli.py`) as the only
coding CLI there. No `claude` is on the PATH; the pointer is never used.

F1. The first screen leads with the CLI that is there; ↵ adds it.
F2. New session opens on the one thing that is not known, the folder: the list of `in` stands open with the folders of the
    home, the keys in its field; `with` names the one CLI there is. A folder's name and ↵ take it, ↵ again starts the
    session: it opens in the pane, the only row. The next time everything has a value.
F3. «Claude» is written on none of these screens, nor in a hint or in a word for a reader, but in the first one's foot.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_first_start.py [--shots DIR]
"""
import asyncio                                                               # the backend and the browser on one loop
import json                                                                  # every value, printed
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from ade.adapters.clock import Clock                                         # the code's lifetime
from tests.contract.test_added_cli import App                                # the real backend, both made-up programs
from tests.e2e.cdp import CTRL                                               # the reserved chord
from tests.e2e.new_session_page import NEW, holds                            # New session, as it is drawn
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.real_app import serve                                         # served for a browser
from tests.e2e.test_window import until                                      # a page condition
from tests.usecases.held_rig import MadeUp                                   # the CLI

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SAID = """(() => { const shown = (e) => e.getClientRects().length > 0;
  const hints = [...document.querySelectorAll('[title],[aria-label],[aria-description]')].filter(shown)
    .flatMap((e) => [e.title, e.ariaLabel, e.ariaDescription]);
  return [document.body.innerText, ...hints].filter(Boolean).join('\\n').split('\\n').filter((t) => /claude/i.test(t)); })()"""
FOOT = ["Claude Code was not found. To install it, run this in a terminal:", "curl -fsSL https://claude.ai/install.sh | bash"]
CARD = "(document.querySelector('.pane-card') || { dataset: {} }).dataset.kind"  # which card the pane shows
ROWS = "[...document.querySelectorAll('#sessions .row')].map((r) => r.ariaLabel)"  # each as a reader hears it
BOX = "!document.getElementById('tb-menu').hidden"                           # the box under the person icon
ASKS = f"[document.querySelector('.tb-account').getClientRects().length > 0, {BOX}]"  # the icon; its box


async def keys_alone(person, app) -> dict:
    """The person's way through it, no pointer."""
    page, seen = person.page, {}                                             # page 1; per screen

    async def said() -> "list[str]":
        """The lines with that name in them; the made-up home's own path has it too."""
        return [line for line in await page.eval(SAID) if "claude" in line.replace(str(app.claude.home), "").lower()]
    await page.viewport(1280, 800)                                           # the window's own size
    await until(page, f"{CARD} === 'others'", 20.0); await settle()          # the first check has ended
    seen["first"] = [await page.eval("document.querySelector('.pane-card').innerText.split('\\n')[0]"), await said()]
    await person.shot("first-start-1-screen"); await person.key("Enter")     # it is added
    await until(page, f"{CARD} === 'none'", 20.0); await settle()            # the start card
    added = await said()                                                     # before the box of the accounts, which has
    await person.key("c"); await until(page, BOX, 5.0); await settle()       # a dim line for the CLI that is not there
    seen["added"] = [await page.eval(ASKS), added]
    await person.key("Escape"); await until(page, f"!({BOX})", 5.0)          # and out of it
    await person.key("n"); await holds(page, "p.focus === 'other-folder'"); await settle()  # the keys stand there
    seen["home"] = await page.eval("[...document.querySelectorAll('#panel .folder-name')].map((e) => e.dataset.name)")
    seen["new"] = [await page.eval(NEW), await said()]
    await person.type("photos"); await holds(page, "p.dim.includes('~/photos')")  # a folder of the home, by its name
    await person.shot("first-start-2-new"); await person.key("Enter")        # it is taken
    seen["taken"] = await holds(page, "p.open === null && p.focus === 'new-first-prompt'")  # the keys in the prompt
    await settle(); await person.key("Enter")                                # it starts
    await until(page, "window.__ade.state().rows.length === 1", 20.0)        # in the list
    await until(page, "window.__ade.state().view.selected === window.__ade.state().rows[0].key", 20.0)
    await settle(1.0); await person.key("q", CTRL); await settle(1.0)           # the manager beside it
    seen["session"] = [await page.eval(ROWS), app.backend.hub.state()["rows"][0]["source"], await page.eval(ASKS),
                       await said()]
    await person.shot("first-start-3-list")
    await person.key("n"); await holds(page, "p.lines"); await settle()      # and the next one, with a row there
    seen["next"] = [await page.eval(NEW), await said()]
    return seen                                                              # for the assertions


def test_from_the_first_start_to_the_first_session_by_the_keys_alone(tmp_path, request):
    """F1 to F3, one run."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def run() -> dict:
        made = MadeUp(); app = App(made)                                     # the CLI; the backend, nothing run yet
        (app.claude.bin / "claude").unlink()                                 # as on a computer that never had it
        (app.claude.home / "photos").mkdir()                                 # a folder of the person's
        runner, address = await serve(app.backend, Clock())
        person = AutoPerson(address, evidence, tmp_path / "chrome-profile")  # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await keys_alone(person, app)
        finally:
            await person.stop()                                              # Chrome ends, then what it looked at
            await app.end()
            await runner.cleanup()                                           # the port is released
            made.server("stop")
            await made.end()
    seen = asyncio.run(run())
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a first screen that a key does not pass, or one that talks of a CLI this person does not use.
    assert seen["first"] == ["Made up is on this computer", FOOT], seen["first"]
    # Catches: an icon or a key that waits for a second CLI; a New session that does not say what is missing.
    assert seen["added"][0] == [True, True] and seen["session"][2] == [True, False], seen
    new, taken, after = seen["new"][0], seen["taken"], seen["next"][0]
    assert new["open"] == "in" and new["lines"][:2] == ["in: which folder?", "with: Made up"], new
    assert "~/" in seen["home"] and any("photos" in name for name in seen["home"]), seen["home"]  # Catches: an empty list
    # Catches: a folder taken that starts something by the same ↵, or that is not the one named.
    assert taken["folder"] == "~/photos" and taken["go"] == "↵ start", taken
    # Catches: a panel that asks again what it knows now; a model offered where the CLI's own is the one.
    assert after["lines"] == ["in: ~/photos", "with: Made up", "model: chosen in Made up"] and after["open"] is None, after
    # Catches: a session that needs the pointer to start, or that runs on the first account, which nobody has here.
    assert len(seen["session"][0]) == 1 and seen["session"][0][0].endswith("folder photos"), seen["session"]
    assert seen["session"][1] == "madeup", seen["session"]
    # Catches: one word of Claude Code on any screen but the first one's foot.
    assert [seen[one][-1] for one in ("added", "new", "session", "next")] == [[]] * 4, seen
