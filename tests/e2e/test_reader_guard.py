"""The guard of what a screen reader is given: whatever takes a press or a key on the page has a role and a name in the
browser's own tree, on every surface, in headless Chrome on the fake app (scenes `whole`, `file_pane`, `account` and
`shell`, and a session of another coding CLI from `tests/fakes/clis/described.py`; one start of the page for all).

What takes a press is found, not listed: an element drawn with a hand, a grabbing hand or a dragged edge's pointer, one
that Tab can reach (what scrolls and holds no other stop is one, by the browser's own rule), a field, and one that
listens to a press itself (a stand-in put before the page's scripts keeps which do). An element that holds others which
listen (a list and its rows) is judged by those. A new control with no role or no name fails here, named with its
surface, whoever adds it; so does one drawn for a press whose role is none that is pressed (a group, say), unless a part
of it has one. Three are left out by name: the thumbs of the scrolled regions, the pointer's alone (`js/scroll_bars`: a
reader scrolls by reading), a file's numbers but the one Tab reaches (`js/line_ref`: thousands of lines, each
written when the keys or the pointer reach it), and the start card's pixels (`js/start_mark`: decoration, a press opens
nothing), these only as long as they are hidden from a reader.

Each surface is opened and left by keys where a key does it, and where the keys are after it is read: the list they came
from, or the session after Settings and New session, whose own close gives it the keys (`js/panel_settings`,
`js/panel_new`).
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_reader_guard.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # a chord's modifiers
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pages_menu import open_pages                                  # the pages' menu
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import given                                      # elements as a reader is given them
from tests.e2e.sessions_menu_page import press as right_press                # a right press on an element
from tests.e2e.settings_page import click, into_view, unfold                 # a real press; a fold opened
from tests.e2e.switcher_page import chord                                    # Ctrl+Tab, as the page hears it
from tests.e2e.test_bar_read import click as press_icon                      # a press on an icon that is a drawing
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.described import KEY as OTHERS                         # the session of another CLI
from tests.fakes.scenes.file_pane import DOC                                 # a Markdown file with every kind of block

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the guide's row
AWAY = "window.__ade.state().rows.find((r) => r.kind === 'interactive').key"  # the one open in another terminal
LISTENS = """(() => { const kinds = ['click', 'dblclick', 'mousedown', 'pointerdown'], proto = EventTarget.prototype;
  const had = window.__listens = new Set(), add = proto.addEventListener;
  proto.addEventListener = function (kind, ...rest) {
    if (this instanceof Element && kinds.includes(kind)) had.add(this);
    return add.call(this, kind, ...rest); }; })()"""                         # which elements listen to a press
# What takes a press or a key now: see above. The terminal's own inside is the widget's, but for its field.
TAKES = """(() => { const shown = (e) => e.checkVisibility({visibilityProperty: true}) && e.getClientRects().length > 0;
  const hand = (e) => !!e && /pointer|resize|grab/.test(getComputedStyle(e).cursor);
  const had = [...window.__listens].filter((e) => e.isConnected && shown(e)), inner = (e, of) =>
    of.some((other) => other !== e && e.contains(other));
  const more = (e, side) => /auto|scroll/.test(getComputedStyle(e)[side ? 'overflowX' : 'overflowY'])
    && (side ? e.scrollWidth > e.clientWidth : e.scrollHeight > e.clientHeight);
  const stop = (e) => (more(e, 0) || more(e, 1))
    && ![...e.querySelectorAll('*')].some((x) => x.tabIndex >= 0 && shown(x));
  const own = (e) => e.matches('input, textarea, button, select, a[href]') || e.tabIndex >= 0 || stop(e)
    || (hand(e) && !hand(e.parentElement) && (had.includes(e) || !inner(e, had)));
  const all = [...document.querySelectorAll('body *')].filter((e) => (!e.closest('.xterm') || e.matches('textarea'))
    && !e.closest('#launch, .scroll-bars, .start-stage[aria-hidden="true"]') && !e.matches('.gutter[data-line]:not([tabindex])')
    && shown(e) && (own(e) || had.includes(e)));
  return window.__takes = all.filter((e) => own(e) || !inner(e, all)); })()"""
LOOSE = """window.__takes.map((e) => { const may = ['button', 'link', 'option', 'row', 'tab', 'menuitem', 'radio',
    'switch', 'checkbox', 'treeitem', 'separator'].map((role) => `[role=${role}]`).join(', ') + ', input, textarea';
  const hand = /pointer|resize|grab/.test(getComputedStyle(e).cursor), parts = [e, ...e.querySelectorAll(may)];
  return hand && !parts.some((part) => part.matches(may) && part.checkVisibility()); })"""  # no reader can press it
WHICH = """window.__takes.map((e) => [e.tagName.toLowerCase(), e.id, e.getAttribute('class'),
  e.textContent.trim().slice(0, 30)].filter(Boolean).join(' '))"""           # each of them, to a person
DRAWN = {  # each surface → what is drawn on it, and not before it is open
    "start card": ".start-act", "list": "#tabs .tab-pages", "edit mode": ".row-move", "a name changed": ".rename-field",
    "filter": ".filter-close", "switcher": ".switch-entry", "a session's menu": ".popup-line",
    "a file's menu": ".popup-line", "the pages": ".popup-menu.pages .popup-line", "worktrees": ".wt-name", "history": ".history-row", "new session": ".choice-fold", "its model": ".choice-inner .choice-btn", "its folder": ".folder-names .folder-name.on",
    "settings": ".settings-box-more .settings-import", "help": ".help-about", "about": ".about-link", "diff": "#diff-tab .diff-head",
    "file": "#filepane .gutter[tabindex='0']", "formatted file": "#filepane .md-block", "subagent": ".agent-view",
    "shell tab": "#shell-tab .xterm", "shells": ".shell-end", "notice": ".notice-line", "card": ".pane-card-control",
    "session alone": ".tb-back", "account's menu": ".tb-menu-line", "another CLI's card": ".pane-card-title",
    "another CLI's session": f"#sessions .row.selected[data-key='{OTHERS}']:not(.still)",
    "another CLI's menu": ".popup-line"}
SEEN = "[...document.querySelectorAll(%s)].some((e) => e.checkVisibility({visibilityProperty: true}))"  # drawn now
WHERE = """(e => !e ? '' : e.id === 'sessions' ? 'list' : e.closest('#term') ? 'session'
  : [e.tagName, e.id, e.className].join(' '))(document.activeElement)"""     # where the keys are
LINE = """(async () => { const m = await import('./js/notice.js'), s = window.__ade.state();
  const row = s.rows.find((r) => r.key !== s.view.selected); m.render(s, [{number: 999, key: row.key, kind: 'needs'}]);
  return document.querySelectorAll('#notice .notice-line').length; })()"""   # the line at the top, for another row


class Surfaces:
    """The page's surfaces, opened one after the other; what was wrong on each, and where the keys were after it."""

    def __init__(self, person):
        """`person`: the driver of the page."""
        self.person, self.page = person, person.page                         # page 1
        self.wrong, self.keys, self.count = {}, {}, {}                       # by surface

    async def seen(self, name: str) -> None:
        """Wait until the surface `name` is drawn, then judge whatever stands on the page."""
        await until(self.page, SEEN % json.dumps(DRAWN[name]), 15); await settle(0.35)  # there, its lists filled
        nodes = await given(self.page, TAKES)                                # each as a reader is given it
        which = await self.page.eval(WHICH)                                  # each to a person
        self.count[name] = len(nodes)                                        # how many were judged
        loose = await self.page.eval(LOOSE)                                  # a role, but none that is pressed
        bare = [n["role"] in (None, "generic", "none") or not n.get("name") or no_press
                for n, no_press in zip(nodes, loose, strict=True)]           # no role, no name, or nothing to press
        bad = [w for w, is_bare in zip(which, bare, strict=True) if is_bare]  # to a person
        self.wrong.update({name: bad} if bad else {})                        # only where there is one

    async def left(self, name: str, *keys: str) -> None:
        """Leave the surface `name` by `keys`, and read where the keys go then."""
        for key in keys:                                                     # Esc, or its own way out
            await self.person.key(key); await settle(0.15)                   # one at a time
        self.keys[name] = await self.page.eval(WHERE)                        # the list, the session, or elsewhere

    async def pressed(self, name: str) -> None:
        """A real press in the middle of what is drawn on the surface `name`."""
        await click(self.person, DRAWN[name])                                # its first one


