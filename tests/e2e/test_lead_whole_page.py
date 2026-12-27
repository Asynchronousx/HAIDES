"""One session leads another, from the press on its sign to the answer it has read, as two windows show it: the real
backend over the real adapters and the made-up CLI that leads by its own shell (`tests/contract/test_lead_whole.py`),
in headless Chrome. No coding CLI of the person's is run.

W1. A press on the sign of the session in front puts the first words in its input and sends nothing; the person ends the
    sentence and sends it, and it gives work, reads both answers, with nobody at the keys. The sign, the menu and the row say each step from the state that the real desk pushes; nothing is in orange.
W2. A second window opened meanwhile has the same sign and the same menu. «Stop leading» there ends it in both.
W3. The commands that the page sends are taken as they are: none is refused.
W4. While one that it gave work asks the person, the row of the one that leads says «waiting» beside the violet dot, and
    nothing for the person; once the question is answered there, it goes on by itself, and its row is at rest after it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_lead_whole_page.py [--shots DIR]
"""
import asyncio                                                               # the backend and the browser on one loop
import json                                                                  # every value, printed
import tempfile                                                              # short names: there are sockets in them
import time                                                                  # a record that is on its way
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from ade import launcher                                                     # the host it is served on
from ade.api.access import new_code                                          # the window's one-time code
from tests.contract.test_lead_whole import App                               # the real backend, the CLI that leads
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.lead_page import LEAD, MENU, SIGN, allows, in_front, line, menu, named, press_sign
from tests.e2e.pair_rig import unfolded                                      # the list beside the session
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
READ = f"({LEAD} || {{ given: [] }}).given.some((one) => one.state === 'read' && one.order === 2)"
ROW = "((key) => !!document.querySelector(`#sessions .row[data-key=\"${key}\"] .lead-mark`))"
SAYS = "document.getElementById('marks').innerText"                          # a refusal would stand there

NOW = """((key) => { const row = document.querySelector(`#sessions .row[data-key="${key}"]`);
  return [row.querySelector('.words').textContent, row.querySelector('.dot').className]; })"""  # what its row says
TAKES = "(() => { const t = window.__ade.state().terminal; return t.alive && !t.card && t.session; })()"  # whose terminal


def asked_of(app: App, key: str) -> str:
    """The second thing that was asked there, once it stands in its CLI's record."""
    for _ in range(100):
        if len(asked := [text for kind, text in app.record(key) if kind == "asked"]) > 1:
            return asked[1]
        time.sleep(0.1)
    return ""


async def round_of(person, app: App) -> dict:
    """The person's two presses, in two windows."""
    page, seen = person.page, {}
    lead, other = await app.session("plan"), await app.session("wait")
    await allows(page)
    await in_front(page, lead)
    seen["before"] = (await until(page, SIGN, 20.0))["title"]
    before = app.record(lead)
    await press_sign(page)                                                   # W1
    await until(page, f"!!{LEAD}")
    # its terminal loads: the CLI draws nothing as it is shown again, and has not run for long (`model/pane.loader_max`)
    seen["told"] = await until(page, f"{SAID}.includes('it leads') && {SAID}", 20.0)
    await asyncio.sleep(1.0)
    seen["typed by the press"] = [list(app.typed), app.record(lead) == before]
    await person.type("the work done")                                       # the keys are there already
    await person.key("Enter")
    seen["sent"] = await asyncio.to_thread(asked_of, app, lead)
    await until(page, READ, 60.0)                                            # all of it by the sessions themselves
    seen["name"] = await page.eval(f"window.__ade.state().rows.find((r) => r.key === {json.dumps(other)}).name")
    await until(page, "!document.querySelector('.lead-ctl.asks')")
    seen["leads"], seen["row"] = (await page.eval(SIGN))["title"], await page.eval(f"{ROW}({json.dumps(lead)})")
    seen["menu"] = await menu(page)
    await person.shot("lead-21-whole")
    second = await person.chrome.new_page(await page.eval("location.href"), 1280, 800)  # W2
    assert await person.wait_ready(page=second)
    await person.front(second)
    seen["second"] = [(await until(second, SIGN))["title"], await menu(second)]
    await line(second, len(seen["second"][1]) - 1)
    for one in (second, page):
        await until(one, f"{LEAD} === null")
    seen["after"] = [[(await one.eval(SIGN))["title"], await one.eval(MENU)] for one in (second, page)]
    seen["said"] = [await one.eval(SAYS) for one in (second, page)]          # W3
    return seen


