"""The window at the scale of a person's real use: the fake app with the scene `crowd` (eleven rows,
a conversation of 64 MiB beside 207 subagents, the home folder as a session's folder, a watcher that takes 1.5 s to
start and 3 s for the home, which it refuses as over the bound), in headless Chrome. A whole-tree guard over three fixes,
each of which has its own red test: commands keep answering while the large row is read, and a selection's panels
never wait for its watcher. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_crowd.py [--shots DIR]
"""
import asyncio                                                               # the page's checks
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
import sys                                                                   # the app's own interpreter
from pathlib import Path                                                     # the repository

import pytest                                                                # the `browser` marker

from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes import crowd                                         # its rows, written out there

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
HOME_ROW = f"{0xc0 + 7:08x}"                                                 # the background row on the home folder
ATLAS_ROW = f"sid:{crowd.ATLAS_SID}"                                         # the large interactive row, by its key
RTT_MAX_MS = 300                                                             # a command's round trip, at most (the page,
                                                                             # the socket and the loop together)
NOTE = "this folder is too large to be watched: Files and the Diff tab are read again every 10 s"  # the tab's words for the slow poll
SELECT_AND_TIME = """(async () => {{
  const send = (name, args) => fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
                                                 body: JSON.stringify({{name, args}})}}).then((r) => r.json());
  const key = {key}, began = performance.now(), rtts = [];
  let shown = null;
  const selected = send('select', {{session: key}});
  while (performance.now() - began < {span}) {{
    const t = performance.now();
    await send('commands', {{}});
    rtts.push(performance.now() - t);
    const s = window.__ade.state(), p = s.panels;
    if (shown === null && s.view.selected === key && p.files && p.diff) shown = performance.now() - began;
    await new Promise((r) => setTimeout(r, 25));
  }}
  await selected;
  return {{shown, worst: Math.max(...rtts), answers: rtts.length}};
}})()"""                                                                     # a selection, and commands meanwhile


async def crowd_app() -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app --scene crowd` and read the address it prints."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--scene", "crowd",
                                               cwd=str(REPO), stdout=asyncio.subprocess.PIPE)  # the scene
    line = (await asyncio.wait_for(app.stdout.readline(), 30)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def within(page, expression: str, timeout: float):
    """`expression`'s value once truthy, or None at the deadline (every value is gathered before any is judged)."""
    for _ in range(int(timeout / 0.2)):                                      # bounded
        value = await page.eval(expression)                                  # now
        if value:                                                            # holds
            return value                                                     # seen
        await asyncio.sleep(0.2)                                             # a pause
    return None                                                              # never held: judged below


async def crowd_checks(person) -> dict:
    """The large row, then the home row: how soon their panels came, how long a command waited meanwhile."""
    page, seen = person.page, {}                                             # the page; what was found
    await until(page, "window.__ade.state().rows.length === 11", timeout=20)  # the list read
    seen["atlas"] = await page.eval(SELECT_AND_TIME.format(key=json.dumps(ATLAS_ROW), span=4000))  # 64 MiB
    seen["strip"] = await within(page, "window.__ade.state().panels.strip.length", 30)  # its 207 subagents
    await person.shot("crowd-01-atlas")
    seen["home"] = await page.eval(SELECT_AND_TIME.format(key=json.dumps(HOME_ROW), span=1500))  # watcher: 3 s
    seen["home_note"] = await within(page, f"(() => {{ const d = window.__ade.state().panels.diff; return d && "
                                           f"d.notes.some((n) => n.message === {json.dumps(NOTE)}); }})()", 15)
    await person.shot("crowd-02-home")
    return seen                                                              # for the assertions


def test_the_window_stays_answering_at_the_scale_of_the_first_real_use(tmp_path, request):
    """The home row's tabs come before its watcher (3 s) could, and the slow poll says so; while the large row's
    64 MiB and 207 subagents are read, no command waits more than 300 ms. Would catch: a selection that waits for
    the watcher, or a backend loop held by a conversation file or a watcher's build."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await crowd_app()                                         # the scene
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await crowd_checks(person)
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 15) == 0               # cleanly
    seen = asyncio.run(body())
    print(f"crowd: {json.dumps(seen)}")                                     # every value, before any is judged
    assert seen["home"]["shown"] is not None and seen["home"]["shown"] < 1500  # before the watcher's 3 s
    assert seen["home_note"] and seen["strip"] == 207                        # the slow poll said; the strip read
    assert seen["home"]["worst"] < RTT_MAX_MS and seen["atlas"]["worst"] < RTT_MAX_MS  # the loop never held
