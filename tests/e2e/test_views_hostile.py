"""Hostile files of each kind in the file pane's formatted views, on the fake app with the scenes `whole`, `file_pane` and
`views` in headless Chrome. Every address in them is one that this check listens on: whoever asks for anything there, by
any way a browser has, connects, and is counted. Nothing of a file may run in HAIDES' own page, load, or lead anywhere,
also when every spot of it is pressed.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_views_hostile.py [--shots DIR]
"""
import json                                                                  # every value, printed
import socket                                                                # the address that is listened on

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.test_line_ref import DRAWN                                    # the stand-in's screen
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.views_page import GUIDE, SCENES, formatted, in_frame, shown  # a view opened, a frame read
from tests.fakes.scenes.views import BAD_DRAWING, BAD_PAGE, BAD_TABLE, BAD_TREE, TREE  # the files

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LISTEN = "window.__told = []; window.addEventListener('message', (e) => window.__told.push(String(e.data))); window.__at = location.href"
HARM = "({ran: window.__ran === undefined ? null : window.__ran, told: window.__told, here: location.href === window.__at, proto: ({}).ran === undefined})"
OF_THE_FILE = """(() => { const all = [...document.querySelectorAll('#filepane .file-body *')].filter((e) => !e.closest('svg.icon'));
  return {tags: [...new Set(all.map((e) => e.tagName.toLowerCase()))].sort(), handlers: all.flatMap((e) => e.getAttributeNames()).filter((n) => n.startsWith('on')),
    frames: [...document.querySelectorAll('iframe')].map((f) => f.getAttribute('sandbox'))}; })()"""  # what the page itself holds
FRAME = """(() => { const all = [...document.querySelectorAll('*')]; return {words: document.body.innerText, tags: [...new Set(all.map((e) => e.tagName.toLowerCase()))],
  handlers: all.flatMap((e) => e.getAttributeNames()).filter((n) => n.startsWith('on')), origin: self.origin, links: [...document.links].length,
  ground: getComputedStyle(document.body).backgroundColor}; })()"""          # what the file's frame holds


async def everywhere(person) -> None:
    """A press on every spot of the pane's body, 30 px apart, then the keys that press what has the focus."""
    left, top, right, bottom = await person.page.eval("""(() => { const r = (document.querySelector('.page-frame') || document
      .querySelector('#filepane .file-body')).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()""")
    front = await person.front()                                             # the page in front
    for y in range(int(top) + 8, int(min(bottom, top + 420)), 30):           # its upper part, where the file's words are
        for x in range(int(left) + 12, int(right) - 6, 45):                  # from the left
            await front.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
            await front.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})
    for _ in range(6):                                                       # by keys too
        await person.key("Tab"); await person.key("Enter")                   # what the next stop does
    await settle(0.5)                                                        # its handlers ran


async def checks(person, _app) -> dict:
    """One file after the other: drawn, pressed everywhere, looked at again."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE); await until(page, DRAWN)                  # the guide selected, attached
    windows = lambda got: len([t for t in got["targetInfos"] if t["type"] == "page"])  # noqa: E731 how many there are
    before = windows(await page.send("Target.getTargets"))                   # this one, and the browser's empty one
    await formatted(page, "json", "html"); await page.eval(LISTEN)           # shown formatted; anything told is kept
    for path in (BAD_PAGE, BAD_DRAWING, BAD_TABLE, BAD_TREE):                # each kind
        await shown(person, path); await settle(1.0)                         # drawn, what it asks for asked
        held = await page.eval(OF_THE_FILE)                                  # in the page itself
        frame = await in_frame(person, FRAME) if path == BAD_PAGE else None  # in its own frame
        await person.shot(f"hostile-{path.rsplit('/', 1)[1].replace('.', '-')}")
        await everywhere(person)                                             # and pressed
        seen[path] = {"held": held, "frame": frame, "harm": await page.eval(HARM), "windows": windows(await page.send("Target.getTargets")) - before}
        await shown(person, TREE)                                            # the app goes on
    return seen                                                              # for the assertions


def test_nothing_of_a_hostile_file_runs_loads_or_leads_out(tmp_path, request, monkeypatch):
    """Every value read once, then judged; then how many asked at the address."""
    ear = socket.create_server(("127.0.0.1", 0), backlog=64); ear.setblocking(False)  # whoever connects is kept waiting there
    monkeypatch.setenv("ADE_TEST_ELSEWHERE", f"http://127.0.0.1:{ear.getsockname()[1]}")  # what the scene's files name
    tmp = tmp_path / "app-tmp"; tmp.mkdir()                                  # the app's own folder goes there
    with ear:                                                                # closed whatever happens
        seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)          # one run
        asked = 0                                                            # how many connected
        try:
            while True:                                                      # each one
                ear.accept()[0].close(); asked += 1                          # counted
        except BlockingIOError:                                              # nobody else
            pass                                                             # all of them
    print(f"asked: {asked}; seen: {json.dumps(seen, ensure_ascii=False)}")   # every value, before any is judged
    # Catches: a program, a handler or a `javascript:` address that runs; a request, a look-up, a frame, a form, a
    # window or a page that goes to an address of the file's; a file's text put in HAIDES' page as elements.
    assert asked == 0, "something of a file was asked for outside"           # by any way a browser has
    for path, found in seen.items():                                         # each kind
        assert found["harm"] == {"ran": None, "told": [], "here": True, "proto": True}, path  # nothing ran, nothing left
        assert found["windows"] == 0 and found["held"]["handlers"] == [], path  # no new window; nothing that waits to run
        assert not {"script", "object", "embed", "form", "link", "style", "video"} & set(found["held"]["tags"]), path
    assert seen[BAD_PAGE]["held"]["frames"] == [""] and "iframe" not in seen[BAD_TABLE]["held"]["tags"]  # nothing allowed
    frame = seen[BAD_PAGE]["frame"]                                          # the file's own
    assert "The words stay." in frame["words"] and frame["origin"] == "null" and frame["links"] == 0 and frame["handlers"] == []
    assert not {"script", "iframe", "object", "embed", "link", "base", "video", "audio"} & set(frame["tags"])  # a form sends nothing
    assert "img" in seen[BAD_DRAWING]["held"]["tags"] and "circle" not in seen[BAD_DRAWING]["held"]["tags"]  # an image alone
