"""The marks of `#marks` in headless Chrome: the notice of an outside command posted to the control endpoint appears with its
caller and goes at the person's next press; silent, the region takes no room in the line over the session (a
mark stands in that one line, centred, with no line of its own: the line's runs under it). It starts no
session. In a narrow pane the notice is cut with `…` and no tab is written over.

The backend is served in process over the fakes, with a clock that stands still;
its control route is the real application's (`build_app` carries it).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_marks.py [--shots DIR]
"""
import asyncio                                                               # the browser and the server
from pathlib import Path                                                     # the evidence

import aiohttp                                                               # the caller's one request
import pytest                                                                # the `browser` marker

from aiohttp.test_utils import TestServer                                    # aiohttp's own in-process server
from ade import launcher                                                     # the real composition
from ade.api.access import new_code                                          # the window's one-time code
from tests.e2e.cdp import CTRL                                               # a modifier
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.app import fake_adapters                                    # the fakes

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOME, ROW = Path("/home/user"), "00000002"                                   # the fixtures' made-up home; a running row
MARKS = ("(() => { const m = document.getElementById('marks'); const r = m.getBoundingClientRect(); "
         "const t = document.getElementById('tabs').getBoundingClientRect(); const c = getComputedStyle(m); "
         "return {shown: c.display !== 'none', text: m.innerText.replace(/\\s+/g, ' ').trim(), y: r.top - t.top, "
         "h: r.height, tabs: t.height, bottom: c.borderBottomWidth, boxes: [...m.querySelectorAll('.mark-box')]"
         ".map((b) => [b.textContent, getComputedStyle(b).backgroundColor, getComputedStyle(b).color])}; })()")
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it
LINE = """(() => { const box = (e) => e.getBoundingClientRect(), of = (id) => box(document.getElementById(id));
  const at = (e) => ({from: box(e).left, to: box(e).right, wide: box(e).width, cut: e.scrollWidth > e.clientWidth});
  const mark = document.querySelector('#marks .mark-outside'), gone = (n) => { const e = mark.querySelector(n);
    return {cut: box(e.firstElementChild).top > box(e).top + 4}; };
  return {tabs: [...document.querySelectorAll('.tab:not([hidden]) .tab-text')].map(at), mark: at(mark),
    parts: [...['.mark-word', '.mark-what', '.mark-from'].map(gone), at(mark.querySelector('.mark-caller'))],
    text: mark.textContent, hint: mark.title, controls: at(document.getElementById('controls')), end: of('tabs').right,
    char: mark.querySelector('.mark-from > *').getBoundingClientRect().width / 4,
    free: box(document.querySelector('#tabs > .spacer')).width, pane: of('pane').width}; })()"""  # part by part


async def served(root: Path):
    """The backend over the fakes, started as `launcher.start` starts it (no poll on the clock), served on a free
    loopback port with its control route; (backend, server)."""
    backend = launcher.build(fake_adapters(root, home=HOME))                 # the real wiring, a clock that stands still
    server = TestServer(backend.app, host="127.0.0.1")                       # a free port
    await server.start_server()                                              # serving
    backend.access.port = server.port                                        # the Host check can pass
    backend.settings.load()                                                  # the palette's variables
    backend.hub.restore(start="session_alone")                               # the home view
    await backend.sessions.poll_once()                                       # the fixture's three rows
    return backend, server                                                   # ready for a window


async def post(backend, command: str, args: dict, caller: "str | None") -> dict:
    """One outside command, as `ade` sends it."""
    async with aiohttp.ClientSession() as http:                              # a client of its own
        response = await http.post(f"http://127.0.0.1:{backend.access.port}/control", json={
            "command": command, "args": args, "caller": caller},
            headers={"Authorization": f"Bearer {backend.access.token}"})     # the control token
        return await response.json()                                         # the table's answer


async def marks_checks(person, backend) -> dict:
    """Silent; a caller's command and the person's press; what was seen."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.send("Emulation.setTimezoneOverride", {"timezoneId": "UTC"})  # `hh:mm` as this test writes it
    seen["roles"] = {r: await page.eval(f"{ROLE}({r!r})") for r in ("ground", "orange", "yellow", "purple")}
    seen["silent"] = await page.eval(MARKS)                                  # nothing to say yet
    seen["by_script"] = await post(backend, "tab", {"tab": "session"}, None)  # a script's command
    seen["notice"] = await until(page, f"(() => {{ const m = {MARKS}; return m.text && m; }})()")
    await post(backend, "state", {}, "00000000-0000-4000-8000-000000000002")  # a listed session's read
    seen["session"] = await until(page, f"(() => {{ const m = {MARKS}; return m.text.includes('made-up') && m; }})()")
    await person.shot("marks-01-outside")
    await person.key("x")                                                    # the person presses a key
    seen["pressed"] = await until(page, f"(() => {{ const m = {MARKS}; return !m.shown && m; }})()")
    await person.shot("marks-02-after-a-press")
    return seen                                                              # for the assertions


def run(tmp_path, request, checks) -> "tuple[dict, Path]":
    """The backend served, Chrome on its page, `checks(person, backend)`: what it saw, and where its screenshots are.
    Both end after."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        backend, server = await served(tmp_path / "app")                     # in process
        code = new_code(backend.access, backend.adapters.clock.monotonic())  # the window's address
        person = AutoPerson(f"http://127.0.0.1:{server.port}/{code}", evidence, tmp_path / "chrome-profile")
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, backend)                             # the checks
        finally:
            await person.stop()                                              # Chrome ends
            await server.close()                                             # the server ends
    return asyncio.run(body()), evidence                                     # one run


