"""The Shell tab, third beside the Session and Diff tabs (the person: «a shell tab also alongside session-name Diff
Shell … so i can switch to an entire terminal tab without having to open it elsewhere; the one at the bottom stays»),
on the fake app in headless Chrome at 1440×900. Its shell's stand-in is the fake composition's `cat -v` in raw mode:
what reaches it comes back as text in its own widget. No session and no shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_tab.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.shell_page import TOGGLE, attached                            # the drawer's toggle; a row attached
from tests.e2e.shell_tab_page import (DRAWER_SCREEN, IN_LIST, IN_TAB_SHELL, SENT_ARGS, SHELL_TAB, SHOWN, TAB_RUNNING,
                                      TAB_SCREEN, TABS, TO_LIST, VIEW_TAB, box_of, click, has)  # the tab's helpers
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE, TWO = "00000002", "00000003"                                            # two running rows of the default fixture
LIVE, ASLEEP = "0000000d", "0000000f"                                        # the look's rows: running, not running
ALONE = ("(e => ({alone: document.getElementById('app').hasAttribute('data-alone'), tabs: getComputedStyle("
         "document.getElementById('tabs')).display, tab: (r => [Math.round(r.height), Math.round(r.width)])("
         "e.getBoundingClientRect()), pane: (r => [Math.round(r.height), Math.round(r.width)])("
         "document.getElementById('pane').getBoundingClientRect())}))(document.getElementById('shell-tab'))")


async def tab_checks(person, _app) -> dict:
    """E1–E6: the row attached; the tabs; «Shell» clicked and typed into; Session and back; the drawer under it; Tab
    in the list over another row; `f`."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the session, its terminal live
    seen["tabs"] = await until(page, f"{TABS}.length === 3 && {TABS}")       # E1: the three tabs
    await click(person, SHELL_TAB)                                           # E2: «Shell» clicked
    seen["shown"] = await until(page, f"{VIEW_TAB} === 'shell' && {TAB_RUNNING} && {SHOWN}", 15)  # its shell runs
    seen["focus"] = await until(page, IN_TAB_SHELL, 10)                      # the keys in its widget
    await person.type("abc")                                                 # typed
    seen["typed"] = bool(await until(page, has(TAB_SCREEN, "abc"), 10))      # echoed in the tab
    seen["drawer_before"] = await page.eval(f"{DRAWER_SCREEN}.includes('abc')")  # never in the drawer
    await person.shot("shell-tab-01-typed")
    await click(person, "#tab-row .tab-session")                             # E3: the Session tab
    await until(page, f"{VIEW_TAB} === 'session' && document.getElementById('shell-tab').hidden")
    await click(person, SHELL_TAB)                                           # and back
    seen["kept"] = bool(await until(page, f"{VIEW_TAB} === 'shell' && {has(TAB_SCREEN, 'abc')}", 10))
    await page.eval(TOGGLE)                                                  # E4: the drawer, under the tab
    await until(page, "window.__ade.state().shell.running && !!(document.activeElement && "
                      "document.activeElement.closest('#shell'))", 15)       # its own shell, the keys in it
    await person.type("xyz")                                                 # typed in the drawer
    seen["drawer"] = bool(await until(page, has(DRAWER_SCREEN, "xyz"), 10))  # there
    seen["apart"] = [await page.eval(f"{TAB_SCREEN}.includes('xyz')"), await page.eval(f"{DRAWER_SCREEN}.includes('abc')")]
    tab, drawer = await box_of(page, "#shell-tab"), await box_of(page, "#shell")  # one over the other
    seen["under"] = drawer[1] >= tab[1] + tab[3] - 1 and drawer[3] > 0       # the drawer under the tab's content
    await person.shot("shell-tab-02-drawer-under")
    await page.eval(TOGGLE)                                                  # the drawer hidden again
    await until(page, "document.getElementById('shell').hidden")
    seen["keys"] = await key_walk(person)                                    # E5
    seen["alone"] = await fold_walk(person)                                  # E6
    return seen                                                              # for the assertions


async def key_walk(person) -> dict:
    """E5: another row selected (none of its own in the tab), the keys in the list, Tab four times."""
    page = person.page                                                       # page 1
    await click_row(person, TWO)                                             # another session
    await until(page, f"window.__ade.state().view.selected === {TWO!r}")     # selected
    await page.eval("window.__ade.state().view.tab === 'session' || fetch('command', {method: 'POST', headers: "
                    "{'Content-Type': 'application/json'}, body: JSON.stringify({name: 'tab', args: {tab: 'session'}})})"
                    ".then(() => true)")                                     # back on the Session tab, by a script
    await until(page, f"{VIEW_TAB} === 'session'")                           # as pushed
    await page.eval(TO_LIST)                                                 # the keys in the list
    await until(page, IN_LIST)                                               # there
    tabs, running = [], []                                                   # after each Tab
    for want in ("diff", "shell", "session", "diff"):                        # the order the key walks
        await person.key("Tab")                                              # the key map's `tab`
        tabs.append(await until(page, f"{VIEW_TAB} === {want!r} && {VIEW_TAB}", 5))  # shown
        running.append(await page.eval(TAB_RUNNING))                         # no shell started by the key
    return {"tabs": tabs, "running": running, "words": await page.eval(
        "window.__ade.state().shell_tab && window.__ade.state().shell_tab.words")}


