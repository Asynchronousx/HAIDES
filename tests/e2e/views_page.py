"""What the checks of the formatted views share (`test_views*.py`): a file opened and drawn by its own drawer, what a frame
holds (asked of the browser, since the page itself may not look into it), what the fake app would have opened."""
from __future__ import annotations

import asyncio                                                               # bounded waits

from tests.e2e.cdp import Target                                             # a page or a frame of the browser
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.test_window import until                                      # a page condition

SCENES = ("whole", "file_pane", "views")                                     # the guide, its files, those of each view
GUIDE = "0000000d"                                                           # the guide's row
SAID = "document.querySelector('#filepane .file-body').textContent"          # what the pane says
VIEWS = {"svg": ".drawing", "csv": ".sheet td", "json": ".branch-line", "html": ".page-frame", "ipynb": ".md"}  # its mark


async def shown(person, path: str, view: str = "") -> None:
    """`path` open in the pane and drawn: in its formatted view, or as `view` marks it."""
    mark = view or VIEWS[path.rsplit(".", 1)[1]]                             # what its drawer makes
    await person.page.eval("[...document.querySelectorAll('#filepane .file-body > *')].forEach((e) => { e.wasThere = true; })")
    await command(person.page, "open-file", {"path": path})                  # as a click in Files opens it
    await until(person.page, f"document.querySelector('#filepane .path').textContent === '{path}' && [...document"
                             f".querySelectorAll('#filepane .file-body > *')].some((e) => !e.wasThere && (e.matches('{mark}') || "
                             f"e.querySelector('{mark}')))")                 # the answer drawn


async def formatted(page, *kinds: str) -> None:
    """These kinds shown formatted, as the switch leaves them."""
    for kind in kinds:                                                       # each its own setting
        assert (await command(page, "file-view", {"kind": kind, "value": "formatted"}))["ok"], kind


def _last(tree: dict) -> dict:
    """The innermost frame of a frame tree."""
    while tree.get("childFrames"):                                           # one frame in the other
        tree = tree["childFrames"][-1]                                       # the last one made
    return tree["frame"]                                                     # with nothing in it that is drawn there


async def _asked(target: Target, expression: str) -> dict:
    """What the innermost frame drawn by `target`'s process answers, `{}` when it is not the file's: not a frame of a
    text, or our own that only holds the file's."""
    frame = _last((await target.send("Page.getFrameTree"))["frameTree"])     # as the browser has them
    if not frame["url"].startswith("about:srcdoc"):                          # HAIDES' page itself
        return {}                                                            # not the file's
    world = await target.send("Page.createIsolatedWorld", {"frameId": frame["id"]})  # beside the page's own world
    got = await target.send("Runtime.evaluate", {
        "expression": f"document.querySelector('iframe') || !document.body.childNodes.length ? null : ({expression})", "returnByValue": True,
        "contextId": world["executionContextId"]})                           # by the browser: nothing of the frame runs
    return got.get("result", {})                                             # the value


async def in_frame(person, expression: str) -> object:
    """`expression` worked out in the frame that holds the file. The browser draws a frame with no origin in a process of its
    own, so it is looked for among those too."""
    chrome = person.chrome                                                   # the browser
    for _ in range(50):                                                      # until it is there
        async with chrome.http.get(f"{chrome.base}/json/list") as response:  # every page, every frame with its own process
            listed = [t["webSocketDebuggerUrl"] for t in await response.json() if t["type"] == "iframe"]
        for address in [person.page.ws_url, *listed]:                        # each
            target = Target(chrome.http, address, "a frame")                 # a client of its own
            try:
                await target.connect()                                       # opened
                got = await _asked(target, expression)                       # the file's, or not
                if got.get("value") is not None:                             # found
                    return got["value"]                                      # as the browser has it
            except (RuntimeError, ConnectionError, OSError):                 # it was just replaced
                pass                                                         # looked for again
            finally:
                await target.close_socket()                                  # nobody listens on
        await asyncio.sleep(0.1)                                             # not yet
    raise AssertionError("no frame holds the file")                          # none was made


async def told(app, mark: str, seconds: float = 1.0) -> "list[str]":
    """The lines that begin with `mark` and that the fake app printed within `seconds`, without it."""
    loop, out = asyncio.get_running_loop(), []                               # the clock; what was printed
    end = loop.time() + seconds                                              # the bound
    while (left := end - loop.time()) > 0:                                   # until then
        try:
            line = (await asyncio.wait_for(app.stdout.readline(), left)).decode().rstrip("\n")  # one line
        except asyncio.TimeoutError:                                         # nothing more in time
            break                                                            # done
        if line.startswith(mark):                                            # one of those asked about
            out.append(line.removeprefix(mark))                              # kept
    return out                                                               # in order
