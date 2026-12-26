"""The inventory of the window's signs: every one that is drawn, in every place, is of the one family and changes with
the setting «Style», in headless Chrome on the fake app, one start of the page for one CLI with two accounts (zoom 140,
Liberation Mono 13, no sign before the sessions) and one for five CLIs.

What stands for a sign is found, not listed: every `svg`, every picture (an image, a canvas, a ground from a file), every
element whose own text is made of symbols alone, and every such `::before` and `::after`. A stand-in put before the
page's scripts keeps which modules made each `svg`: it has to come from `js/cells`, asked by one of the three doors
(`js/look` `icon`, `js/cli_sign` `signEl`, `js/lead_sign`), and its drawing has to be another one with thin lines chosen.
What is the same in both, by design, is `SAME`, each with its reason. A new sign made any other way fails here, named
with its place, whoever adds it. The places are those of the reader's guard (`test_reader_guard`), and what several CLIs
add to them; over the three tests every sign of the family is met, in both styles.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_every_sign.py [--shots DIR]
"""
from __future__ import annotations

import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import ICON as ACCOUNTS                         # the person icon
from tests.e2e.accounts_page import own_view                                 # one account's own view
from tests.e2e.accounts_page import press as press_account                   # a press on a part of its box
from tests.e2e.apart_page import ATTACHED, own_page                          # a session's own window, drawn
from tests.e2e.groups_page import group                                      # a group of one's own
from tests.e2e.lead_page import MENU, ROWS, leads                            # a menu, open; rows by what they are for
from tests.e2e.lead_page import menu as led_menu                             # the menu under the leader's sign
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import press as right_press                # a right press on an element
from tests.e2e.settings_page import click, into_view                         # a real press; what is out of sight
from tests.e2e.switcher_page import chord                                    # Ctrl+Tab, as the page hears it
from tests.e2e.test_bar_read import click as press_icon                      # a press on an icon that is a drawing
from tests.e2e.test_change_account import WHOSE                              # the account over the session
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_kind_colours import OPEN_DIRS, OPENED                    # the folders with a file of every kind
from tests.e2e.test_reader_guard import (                                    # every surface, opened one after the other
    DRAWN,
    GUIDE,
    SEEN,
    Surfaces,
    another_cli,
    list_and_modes,
    pane,
    panels,
)
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.file_pane import DOC                                 # a Markdown file
from tests.unit.test_page_icons import signs                                 # every sign of the family, by its name

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SAME = {  # what stands for a sign and is one and the same in both, by design → why
    ".mark-svg, .card-mark, .about-mark, .wordmark": "the app's own mark and its name: whose window it is, not how it looks",
    ".dot, .tb-dot, .opener-over": "a dot of state: small and round, it stands with either hand; no sign says what it says",
    ".dot::after, .mark.running::after": "its breath, while a session works",
    ".mark.running": "a helper's dot of state",
    ".help-row > .help-name": "the dots of state, told in Help",
    ".pane-card-title::before, .loading::before, .dot::before": "a dot of state that turns, while something is on its way",
    ".switch-end": "the marked line's ground in the switcher, loose cells at its end: with thin lines it is flat",
    "[aria-label='Style'] .settings-btn": "each choice shows its own hand, whatever is chosen",
    ".key-key, .act.start > span:first-child": "a key, by what is printed on it: type",
    ".prompt-mark, .item > .lead, .item > .dot": "what a coding CLI writes itself, before its prompt and its lines: type",
    ".dline, #filepane img": "the file that is shown: its text, git's sign before a changed line, a picture in it",
    ".tb-menu-command .word": "a word of a command line that is shown",
    ".cli-sign.letter": "the first letter of a CLI that nobody drew a sign for: type",
}
DOORS = ("look", "cli_sign", "lead_sign")                                    # who asks `js/cells` for a sign
SEVERAL = {"activity", "by-cli", "chevron-left", "file", "file-archive", "file-braces", "file-digit", "file-image",
           "file-spreadsheet", "file-type", "folder-open", "lead", "panel-left-close", "panel-right-close", "panel-top"}
NO_BRANCH = {"folders"}                                                      # met in those tests, all others in the first
MAKERS = """(() => { const made = window.__made = new WeakMap(), make = Document.prototype.createElementNS;
  Error.stackTraceLimit = 12; Document.prototype.createElementNS = function (ns, name, ...rest) {
    const el = make.call(this, ns, name, ...rest);
    if (name === 'svg') made.set(el, [...new Set([...new Error().stack.matchAll(/\\/js\\/(\\w+)\\.js/g)].map((m) => m[1]))]);
    return el; }; })()"""                                                    # which modules made each drawing
