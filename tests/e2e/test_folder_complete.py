"""Choosing a folder in the list of `in`, on the fake app with the scene `folders` (made-up folders under the fake home
`/home/user`) in headless Chrome at 1440×900: `~/` lists the home's folders (no file, no hidden one) as it is typed; a
letter narrows them; Tab completes or walks the rows and never leaves the field; a press and Enter take a folder, Tab or
`/` goes into it; hidden folders only after a dot; the browse control opens the folder dialog (made up) and its folder is
taken as read; a folder that is not there says why on the dim line; Esc closes the list, then the panel; `~/a` typed, then
`b` and Enter at once takes `~/ab`, and the start gets its absolute form. The field stands in the box with no line of its
own, its box the one line in the accent. The focus is checked before anything is typed. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_complete.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import choose                                     # a press in each choice row
from tests.e2e.new_session_page import NEW, holds, press_line                # the panel as drawn; a press on a value
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders import LONG                                  # a session's folder, called by an `a`
from tests.start_choice import CHOICE                                        # every start's model and effort

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOME = ["ab", "alpha", "alpine", "beta", "Gamma", "work"]                    # the scene's folders, as listed
CALLED_A = ["~/ab", "~/alpha", "~/alpine", LONG.replace("/home/user", "~")]  # the home's, then the one worked in
                                                                             # (`work` holds its sessions' folders)
NAMES = ("(() => { const l = document.querySelector('.folder-names'); if (!l || !l.offsetParent) return null; return "
         "[...l.querySelectorAll('.folder-name:not(.cut):not([data-home])')].map((e) => e.dataset.name); })()")  # the rows
SAID = "document.querySelector('.folder-said').dataset.line"                 # the dim line, whole
FIELD = "document.querySelector('.other-folder').value"                      # what the field holds
ACTIVE = "(e => e.id || e.className)(document.activeElement)"                # where the focus is
CLEAR = "(e => (e.value = '', e.dispatchEvent(new Event('input')), 1))(document.querySelector('.other-folder'))"
BOX = """(() => { const q = (s) => document.querySelector(s), css = (s) => getComputedStyle(q(s));
  const role = (n) => { const d = document.createElement('i'); d.style.color = `var(--${n})`; document.body.append(d);
    const c = getComputedStyle(d).color; d.remove(); return c; };
  return { line: css('.other-box').borderTopWidth, prompt: css('.prompt-box').borderTopWidth, box: css('.new-box').borderTopColor,
    accent: role('accent'), field: q('.other-folder').getBoundingClientRect().height,
    boxes: [...document.querySelectorAll('.new-box, .new-box *')].filter((e) => getComputedStyle(e).borderLeftWidth !== '0px'
      && !e.matches('.act, .choice-btn') && e.offsetParent).length }; })()"""  # who has a frame, and which is lit
SENT = """(() => { window.__started = []; const f = window.fetch; window.fetch = (url, opts) => {
  try { const b = JSON.parse((opts && opts.body) || 'null'); if (b && b.name === 'start') window.__started.push(b.args.folder); }
  catch (e) {} return f(url, opts); }; return 1; })()"""                     # what a start sends


async def listed(page, expected, timeout: float = 3.0):
    """The names the open list shows once they are `expected`, or what it shows at the deadline (None: closed)."""
    try:
        await until(page, f"JSON.stringify({NAMES}) === {json.dumps(json.dumps(expected))}", timeout)
    except AssertionError:                                                   # not reached: what is there is said
        pass
    return await page.eval(NAMES)                                            # as drawn


async def open_new(person) -> None:
    """The new-session panel, as `+` opens it, the list of `in` open and the focus in its field (checked)."""
    await person.page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await holds(person.page, "p.lines.length > 1")
    await focus_field(person)                                                # the field


async def focus_field(person) -> None:
    """The list of `in` open, a real click on its field, then its focus checked: nothing is typed elsewhere."""
    if (await person.page.eval(NEW))["open"] != "in":
        await press_line(person, "in")                                       # closed: a folder was taken
    await click(person, ".other-folder")                                     # the field
    assert await person.page.eval("document.activeElement === document.querySelector('.other-folder')"), "no focus"


async def taken(person, folder: str) -> list:
    """The folder that `in` says once its list has closed, and where the keys are."""
    try:
        await until(person.page, f"(p => p.open === null && p.folder === {json.dumps(folder)})({NEW})", 5.0)
    except AssertionError:                                                   # not reached: what is there is said
        pass
    now = await person.page.eval(NEW)
    return [now["folder"], now["open"], now["focus"]]


async def typed(person, text: str) -> None:
    """The field emptied (its focus checked), then `text` typed key by key; the pause and the answer let pass."""
    await focus_field(person)                                                # clicked, focus checked
    await person.page.eval(CLEAR)                                            # emptied
    await person.type(text)                                                  # typed
    await asyncio.sleep(0.45)                                                # the pause, then the answer


async def typing(person, seen: dict) -> None:
    """`~/`, a letter, Tab completing, then walking; Tab into the one that is left, Tab with nothing under it."""
    page = person.page                                                       # the page
    await person.type("~/"); await asyncio.sleep(0.45)                       # the home
    seen["home-said"], seen["home"] = await page.eval(SAID), await listed(page, HOME)
    await person.type("a"); seen["a"] = await listed(page, CALLED_A)         # narrower, with no key but the letter
    await person.type("l"); await listed(page, ["alpha", "alpine"]); await person.key("Tab")  # their common beginning
    seen["tab"] = [await until(page, f"{FIELD} === '~/alp' && {FIELD}"), await page.eval(ACTIVE),
                   await listed(page, ["alpha", "alpine"])]                  # as typed
    await person.type("h"); await asyncio.sleep(0.45); await person.key("Tab")  # one left: into it
    seen["tab-one"] = await until(page, f"{FIELD} === '~/alpha/' && {FIELD}")
    await asyncio.sleep(0.5); await person.key("Tab"); await asyncio.sleep(0.4)  # nothing under it: Tab stays
    seen["tab-nothing"] = [await page.eval(FIELD), await page.eval(NAMES), await page.eval(ACTIVE)]


async def going_in(person, seen: dict) -> None:
    """A press and Enter take a folder, `/` goes into the lit one; hidden ones after a dot; one not there; Esc twice."""
    page = person.page                                                       # the page
    await typed(person, "~/"); await listed(page, HOME)                      # the home
    await click(person, ".folder-names .folder-name", "beta"); seen["click"] = await taken(person, "~/beta")
    await typed(person, "~/"); await listed(page, HOME); await person.key("ArrowDown")
    seen["down"] = await page.eval("(e => e && e.dataset.name)(document.querySelector('.folder-name.on'))")
    await person.key("Enter"); seen["enter"] = await taken(person, "~/ab")
    await typed(person, "~/b"); await listed(page, ["beta"]); await person.key("ArrowDown"); await person.type("/")
    seen["slash"] = [await until(page, f"{FIELD} === '~/beta/' && {FIELD}"), await listed(page, ["inner"])]
    await typed(person, "~/."); await person.key("Tab")                      # a dot asks for the hidden ones: one
    seen["hidden"] = await until(page, f"{FIELD} === '~/.hidden-one/' && {FIELD}")
    await typed(person, "~/nowhere/")                                        # not there
    seen["missing"] = [await until(page, f"(t => t && t.includes('no such') && t)({SAID})"), await listed(page, [])]
    await person.key("Tab"); await asyncio.sleep(0.4); seen["missing-tab"] = await page.eval(FIELD)
    await person.key("Enter"); await asyncio.sleep(0.4); now = await page.eval(NEW)
    seen["missing-enter"] = [now["folder"], now["open"]]
    await person.key("Escape"); await asyncio.sleep(0.2); now = await page.eval(NEW)
    seen["esc-list"] = [now["open"], now["focus"]]
    await person.key("Escape"); seen["esc-panel"] = await until(page, "document.getElementById('panel').hidden")


async def icon_and_start(person, seen: dict) -> None:
    """The browse icon; then `~/a`, `b` and Enter at once: the start sent, and the pane's note."""
    page = person.page                                                       # the page
    await open_new(person); await page.eval(SENT)                            # again; what a start sends, from here
    await click(person, ".other-box .browse"); seen["icon"] = await taken(person, "~/work/zephyr")  # the dialog's
    await choose(person, CHOICE["model"], CHOICE["effort"])                  # a start says both
    await typed(person, "~/a"); await until(page, f"{SAID} === '~/ab'")      # an answer for `~/a` drawn
    await person.key("Escape"); await typed(person, "~/a")                   # the same, once more from the beginning
    await person.type("b"); await person.key("Enter")                        # inside the pause: it waits for `~/ab`
    seen["at once"] = await taken(person, "~/ab"); await person.key("Enter")
    seen["sent"] = await until(page, "window.__started.length && window.__started", 5.0)
    seen["note"] = await until(page, "(e => e && e.textContent.startsWith('not started') && e.textContent)"
                                     "(document.querySelector('.term-note'))", 15.0)