def test_marks_appear_and_end(tmp_path, request):
    # Catches: an outside command with no notice or with the wrong caller, a notice that survives the person's press,
    # and a silent region that still takes room in the tab row.
    seen, evidence = run(tmp_path, request, marks_checks)                    # one run
    roles = seen["roles"]                                                    # the palette's colours
    assert seen["silent"]["shown"] is False and seen["silent"]["text"] == ""  # no room, no words
    assert seen["by_script"]["ok"] is True                                   # the caller's command ran
    assert seen["notice"]["text"] == "outside tab from a script"             # what, and who
    assert seen["notice"]["boxes"] == [["tab", roles["yellow"], roles["ground"]]]  # a warning's box
    assert seen["session"]["text"] == "outside state from made-up text 2"    # a session, by its name
    assert seen["pressed"]["text"] == ""                                     # the press took the notice away
    assert len(list(evidence.glob("*-marks-*.png"))) == 2                    # a screenshot of each


async def narrow_checks(person, backend) -> dict:
    """The notice beside the tabs of a session: with all its room, then in a pane that is narrower by half the notice,
    by half the session's name more, by all of both and what the line's smaller words give back there."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the list
    await until(page, "!document.getElementById('bar').hidden")              # drawn: a row can be pressed
    await click_row(person, ROW)                                             # a session: its tabs
    await until(page, "document.querySelectorAll('#tab-row .tab').length === 3")  # its name, Diff, Shell
    await post(backend, "state", {}, None)                                   # a script's command: the notice
    await until(page, "!!document.querySelector('#marks .mark-outside')")    # drawn
    whole = await page.eval(LINE)                                            # what each part takes by itself
    seen, mark, name = {"whole": whole}, whole["mark"]["wide"], whole["tabs"][0]["wide"]
    for case, less in (("notice", mark / 2), ("name", mark - 9 * whole["char"] + name / 2), ("least", mark + name + 20)):
        width = whole["pane"] - whole["free"] - less                         # so much is missing in the line
        await page.eval(f"document.getElementById('pane').style.maxWidth = '{width}px'")  # as its neighbours leave it
        await asyncio.sleep(0.3)                                             # laid out
        seen[case] = await page.eval(LINE)
        await person.shot(f"marks-line-{case}")
    return seen


def test_a_notice_gives_way_and_no_tab_is_written_over(tmp_path, request):
    # Catches: «outside … from a script» written over Diff and Shell in a narrow pane, the session's name gone.
    seen, _evidence = run(tmp_path, request, narrow_checks)                  # one run
    print(f"seen: {seen}")                                                   # every value, before any is judged
    for case, line in seen.items():                                          # at every width
        parts = [*line["tabs"], line["mark"], line["controls"]]              # from the left
        assert all(one["to"] <= two["from"] for one, two in zip(parts, parts[1:])), (case, line)  # none over another
        assert not any(tab["cut"] for tab in line["tabs"][1:]), (case, line)  # Diff and Shell are whole
        assert line["controls"]["to"] <= line["end"], (case, line)           # the last control is in the line
        assert line["text"] == "outside state from a script" and line["hint"].startswith("state from a script at ")
    assert [any(one["cut"] for one in line["parts"]) for line in seen.values()] == [False, True, True, True]  # first
    assert [line["tabs"][0]["cut"] for line in seen.values()] == [False, False, True, True]  # then the name
    # Catches: «outside [state] …», who did it cut away while the words that say less stand.
    cuts = [[one["cut"] for one in line["parts"]] for line in seen.values()]  # the word, what, who
    assert all(one == sorted(one, reverse=True) for one in cuts), cuts       # each only after those before it
    assert [cut[-1] for cut in cuts] == [False, False, False, True] and not cuts[0][0], cuts  # who did it, the last
    assert seen["name"]["mark"]["wide"] > 9 * seen["name"]["char"] - 0.5     # for who did it