SIGNS = """((same) => { const SYMBOLS = /^[\\p{S}\\s]*\\p{S}[\\p{S}\\s]*$/u, out = [];
  const cls = (e) => e ? `${e.localName}${e.id && '#' + e.id}${[...e.classList].map((c) => '.' + c).join('')}` : '';
  const why = (e, end = '') => Object.keys(same).find((all) => all.split(', ').some((sel) => end
    ? sel.endsWith(end) && e.matches(sel.slice(0, -end.length)) : !/::/.test(sel) && e.closest(sel))) || null;
  const add = (e, drawn, end = '') => out.push({ what: `${e.dataset?.icon || cls(e)}${end} in ${cls(e.parentElement)}`,
    icon: e.dataset?.icon || null, made: window.__made.get(e) || [], drawn, same: why(e, end) });
  const ink = (svg) => [...svg.querySelectorAll('path, circle, rect, line, polyline, polygon, ellipse, use, text')].filter((p) =>
    p.closest('svg') === svg && p.checkVisibility()).map((p) => p.getAttribute('d') || p.outerHTML).join(' ');
  for (const e of document.body.querySelectorAll('*')) {
    if (e.closest('.xterm, .scroll-bars, body > [inert]:not([id])')      // the last: a message on its way out, a picture of it
        || !e.checkVisibility({visibilityProperty: true}) || !e.getBoundingClientRect().width) continue;
    if (e.localName === 'svg') { add(e, ink(e)); continue; }
    if (e.closest('svg')) continue;
    if (/^(canvas|img|picture|video|object|embed)$/.test(e.localName)) add(e, e.currentSrc || e.localName);
    const own = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.data).join('');
    if (SYMBOLS.test(own) || (own && e.matches('.cli-sign'))) add(e, own.trim());
    for (const end of ['', '::before', '::after']) { const css = getComputedStyle(e, end || null);
      if (/url\\(|image-set/.test(css.backgroundImage + css.maskImage + css.listStyleImage)) add(e, css.backgroundImage + css.maskImage, end);
      if (end && css.display !== 'none' && SYMBOLS.test(css.content.replace(/^"|"$/g, ''))) add(e, css.content, end); }
  } return out; })"""                                                        # each sign drawn now, and how


def judged(retro: "list[dict]", minimal: "list[dict]") -> dict:
    """What is wrong with the signs of one place, seen in one style and in the other: made by no door, the same in both,
    drawn in one alone; each to a person, once. Paired in the order they stand in: a push may make a line anew."""
    free, other = ([one for one in all_ if not one["same"]] for all_ in (retro, minimal))
    outside = {one["what"] for one in free + other if "cells" not in one["made"] or not set(DOORS) & set(one["made"])}
    pairs = list(zip(free, other)) if [one["what"] for one in free] == [one["what"] for one in other] else []
    alike = {one["what"] for one, then in pairs if one["drawn"] == then["drawn"]}
    alone = {one["what"] for one in free + other} if len(pairs) != max(len(free), len(other)) else set()
    return {why: sorted(what) for why, what in (("outside", outside), ("alike", alike), ("alone", alone)) if what}


class Signs(Surfaces):
    """The reader's guard's surfaces, each looked at in both styles."""

    def __init__(self, person):
        """`person`: the driver of the page."""
        super().__init__(person)
        self.icons, self.kept = {}, {}                                       # the names seen; what was the same, by place

    async def seen(self, name: str) -> None:
        """Wait until the surface `name` is drawn, then look at it."""
        await until(self.page, SEEN % json.dumps(DRAWN[name]), 15); await self.looked(name)

    async def pressed(self, name: str) -> None:
        """As the guard's, on what may lie below the edge of a window that is zoomed."""
        await into_view(self.page, DRAWN[name]); await super().pressed(name)

    async def looked(self, name: str) -> None:
        """Every sign drawn now, in one style and in the other."""
        await settle(0.35); had = {}                                         # its lists filled
        for style in ("minimal", "retro"):                                   # retro last: as it was
            answer = await command(self.page, "style", {"value": style}); assert answer["ok"], answer
            await until(self.page, f"(document.documentElement.dataset.style || 'retro') === '{style}'"); await settle(0.15)
            had[style] = await self.page.eval(f"{SIGNS}({json.dumps(SAME)})")
        self.count[name] = len(had["retro"])
        self.icons[name] = sorted({one["icon"] for one in had["retro"] if one["icon"]})
        self.kept[name] = sorted({one["same"] for one in had["retro"] if one["same"]})
        self.wrong.update({name: wrong} if (wrong := judged(had["retro"], had["minimal"])) else {})