async def complete_checks(person, app) -> dict:
    """The box's look, typing, going in, the icon, a start."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await open_new(person); seen["box"] = await page.eval(BOX)               # the keys in the field
    await person.shot("folder-complete-box")
    await typing(person, seen); await going_in(person, seen); await icon_and_start(person, seen)
    return seen                                                              # for the assertions


def test_choosing_a_folder_in_the_new_session_panel(tmp_path, request):
    """Choosing a folder."""
    seen = run_pair(tmp_path, request, ("folders",), complete_checks)        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    box = seen["box"]                                                        # the field in the box
    # Catches: a frame in the frame; no line, or a second one, that says where the keys are (accent.css).
    assert (box["line"], box["prompt"], box["boxes"], box["field"]) == ("0px", "0px", 1, 32), box
    assert box["box"] == box["accent"], box
    # Catches: a file or a hidden folder named, `~` not read as the home, a letter ignored; a folder sessions run in,
    # called by the same letter, left out behind the home's own.
    assert seen["home-said"] == "choose one of your folders, or ~ for all of your home" and seen["home"] == HOME
    assert seen["a"] == CALLED_A
    # Catches: Tab that does not complete, rewrites `~` into the home's path (the field keeps the form typed, as the
    # person's shell does), or takes the focus from the field, also when nothing completes.
    assert seen["tab"] == ["~/alp", "other-folder", ["alpha", "alpine"]] and seen["tab-one"] == "~/alpha/"
    assert seen["tab-nothing"] == ["~/alpha/", [], "other-folder"]
    prompt = "new-first-prompt"                                              # where the keys are once a folder is taken
    # Catches: a press or an Enter that writes where it should take, or that leaves the list open.
    assert seen["click"] == ["~/beta", None, prompt] and seen["down"] == "ab" and seen["enter"] == ["~/ab", None, prompt]
    assert seen["slash"] == ["~/beta/", ["inner"]] and seen["hidden"] == "~/.hidden-one/"  # gone into; a dot asks for it
    # Catches: a missing folder drawn as an empty one in silence, said anywhere but the dim line, or taken.
    assert seen["missing"] == ["~/nowhere/: no such folder", []] and seen["missing-tab"] == "~/nowhere/"
    assert seen["missing-enter"] == ["~/ab", "in"], seen["missing-enter"]
    assert seen["esc-list"] == [None, "in"] and seen["esc-panel"] is True    # catches: Esc that closes both at once
    assert seen["icon"] == ["~/work/zephyr", None, prompt]                   # the dialog's folder, as read
    # Catches: an older answer taken (`~/a`), or a start sent `~/ab` (refused: start takes an absolute path).
    assert seen["at once"] == ["~/ab", None, prompt] and seen["sent"] == ["/home/user/ab"]
    assert seen["note"].startswith("not started: no new session is listed for /home/user/ab: ")  # the folder named
