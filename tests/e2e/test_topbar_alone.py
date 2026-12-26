"""The session alone at rest (the person: its controls «disappear and come back on mouse moving, kinda strange
behaviour, feel more like a bug»), in headless Chrome on the fake app with the scene `whole` at 1440×900, a stand-in
host window with every call (`topbar_page`). While the session is alone its help and its way back stand in the window's
top bar, drawn at rest: after three seconds with no pointer event they are visible, of their size and topmost at their
middle, and the document holds no corner layer (nor a fullscreen control: the window's key, F11). A press on help
opens the help panel (the layout is then the manager's and the group leaves the bar); after a
command from outside, its mark stands in the bar; at 680 px and at 360 px the group never meets the mark, the marks giving way
first (their words cut with an ellipsis) while each control keeps its 24 px box; last, a press on the way back brings
the manager back. No sheet hides a control with `visibility: hidden`. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topbar_alone.py [--shots DIR]
"""
import asyncio                                                               # the rest
import json                                                                  # every value, printed
import re                                                                    # the sheets' rules
from pathlib import Path                                                     # the sheets

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import allows                                       # the sign that Settings allows
from tests.e2e.mark_page import marked                                        # the mark over a session
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide, window                         # the guide attached; the app and page
from tests.e2e.sign_sizes import BAR, LEAD_BOX                               # how large a sign is, by its place; the lead's box
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import alone, bar, host, with_host                # the stand-in; the bar as drawn

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WEB = Path(__file__).resolve().parents[2] / "ade" / "web"                    # the page's sheets
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys go to the session
HELP_OPEN = "(p => !p.hidden && document.getElementById('pane').dataset.panel === 'help')(document.getElementById('panel'))"
CONTROL = re.compile(r"\.ctl|-ctl\b|#controls|#topbar|\.tb-|corner")         # a selector that names a control


def by_label(seen: dict, words: str) -> dict:
    """The bar's control whose name is `words`."""
    found = [c for c in seen["controls"] if c["label"] == words]             # by its accessible name
    assert found, (words, [c["label"] for c in seen["controls"]])            # it is there
    return found[0]                                                          # the one


def wide(control: dict) -> int:
    """How wide a control's box is: the leading session's is 24 px at least, its sign (20 px at 12) inside it."""
    return LEAD_BOX if "lead-ctl" in control["cls"] else 24                  # every other one is a square


async def press(person, control: dict) -> None:
    """A real press and release at the middle of a control's box."""
    x, y = control["box"][0] + control["box"][2] / 2, control["box"][1] + control["box"][3] / 2  # its middle
    await (await person.front()).mouse(x, y)                                 # pressed and released