async def made_known(page) -> None:
    """The page loaded again with the stand-in that keeps who made each drawing."""
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": MAKERS})  # before the page's own
    await page.send("Page.reload"); await until(page, "!!window.__made && document.documentElement?.dataset.state "
                                                      "=== 'ready'", 20)     # back, with the stand-in


async def used(s: Signs, sessions: str) -> None:
    """The settings of a window that is used: zoom 140, Liberation Mono 13, and what stands before each session."""
    for name, args in (("font", {"family": "Liberation Mono"}), ("size", {"px": 13}), ("zoom", {"percent": 140}),
                       ("setting", {"name": "sessions", "value": sessions})):
        answer = await command(s.page, name, args); assert answer["ok"], answer


async def one_cli(person, _app) -> dict:
    """Every surface of the page, at the zoom and with the settings of a window that is used."""
    await made_known(person.page); s = Signs(person); await used(s, "off")
    await list_and_modes(s); await person.page.viewport(2016, 1260); await settle()  # the guard's window, at this zoom
    await panels(s); await pane(s); await another_cli(s)
    await command(s.page, "select", {"session": GUIDE, "now": True}); await command(s.page, "open-file", {"path": DOC})
    await click(person, "#filepane .file-view"); await until(s.page, SEEN % "'#filepane .gutter'"); await s.looked("a page as text")
    return {"wrong": s.wrong, "count": s.count, "icons": s.icons, "kept": s.kept}


async def the_list(s: Signs) -> None:
    """The list of five CLIs: a sign before each session, by CLI, a group of one's own, the CLIs' row, its menus."""
    page, rows = s.page, await s.page.eval(ROWS)
    await used(s, "logo"); await s.looked("a sign before each session")
    await group(page, *rows["led"][:2], name="the shop"); await s.looked("a group of one's own")
    await press_head(s.person, ".robot-ctl"); await until(page, SEEN % "'.cli-tog'"); await s.looked("the CLIs' row")
    await page.eval("document.querySelector('.cli-tog').click()"); await s.looked("one CLI left out")
    await page.eval("document.querySelector('.cli-tog').click()"); await press_head(s.person, ".robot-ctl")
    await right_press(s.person, "#sessions .group-line"); await until(page, MENU); await s.looked("a group's menu")
    await s.person.key("Escape"); await right_press(s.person, f'#sessions .row[data-key="{rows["next"]}"]')
    await until(page, MENU); await s.looked("a session's menu, several CLIs"); await s.person.key("Escape")
    await used(s, "by_cli"); await s.looked("by CLI")
    await to_list(page); await s.person.key("/"); await s.looked("the filter before a word"); await s.person.key("Escape")
    await command(page, "widths", {"bar": 240}); await until(page, SEEN % "'.dots-ctl'")
    await press_head(s.person, ".dots-ctl"); await until(page, MENU); await s.looked("a narrow list, its dots' menu")
    await s.person.key("Escape"); await command(page, "widths", {"bar": 336}); await used(s, "logo")


async def the_boxes(s: Signs) -> None:
    """What opens over the window: the accounts' box with its views, the switcher, New session, History, Settings."""
    page, rows = s.page, await s.page.eval(ROWS)
    await press_account(s.person, ACCOUNTS); await until(page, SEEN % "'#tb-menu .cli-sign'"); await s.looked("the accounts")
    await own_view(s.person, "Antigravity", "head unknown"); await s.looked("one account"); await s.person.key("Escape")
    await press_account(s.person, "#tb-menu .tb-menu-main, #tb-menu .tb-menu-line", "Add a CLI"); await settle()
    await s.looked("an account to add"); await s.person.key("Escape"); await s.person.key("Escape")
    await chord(page); await until(page, SEEN % "'.switch-entry'"); await s.looked("the switcher, several CLIs")
    await s.person.key("Escape")
    for key in (rows["led"][2], rows["other"]):                              # one of each CLI
        await command(page, "hide", {"session": key})
    await s.looked("hidden, with a way back"); await to_list(page); await s.person.key("h")
    await until(page, SEEN % "'.history-row'"); await s.looked("the history of several CLIs"); await s.person.key("Escape")
    await to_list(page); await s.person.key("n"); await until(page, SEEN % "'.choice-fold'")
    await click(s.person, ".choice-fold"); await s.looked("a new session, several CLIs"); await s.person.key("Escape")
    await to_list(page); await s.person.key(","); await until(page, SEEN % "'.settings-account'")
    await s.looked("settings, several CLIs"); await s.person.key("Escape")


