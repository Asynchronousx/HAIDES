"""A session brought back by the name in its own window's bar, dragged onto the main window's list, in headless Chrome on
the fake app: the own window's page gives a drag, the main page is handed the browser's own drag with what it carries.
The drag from one real window onto the other was made on a display of its own, on Wayland and on X11.

- What the name carries is the session's key in the app's own kind, and no text; the press leaves the keys the session's.
- Over the list the list says so; let go there the session is back, once, still running and still listed; let go when it
  is back already, or over anything else, nothing is sent. A text and a file over the list are not taken.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_apart_name.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import ATTACHED, own_page                          # its page
from tests.e2e.groups_page import point                                      # a point on a row
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.row_drag_page import KEYS, sent, watch                        # the order as pushed; the commands sent
from tests.e2e.test_line_ref import GUIDE, IN_TERM                           # the guide's row; who has the keys
from tests.e2e.test_row_apart import OUT                                     # which are out, as pushed
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "file_pane", "apart")                                     # the rows, their input, a parent
KIND = "application/x-haides-session"                                        # the app's own
GIVEN = """(() => { const line = document.querySelector('.own-line'), data = new DataTransfer();
  line.dispatchEvent(new DragEvent('dragstart', {dataTransfer: data, bubbles: true, cancelable: true}));
  return { may: line.draggable, types: [...data.types], key: data.getData('%s') }; })()""" % KIND  # what it hands over
LIT = "document.getElementById('sessions').classList.contains('takes-back')"  # the list says so


async def over(page, kind: str, at: "tuple[float, float]", mime: str, data: str) -> None:
    """One event of the browser's own drag at a point, carrying `data`."""
    items = {"items": [{"mimeType": mime, "data": data}], "dragOperationsMask": 16 | 1}  # a move, or a copy
    await page.send("Input.dispatchDragEvent", {"type": kind, "x": at[0], "y": at[1], "data": items})


async def checks(person, app) -> dict:
    """The name given, then onto the list, beside it, and by what is no session."""
    main, seen = person.page, {}
    await unfolded(person, GUIDE)
    order = await main.eval(KEYS)
    own = await own_page(person, GUIDE)                                      # out
    seen["given"] = await own.eval(GIVEN)
    x, y = await own.eval("(b => [b.left + b.width / 2, b.top + b.height / 2])"
                          "(document.querySelector('.own-name').getBoundingClientRect())")
    for kind in ("mousePressed", "mouseReleased"):                           # a press alone on the name
        await own.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})
    seen["keys"] = await own.eval(IN_TERM)
    await person.front(main)
    await watch(main)
    at = await point(main, order[2])                                         # on some row
    for mime, data in (("text/plain", GUIDE), (KIND, GUIDE)):
        await over(main, "dragEnter", at, mime, data)
        await over(main, "dragOver", at, mime, data)
        seen[f"over {mime}"] = await main.eval(LIT)
        if mime == KIND:
            await person.shot("apart-name-over", page=main)
        await over(main, "dragOver", (900, 400), mime, data)                 # off the list, over the pane
        seen[f"off {mime}"] = await main.eval(LIT)
        await over(main, "drop", (900, 400), mime, data)
    await settle(0.3)
    seen["elsewhere"] = [c["name"] for c in await sent(main)]
    for _ in range(2):                                                       # the second: it is back already
        await over(main, "dragEnter", at, KIND, GUIDE)
        await over(main, "dragOver", at, KIND, GUIDE)
        await over(main, "drop", at, KIND, GUIDE)
        await until(main, f"!{OUT}.length && {ATTACHED}", 15.0)
    seen["sent"] = [[c["name"], c["args"]["session"]] for c in await sent(main)]
    seen["after"] = [await main.eval(LIT), await main.eval(KEYS) == order]
    await person.chrome.close_page(own)
    return seen


def test_a_name_let_go_over_the_list_brings_its_session_back(tmp_path, request):
    # Catches: a name that another program or the terminal could take; a text taken for a session; a session that leaves the
    # list by it; a list that stays lit.
    tmp = tmp_path / "app-tmp"
    tmp.mkdir()
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    assert seen["given"] == {"may": True, "types": [KIND], "key": GUIDE} and seen["keys"] is True
    assert [seen["over text/plain"], seen["off text/plain"]] == [False, False]
    assert [seen[f"over {KIND}"], seen[f"off {KIND}"]] == [True, False]
    assert seen["elsewhere"] == [] and seen["sent"] == [["back", GUIDE]] and seen["after"] == [False, True]