async def list_and_modes(s: Surfaces) -> None:
    """The start card, the list, its edit mode and a name being changed, the filter, the switcher, the menus."""
    await s.seen("start card"); await unfolded(s.person, GUIDE); await s.seen("list")  # no session, then the guide's
    await to_list(s.page); await s.person.key("m"); await s.seen("edit mode")  # each row's controls
    await s.person.key("Enter"); await s.seen("a name changed"); await s.left("edit mode", "Escape", "Escape")
    await s.person.key("/"); await settle(); await s.person.type("s")        # its folders, its results
    await s.seen("filter"); await s.left("filter", "Escape", "Escape")       # the word, then the line
    await chord(s.page); await s.seen("switcher"); await s.left("switcher", "Escape")  # the box
    await right_press(s.person, f'#sessions .row[data-key="{GUIDE}"]'); await s.seen("a session's menu")
    await s.left("a session's menu", "Escape")                               # as every menu
    await open_pages(s.person); await s.seen("the pages"); await s.left("the pages", "Escape")  # the pages' menu
    await right_press(s.person, "#files .tree-line:last-child"); await s.seen("a file's menu")  # a file's
    await s.left("a file's menu", "Escape"); await command(s.page, "toggle-branch"); await settle()  # its name hidden:
    await press_icon(s.page, "#files .branch-icon"); await s.seen("worktrees")  # the list has the line that shows it
    await s.left("worktrees", "Escape"); await command(s.page, "toggle-branch")  # shown again