async def the_session(s: Signs) -> None:
    """What stands over and beside a session: who leads and its menu, the accounts it can go on with, every kind of file,
    a file and its menu, a window of its own."""
    page, rows = s.page, await s.page.eval(ROWS)
    await leads(page, rows["lead"]); await s.looked("one session leads"); await led_menu(page)
    await s.looked("the leader's menu"); await s.person.key("Escape")
    await click(s.person, WHOSE); await until(page, MENU); await s.looked("the accounts it can go on with")
    await s.person.key("Escape")
    await command(page, "select", {"session": GUIDE, "now": True})
    await until(page, "window.__ade.state().panels.files && window.__ade.state().panels.files.listings['']", 20)
    for _ in range(2):                                                       # each open folder lists once
        await page.eval(f"{OPEN_DIRS}({json.dumps(list(OPENED))})"); await settle(1.0)
    await s.looked("every kind of file")
    await command(page, "open-file", {"path": "guide/build.py"}); await until(page, SEEN % "'#filepane .gutter'")
    await right_press(s.person, "#filepane .gutter"); await until(page, MENU); await s.looked("an open file's menu")
    await s.person.key("Escape")
    await click(s.person, "#filepane .file-alone"); await until(page, "!window.__ade.state().view.centre")
    await s.looked("the file alone"); await click(s.person, "#filepane .file-alone")
    own = await own_page(s.person, rows["next"]); await command(page, "select", {"session": rows["next"]})
    await s.looked("a session in its own window, in the first one"); other = Signs(s.person); other.page = own
    await made_known(own); await until(own, ATTACHED, 15)                    # its own page, the stand-in in it too
    await other.looked("a session's own window")
    for mine, its in ((s.count, other.count), (s.icons, other.icons), (s.kept, other.kept), (s.wrong, other.wrong)):
        mine.update(its)                                                     # one more place


async def five_clis(person, _app) -> dict:
    """What several CLIs add, and every kind of file."""
    await unfolded(person); await made_known(person.page); s = Signs(person)
    await used(s, "logo"); await person.page.viewport(2016, 1260); await settle()
    await the_list(s); await the_boxes(s); await the_session(s)
    return {"wrong": s.wrong, "count": s.count, "icons": s.icons, "kept": s.kept}


def met(seen: dict) -> set:
    """The names of the signs that were looked at."""
    return {name for names in seen["icons"].values() for name in names}


async def no_repository(person, _app) -> dict:
    """A folder with no branch, whose conversation worked in others."""
    await made_known(person.page); s = Signs(person); await used(s, "off"); await unfolded(person, "00000002")
    await until(s.page, SEEN % "'#files .folder-icon'"); await s.looked("folders, and no branch")
    await press_icon(s.page, "#files .folder-icon"); await until(s.page, SEEN % "'.wt-list'"); await s.looked("their list")
    return {"wrong": s.wrong, "count": s.count, "icons": s.icons, "kept": s.kept}


def test_a_folder_with_no_branch_has_its_sign_of_the_family(tmp_path, request):
    """Catches: the same, where the branch's sign has another in its place."""
    seen = run_pair(tmp_path, request, ("worked_folders",), no_repository)
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["wrong"] == {} and met(seen) >= NO_BRANCH


def test_what_several_clis_add_is_of_the_family_too(tmp_path, request):
    """Catches: the same, for the CLIs' own signs, before a session, at a heading, in the row, in every list of them."""
    scenes = ("kinds", "tests.fakes.clis.five_accounts", "leading", "apart")
    seen = run_pair(tmp_path, request, scenes, five_clis)
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["wrong"] == {} and met(seen) >= SEVERAL


def test_every_sign_of_every_place_is_of_the_one_family_and_changes_with_the_style(tmp_path, request):
    """Catches: a sign made beside the one door; one that stays as it is when the style is chosen; one of one style."""
    scenes = ("whole", "file_pane", "account", "shell", "tests.fakes.clis.described")  # as the reader's guard
    seen = run_pair(tmp_path, request, scenes, one_cli)
    print(json.dumps(seen, indent=1, ensure_ascii=False))                    # every value
    assert seen["wrong"] == {} and met(seen) >= (set(signs()) | {"cli"}) - SEVERAL - NO_BRANCH
