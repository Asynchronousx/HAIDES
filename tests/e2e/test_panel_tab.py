"""Tab while a panel is open (the person's remark: «tabbing out … i was in settings …
switch the panel to diff»), in headless Chrome on the fake app with the scene `waits`, from the list: in the settings
and the help panels Tab and Shift+Tab, pressed several times, keep the panel open, the focus in it, the Session tab
shown and send no command; with the focus in the list while a panel is open, Tab sends no `tab`; in New session Tab goes
from stop to stop and round, never out of it, and the field in the list of `in` keeps a Tab of its own. The history
panel's case is `test_history_panel.py`'s. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_tab.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # modifier bits
from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, settle                                 # every command sent; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WHERE = """(() => { const a = document.activeElement; if (!a) return null; if (a.closest('#term')) return 'terminal';
  if (a.closest('#sessions')) return 'list'; if (a.closest('#panel')) return 'panel'; return a.id || a.tagName; })()"""
PANEL = "(p => p.hidden ? null : document.getElementById('pane').dataset.panel || null)(document.getElementById('panel'))"
TAB = "window.__ade.state().view.tab"                                        # the tab the view shows
TAKE = "window.__sent.splice(0)"                                             # the commands sent since the last read
FOCUSED = "(a => a ? (a.dataset.row || a.className) : null)(document.activeElement)"  # which control holds the keys
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # as the reserved chord does


async def open_by_key(person, key: str, name: str) -> None:
    """A panel opened by its key from the list (`,` `?` `n`)."""
    await (await person.front()).key(key, text=key)                          # typed, as a person does
    await until(person.page, f"(p => p === {json.dumps(name)} && p)({PANEL})", 5.0)  # open
    await settle(0.4)                                                        # its reads answered


async def tabs(person, presses) -> dict:
    """Each press of `presses` (Tab or Shift+Tab), then where everything is."""
    page = person.page                                                       # page 1
    for modifiers in presses:                                                # in order
        await person.key("Tab", modifiers); await settle(0.25)              # one Tab
    await settle(0.4)                                                        # a push that would follow
    return {"panel": await page.eval(PANEL), "focus": await page.eval(WHERE), "tab": await page.eval(TAB),
            "sent": await page.eval(TAKE)}                                   # as found


async def in_panel(person, key: str, name: str) -> dict:
    """The panel `name` opened from the list; Tab three times, Shift+Tab twice; closed by Esc after."""
    await page_list(person)                                                  # the focus in the list
    await open_by_key(person, key, name)                                     # the panel
    await person.page.eval(TAKE)                                             # its reads apart
    found = await tabs(person, (0, 0, 0, SHIFT, SHIFT))                      # Tab, Tab, Tab, Shift+Tab, Shift+Tab
    await person.shot(f"panel-tab-{name}")
    await person.key("Escape"); await settle(0.3)                            # closed
    return found


async def page_list(person) -> None:
    """The focus in the list, as the reserved chord gives it."""
    await person.page.eval(TO_LIST)                                          # `ade:focus` list
    await until(person.page, f"(w => w === 'list' && w)({WHERE})", 5.0)      # there


async def list_while_open(person) -> dict:
    """The settings panel open, the focus put back in the list: Tab there sends no `tab`, the panel stays."""
    await page_list(person); await open_by_key(person, ",", "settings")      # the panel
    await page_list(person); await person.page.eval(TAKE)                    # the focus in the list
    found = await tabs(person, (0, 0))                                       # two Tabs
    await person.key("Escape"); await settle(0.3)                            # the panel closes (Esc in the list)
    return found


async def new_panel(person) -> dict:
    """New session: Tab from the prompt through every stop and round to it again, Shift+Tab the other way; the field of
    `in` keeps its Tab."""
    page, seen = person.page, {}                                             # the page; per case
    await page_list(person); await open_by_key(person, "n", "new")           # the panel, the prompt focused
    for name, modifiers in (("walk", 0), ("back", SHIFT)):                   # forth, then back
        seen[name] = []
        for _ in range(6):                                                   # as many as there are stops
            await person.key("Tab", modifiers); await settle(0.2)
            seen[name].append(await page.eval(FOCUSED))
    await page.eval(TAKE)
    await press_line(person, "in"); await settle(0.4)                        # its list, the keys in the field
    await person.key("Tab"); await settle(0.4)                               # the field's own: a row written in it
    seen["field"] = [await page.eval(FOCUSED), await page.eval("document.querySelector('#panel .other-folder').value !== ''"),
                     await page.eval(PANEL), await page.eval(TAB)]
    seen["sent"] = [name for name in await page.eval(TAKE) if name == "tab"]
    for _ in range(3):                                                       # the walk, the list, the panel
        await person.key("Escape"); await settle(0.2)
    return seen


async def checks(person, _app) -> dict:
    """Each panel in turn, from the list."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command from now on
    seen["settings"] = await in_panel(person, ",", "settings")
    seen["help"] = await in_panel(person, "?", "help")
    seen["list"] = await list_while_open(person)
    seen["new"] = await new_panel(person)
    return seen                                                              # for the assertions


def test_tab_never_leaves_an_open_panel_and_never_switches_the_tab(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (the remark): the second Tab in the settings running the key map's `tab` (the Diff tab,
    # the panel closed), or the first taking the focus out of the panel.
    assert seen["settings"] == {"panel": "settings", "focus": "panel", "tab": "session", "sent": []}
    assert seen["help"] == {"panel": "help", "focus": "panel", "tab": "session", "sent": []}
    # Catches: the key map's `tab` run from the list while a panel is open.
    assert seen["list"] == {"panel": "settings", "focus": "list", "tab": "session", "sent": []}
    # Catches: a stop that Tab passes or meets twice, one it goes out of the panel by, another way back.
    round_ = ["model", "act start", "resume-line", "in", "with", "first-prompt"]
    assert seen["new"]["walk"] == round_, seen["new"]
    assert seen["new"]["back"] == [*reversed(round_[:-1]), "first-prompt"], seen["new"]
    # Catches: a panel-wide rule that takes Tab from the field in the list of `in`.
    assert seen["new"]["field"] == ["other-folder", True, "new", "session"] and seen["new"]["sent"] == [], seen["new"]