async def panels(s: Surfaces) -> None:
    """The four panels a key opens, and About from Help."""
    await command(s.page, "hide", {"session": await s.page.eval(AWAY)}); await settle(0.4)  # one to find there
    await s.person.key("h"); await s.seen("history"); await s.left("history", "Escape")  # its row, its two controls
    await s.person.key("h"); await s.seen("history"); await s.person.key("Enter")  # put back, by keys too
    await settle(0.5); await s.person.key("Escape")                          # what is put back comes in front
    await command(s.page, "select", {"session": GUIDE, "now": True}); await to_list(s.page)  # the guide again
    await s.person.key("n"); await until(s.page, SEEN % "'.choice-fold'")
    await s.seen("new session"); await click(s.person, ".choice-fold[data-row=model]"); await settle(0.4)  # its boxes
    await s.seen("its model"); await click(s.person, ".choice-fold[data-row=in]")  # one list at a time
    await s.person.type("~/"); await settle(0.5); await s.person.key("Tab")  # a row of the home's folders lit
    await s.seen("its folder"); await s.left("new session", "Escape", "Escape")  # the list, then the panel
    await to_list(s.page); await s.person.key(","); await until(s.page, SEEN % "'.settings-btn'")  # its rows
    await unfold(s.person, "Theme", "Font", "More"); await into_view(s.page, DRAWN["settings"])  # every one drawn
    await s.pressed("settings"); await s.seen("settings"); await s.left("settings", "Escape")  # the import open too
    await to_list(s.page); await s.person.key("?"); await s.seen("help")     # the keys, by their names
    await s.pressed("help"); await s.seen("about"); await s.left("about", "Escape")  # About, from its foot