async def fold_walk(person) -> dict:
    """E6: the first row again on the Shell tab, the keys in the list, `f`: the session alone shows the tab alone."""
    page = person.page                                                       # page 1
    await click_row(person, ONE)                                             # the row with a tab shell
    await click(person, SHELL_TAB)                                           # its tab
    await until(page, f"{VIEW_TAB} === 'shell' && {TAB_RUNNING} && {has(TAB_SCREEN, 'abc')}", 10)
    await until(page, IN_TAB_SHELL)                                          # the press's own focus has come, late or not
    await page.eval(TO_LIST)                                                 # the keys in the list
    await until(page, IN_LIST)                                               # there
    await person.key("f")                                                    # fold: the session alone
    seen = await until(page, f"(a => a.alone && a)({ALONE})", 10)            # drawn alone
    await person.shot("shell-tab-03-alone")
    await person.key("q", CTRL)                                              # back to the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    return seen                                                              # what was drawn


def test_the_shell_tab_its_own_shell_kept_across_tabs_beside_the_drawer(tmp_path, request):
    """E1–E6 in one run of the scene `shell`."""
    seen = run_pair(tmp_path, request, ("shell",), tab_checks)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (E1): no third tab, or one with a count or another word.
    assert seen["tabs"] == ["made-up text 2", "Diff", "Shell"]
    # Catches (E2): a click that shows the tab and starts nothing, the keys left elsewhere, the tab's bytes in the drawer.
    assert seen["shown"] == "Shell" and seen["focus"] is True and seen["typed"] is True and seen["drawer_before"] is False
    # Catches (E3): the tab's shell lost or restarted by a visit to another tab.
    assert seen["kept"] is True
    # Catches (E4): the drawer and the tab showing one shell (each one's bytes in the other), or the drawer not under it.
    assert seen["drawer"] is True and seen["apart"] == [False, False] and seen["under"] is True
    # Catches (E5): the key skipping Shell, or starting a login shell each time it passes over it.
    assert seen["keys"] == {"tabs": ["diff", "shell", "session", "diff"], "running": [False, False, False, False],
                            "words": "no shell here: ↵ or a click starts one"}
    # Catches (E6): the session alone hiding the Shell tab, or drawing the line over it.
    alone = seen["alone"]                                                    # as drawn alone
    assert alone["alone"] is True and alone["tabs"] == "none" and alone["tab"] == alone["pane"]


async def enter_checks(person, _app) -> dict:
    """E8: ↵ in the list on the Shell tab, over a live row (the focus into the tab's shell) and over a row not
    running (the explicit open sent first, as on the Diff tab)."""
    page, seen = person.page, {}                                             # page 1; what was found
    await unfolded(person, LIVE)                                             # the manager, the running row clicked
    await until(page, f"(t => t.kind === 'attach' && t.alive && t.session === {LIVE!r} && !t.card)"
                      "(window.__ade.state().terminal)", 20)                 # live
    await click(person, SHELL_TAB)                                           # its Shell tab, its shell started
    await until(page, f"{TAB_RUNNING} && {IN_TAB_SHELL}", 15)                # drawn, the keys in it
    await page.eval(TO_LIST)                                                 # the keys in the list
    await until(page, IN_LIST)                                               # there
    await page.eval(SENT_ARGS)                                               # every command recorded from here
    await person.key("Enter")                                                # ↵: type in the session
    seen["live"] = {"focus": await until(page, IN_TAB_SHELL, 5),             # the tab's shell takes the keys
                    "sent": await page.eval("window.__sentArgs.slice()")}    # nothing sent: the row is live
    await page.eval(f"fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, body: "
                    f"JSON.stringify({{name: 'select', args: {{session: {ASLEEP!r}}}}})}})")  # the row not running
    await until(page, f"window.__ade.state().view.selected === {ASLEEP!r}")  # never picked: its Session tab
    await page.eval(TO_LIST); await until(page, IN_LIST)                     # the keys in the list
    for _ in range(2):                                                       # the `tab` key: Diff, then Shell
        await person.key("Tab")                                              # no shell started by the key
    await until(page, f"{VIEW_TAB} === 'shell'")                             # its Shell tab
    await page.eval(TO_LIST)                                                 # the keys in the list
    await until(page, IN_LIST)                                               # there
    await page.eval("(window.__sentArgs.length = 0, true)")                  # recorded from here
    await person.key("Enter")                                                # ↵: open it
    seen["asleep"] = await until(page, "window.__sentArgs.length > 0 && window.__sentArgs[0]", 5)  # the first sent
    return seen                                                              # for the assertions


def test_enter_in_the_list_on_the_shell_tab_types_in_its_shell_or_opens_the_session(tmp_path, request):
    """E8 on the scene `look` (a row not running) with the folders of `shell`."""
    seen = run_pair(tmp_path, request, ("look", "shell"), enter_checks)      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: ↵ on a live row sending the keys to the session's terminal hidden under the Shell tab.
    assert seen["live"] == {"focus": True, "sent": []}
    # Guards: a row not running is opened explicitly first, as on the Diff tab (it may restart the session).
    assert seen["asleep"] == ["select", {"session": "0000000f", "open": True}]