async def while_out(person, app: App) -> dict:
    """W4: an order that stops at a question."""
    page, seen = person.page, {}
    lead, other = await app.session("plan"), await app.session("wait")
    await allows(page)
    await unfolded(person)                                                   # its row is there to be read
    await in_front(page, lead)
    await until(page, SIGN, 20.0)
    await press_sign(page)
    await until(page, f"{SAID}.includes('it leads')", 20.0)
    await asyncio.sleep(1.0)
    await person.type("the work done with a question")
    await person.key("Enter")
    says = f"{NOW}({json.dumps(lead)})"
    await until(page, f"{NOW}({json.dumps(other)})[0].startsWith('needs')", 30.0)
    await asyncio.sleep(1.0)                                                 # its own turn is over by then
    seen["out"], seen["need you"] = await page.eval(says), await page.eval("window.__ade.state().need_you")
    await person.shot("lead-22-waits")
    await in_front(page, other)
    await until(page, f"{TAKES} === {json.dumps(other)}", 20.0)              # a key under its loader is never an answer
    await page.eval("(document.querySelector('#term textarea').focus(), 1)")
    await person.key("y")                                                    # answered where it was asked
    await until(page, READ, 60.0)
    await in_front(page, lead)
    seen["over"] = await until(page, f"!{says}[1].includes('alive') && {says}", 20.0)
    return seen


def run_app(tmp_path, request, scene) -> dict:
    """One scene in a window of its own over an app of its own; what it saw, printed before any is judged."""
    shots = request.config.getoption("--shots")
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"

    async def run(folder: Path) -> dict:
        async with App(folder) as app:
            access = app.backend.access
            code = new_code(access, app.backend.adapters.clock.monotonic())
            person = AutoPerson(f"http://{launcher.HOST}:{access.port}/{code}", evidence, tmp_path / "chrome-profile")
            try:
                await person.start()
                assert await person.wait_ready()
                return await scene(person, app)
            finally:
                await person.stop()
    with tempfile.TemporaryDirectory(prefix="hl", ignore_cleanup_errors=True) as folder:
        seen = asyncio.run(run(Path(folder)))
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    return seen


def test_the_one_that_leads_says_waiting_while_an_order_is_out(tmp_path, request):
    """W4."""
    seen = run_app(tmp_path, request, while_out)
    # Catches: a session that leads told as at rest, or as somebody who needs the person, while its order is out.
    assert seen["out"][0].startswith("waiting") and "waits" in seen["out"][1] and seen["need you"] == 1
    # Catches: a row that waits on once every answer was read.
    assert "waiting" not in seen["over"][0] and "waits" not in seen["over"][1]


def test_from_the_press_to_an_answer_read_in_two_windows(tmp_path, request):
    """W1 to W3, one run."""
    seen = run_app(tmp_path, request, round_of)
    offer = "Let this session lead the others"
    # Catches: a press that the backend does not take; words of the page for a state that the desk never pushes.
    assert (seen["before"], seen["leads"], seen["row"]) == (offer, "leads · nobody at work", True)
    # Catches: words that the press sends, that are not there, or keys that go elsewhere; a press that gives up while
    # the terminal still loads.
    assert seen["typed by the press"] == [[], True] and seen["told"] == "it leads: say what you want done, then ↵"
    assert seen["sent"] == f"You lead my other sessions now, `{named()} lead` says how. I want: the work done"
    lines = [f"{seen['name']} · answered", "Tell it again that it leads", "|", "(2 orders given)", "Stop leading"]
    assert seen["menu"] == lines
    # Catches: a window that does not hear of it, or one where the leading goes on after its end.
    assert seen["second"] == ["leads · nobody at work", lines] and seen["after"] == [[offer, None]] * 2
    assert not any("lead-" in one for one in seen["said"]), seen["said"]