async def pane(s: Surfaces) -> None:
    """The Diff tab, a file, a subagent, the shells, a card, a notice, the session alone and its account's menu."""
    await to_list(s.page); await s.person.key("Tab"); await until(s.page, SEEN % json.dumps(DRAWN["diff"]))
    await s.pressed("diff"); await s.seen("diff"); await command(s.page, "tab", {"tab": "session"})  # one unfolded
    await command(s.page, "open-file", {"path": "guide/build.py"}); await s.seen("file")  # beside the session
    await to_list(s.page); await s.page.key("Tab", SHIFT); await s.left("file", "Escape")  # to its numbers, and back
    await command(s.page, "open-file", {"path": DOC}); await s.seen("formatted file")  # no number to press in it
    await click(s.person, "#strip .entry:nth-child(2)"); await s.seen("subagent"); await s.person.key("Escape")
    await command(s.page, "tab", {"tab": "shell"}); await s.seen("shell tab")  # one shell
    await command(s.page, "tab", {"tab": "session"}); await command(s.page, "shell", {"shown": True})  # the drawer
    await until(s.page, "window.__ade.state().shell.running", 15); await command(s.page, "open-shell")  # a second one
    await s.seen("shells"); await command(s.page, "shell", {"shown": False})  # their controls
    await until(s.page, f"{LINE}.then((n) => n > 0)"); await s.seen("notice")  # a line for another session
    await command(s.page, "select", {"session": await s.page.eval(AWAY)}); await s.seen("card")  # one open elsewhere
    await command(s.page, "select", {"session": GUIDE, "now": True}); await to_list(s.page)  # the guide again
    await s.person.key("f"); await s.seen("session alone"); await click(s.person, "#topbar .tb-account")  # the bar's
    await s.seen("account's menu"); await s.person.key("Escape"); await s.page.key("q", CTRL); await settle()
    await s.left("session alone")                                            # back with the list, by its chord


async def another_cli(s: Surfaces) -> None:
    """A session of another coding CLI: the card of one that is not open, its terminal once it is, its menu."""
    await command(s.page, "select", {"session": OTHERS}); await s.seen("another CLI's card")  # nothing is opened yet
    await s.pressed("another CLI's card"); await s.seen("another CLI's session")  # its own program, in the pane
    await to_list(s.page); await right_press(s.person, f"#sessions .row[data-key='{OTHERS}']")  # what to do with it
    await s.seen("another CLI's menu"); await s.left("another CLI's menu", "Escape")  # as every menu


async def listening(page) -> None:
    """The page loaded again with the stand-in that keeps which elements listen to a press."""
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": LISTENS})  # before the page's own
    await page.send("Page.reload"); await until(page, "!!window.__listens && document.documentElement?.dataset.state "
                                                      "=== 'ready'", 20)     # back, with the stand-in


async def every(person, _app) -> dict:
    """Every surface of the page, once."""
    await listening(person.page)                                             # page 1
    s = Surfaces(person)                                                     # what is found
    await list_and_modes(s); await panels(s); await pane(s); await another_cli(s)  # one page for all
    return {"wrong": s.wrong, "keys": s.keys, "count": s.count}


def test_what_takes_a_press_or_a_key_has_a_role_and_a_name(tmp_path, request):
    """Catches: a control, a row, a field or an edge that a reader is given with no role or no name, on any surface; a
    surface that Esc does not leave, or that leaves the keys where nobody put them."""
    scenes = ("whole", "file_pane", "account", "shell", "tests.fakes.clis.described")  # two coding CLIs
    seen = run_pair(tmp_path, request, scenes, every)                        # one start of the page
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["wrong"] == {}                                               # each with a role and a name
    assert set(seen["count"]) == set(DRAWN) and min(seen["count"].values()) > 5  # each was judged
    away = {name: where for name, where in seen["keys"].items() if where != "list"}  # where they did not come from
    assert away == {}                                                        # each closed: back in the list