async def checks(person) -> dict:
    """The session alone at rest; fullscreen, help, the keys switch's mark, the way back last."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_host(page, "all")                                             # every call of the host window
    await page.viewport(1440, 900)                                           # the drawn window's size
    await allows(page)                                                       # its sign is one of the bar's
    await attach_guide(page)                                                 # the guide's terminal
    await alone(page)                                                        # the session alone
    await page.eval("(window.__ade.focus(), 1)")                             # the keys in the terminal, no pointer
    await until(page, IN_TERM)                                               # there
    await asyncio.sleep(3.0)                                                 # three seconds, no pointer event
    seen["rest"] = await bar(page)                                           # drawn at rest
    await person.shot("topbar-alone-01-rest")
    await press(person, by_label(seen["rest"], "Help: what each part does"))  # help
    seen["help"] = await until(page, HELP_OPEN, 5.0)                         # the panel open
    seen["help_bar"] = await bar(page)                                       # the manager's bar: no group
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('app').hasAttribute('data-alone')")  # alone again
    await marked(page)                                                       # a command from outside
    await until(page, "document.getElementById('marks').childElementCount > 0")  # the mark drawn
    seen["marks"] = await bar(page)                                          # in the bar
    seen["marks_text"] = await page.eval("document.getElementById('marks').innerText.replace(/\\s+/g, ' ')")  # its words
    await person.shot("topbar-alone-02-marks")
    for width in (680, 360):                                                 # narrow windows
        await page.viewport(width, 800); await asyncio.sleep(0.4)            # drawn
        await marked(page)                                                   # the new size was pushed
        seen[f"narrow{width}"] = await bar(page)                             # the group beside the mark
        await person.shot(f"topbar-alone-03-{width}")
    await page.viewport(1440, 900); await asyncio.sleep(0.4)                 # back
    back = await bar(page)                                                   # where the way back is now
    await press(person, by_label(back, "Back"))                              # LAST: the way back
    seen["back"] = await until(page, "(v => v.wings.length > 0 && !document.getElementById('app')"
                                     ".hasAttribute('data-alone') && v)(window.__ade.state().view)", 5.0)
    seen["back_bar"] = await bar(page)                                       # the manager's bar
    seen["errors"] = (await host(page))["errors"]                            # nothing thrown
    return seen                                                              # for the assertions


def hidden_rules() -> list:
    """Every rule of the page's sheets that sets `visibility: hidden` and names a control in its selector."""
    out = []                                                                 # (sheet, selector)
    for sheet in sorted(WEB.glob("*.css")):                                  # each sheet of the page
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.DOTALL)  # no comments
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):     # each plain rule
            if re.search(r"visibility\s*:\s*hidden", body) and CONTROL.search(selector):  # hides a control
                out.append((sheet.name, " ".join(selector.split())))         # named
    return out                                                               # empty: none


def test_the_session_alone_shows_help_and_the_way_back_in_the_bar_at_rest(tmp_path):
    """One run, every value read, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden as it starts
            return await checks(person)
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rest = seen["rest"]                                                      # at rest
    labels = [c["label"] for c in rest["controls"]]                          # the bar's group, in order
    # Catches: the corner's controls kept hidden at rest, or a layer floating over the terminal.
    assert rest["alone"] is True and rest["corner"] is False                 # no corner layer
    assert labels == ["Let this session lead the others", "Help: what each part does", "Back", "Settings", "CLIs and accounts (c)"], labels
    for c in rest["controls"]:                                               # each one drawn at rest
        assert c["seen"] and c["top"] and c["inside"] and c["box"][2:] == [wide(c), 24], c
    assert by_label(rest, "Back")["on"] is True                              # lit, as the fold that brings back
    # Catches: help that no longer opens its panel, or a group left in the bar over a panel.
    assert seen["help"] is True and seen["help_bar"]["alone"] is False
    assert [c["label"] for c in seen["help_bar"]["controls"]] == ["Settings", "CLIs and accounts (c)"]  # in every layout
    # Catches: the keys switch's mark folded away while someone may type remotely.
    assert seen["marks"]["marks_in_bar"] is True and seen["marks"]["marks"] is not None
    assert seen["marks_text"].startswith("outside select")
    # Catches: a group that runs over the mark in a narrow window, or a control squeezed instead of the marks.
    for width in (680, 360):                                                 # each narrow window
        n = seen[f"narrow{width}"]                                           # as drawn
        assert n["alone"] and n["marks_in_bar"] and n["right"][0] >= n["mark"][0] + n["mark"][2], (width, n["right"], n["mark"])
        assert all(c["box"][2:] == [wide(c), 24] for c in n["controls"]), (width, n["controls"])
    assert seen["narrow360"]["marks_cut"] is True                            # the words give way, one by one
    # Catches: a way back that no longer brings the manager back, or the group left in the manager's bar.
    assert seen["back"] and seen["back_bar"]["alone"] is False and seen["back_bar"]["marks_in_bar"] is False
    assert seen["errors"] == []                                              # nothing thrown or logged


def test_no_sheet_hides_a_control_with_visibility():
    """Read from the sheets: no rule sets `visibility: hidden` on a control (nothing is hidden at rest)."""
    # Catches: a control drawn invisible at rest again (a press at its place would be lost to what is under it).
    assert hidden_rules() == []
