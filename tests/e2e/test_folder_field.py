"""The field in the list of `in` as a shell's line («an auto completion of the most used path, just like we do in our zsh
terminal; tab should be a completion key»). On the fake app with the scene `field` in headless Chrome at 1440×900, by
real keys, the focus checked before any text is typed (a letter typed outside a field is a command of the key map).

T1. Every line of the task's table (`tests/unit/model/test_complete_shell.TABLE`): while typing the dim line, the grey
    rest and the rows are the answer's; Tab writes what completes the text, else the first row; Enter takes the folder
    the dim line names, the list closed and the keys in the prompt; where it names none the list stays and nothing is
    taken. No key of the field starts a session.
T2. A folder typed and taken, then ↵ in the prompt: one start, its path absolute. A start pressed while a text stands in
    the field starts in the folder that `in` says, not in what is half typed.
T3. Tab, Tab, Shift+Tab with no wait between them act in their order. Esc with rows walked closes the list and keeps the
    folder there was; a second Esc closes the panel.
T4. A list keeps the height it opened with while one types, whatever comes: eight rows, nine, one, none. `… n more` stands
    where there are more.

A start the page sends is held by the test (answered «held by the test», never run).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_field.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # Shift+Tab
from tests.e2e.new_session_page import NEW, holds, press_line                # the panel as drawn; a press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition
from tests.unit.model.test_complete_shell import H, TABLE                    # the home; the task's table, line for line

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FIELD = "document.querySelector('.other-folder')"                            # the field
SAID = "document.querySelector('.folder-said').dataset.line"                 # the dim line, whole
GREY = "document.querySelector('.other-ghost .ghost-rest').textContent"      # the grey rest as drawn
OPEN = "document.querySelector('.new-folder').offsetParent !== null"         # the list of `in` open
ROWS = """[...document.querySelectorAll('.folder-names .folder-name:not(.cut):not([data-home])')]
  .map((e) => e.dataset.name)"""                                             # its rows, scrolled past or not
ON = "(e => e && e.dataset.name)(document.querySelector('.folder-names .folder-name.on'))"  # the lit row
HOLD = """(() => { window.__started = []; const f = window.fetch;
  window.fetch = (url, opts) => { let b = null; try { b = JSON.parse((opts && opts.body) || 'null'); } catch (e) {}
    if (b && b.name === 'start') { window.__started.push(b.args.folder);
      return Promise.resolve(new Response(JSON.stringify({ok: false, error: 'held by the test'}),
        {headers: {'Content-Type': 'application/json'}})); }
    return f(url, opts); }; return 1; })()"""                                # starts held and recorded
STARTED = "window.__started.splice(0)"                                       # those since the last look
NO_FOLDER = ("", "~/", "zzz", "~/zzz", "~/nowhere/x")                        # Enter there takes nothing


async def fresh(person, text: str) -> None:
    """The list of `in` open, its field with the focus (checked) and emptied, then `text` typed key by key; the pause
    and the answer let pass."""
    page = person.page                                                       # the page
    if not await page.eval(OPEN):
        await press_line(person, "in")                                       # a real press on the value
    await click(person, ".other-folder")                                     # a real click on the field
    assert await page.eval(f"document.activeElement === {FIELD}"), "the field has no focus: nothing is typed"
    await page.eval(f"(e => (e.value = '', e.dispatchEvent(new Event('input')), 1))({FIELD})")  # emptied
    if text:                                                                 # typed with real keys
        await person.type(text)
    await asyncio.sleep(0.45)                                                # the pause, then the answer


async def said(page, expected: str) -> "str | None":
    """The dim line once it reads `expected`, or what it reads at the deadline."""
    try:
        await until(page, f"({SAID}) === {json.dumps(expected)}", 3.0)       # drawn
    except AssertionError:                                                   # not reached: what is there is said
        pass
    return await page.eval(SAID)                                             # as drawn


async def one_line(person, line: tuple) -> dict:
    """One line of the table: typed, then Tab; typed again, then Enter."""
    page, (text, dim, *_) = person.page, line                                # the page; the line
    before = await page.eval(f"({NEW}).folder")                              # what `in` says
    await fresh(person, text)                                                # typed
    seen = {"before": before, "said": await said(page, dim), "grey": await page.eval(GREY), "rows": await page.eval(ROWS)}
    await person.key("Tab"); await asyncio.sleep(0.5)                        # completes, or walks
    seen.update({"tab": await page.eval(f"{FIELD}.value"), "keys": (await page.eval(NEW))["focus"]})
    await fresh(person, text); await said(page, dim)                         # typed again, its answer drawn
    await person.key("Enter"); await asyncio.sleep(0.5)                      # taken, or not
    now = await page.eval(NEW)
    return {**seen, "open": now["open"], "folder": now["folder"], "focus": now["focus"], "started": await page.eval(STARTED)}


async def open_panel(person) -> None:
    """The manager at 1440×900, the starts held, the panel as `+` opens it."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # 1440×900
    await until(page, "window.__ade.state().panels.folders.length === 4")    # the scene's rows listed
    await page.eval(HOLD)                                                    # starts held and recorded
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await holds(page, "p.lines.length > 1")                                  # open


async def table(person, _app) -> dict:
    """T1."""
    await open_panel(person); out = {}                                       # line → what was seen
    for line in TABLE:                                                       # in order
        out[line[0] or "empty"] = await one_line(person, line)
    await fresh(person, "~/co"); await person.shot("folder-field-typed")
    return out


def _tab(text: str, tab: "str | None", rows: "list | None") -> str:
    """What the field holds after Tab: what completes the text, else the first row as it is written, else the text."""
    if tab is not None or not rows:
        return tab or text
    first = rows[0]                                                          # a whole path, or a name in a directory
    return first if first[0] in "~/" else text[:text.rindex("/") + 1] + first


def test_every_line_of_the_table_typed(tmp_path, request):
    """T1: what each key writes, and which folder is taken."""
    seen = run_pair(tmp_path, request, ("field",), table)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for text, dim, grey, tab, rows, enter, start in TABLE:                   # each line
        got = seen[text or "empty"]                                          # what the page did
        # Catches: a dim line, a grey rest or a Tab of the page that is not the answer's (a rule in the page), rows that
        # wait for a key, Tab leaving the field.
        assert (got["said"], got["grey"] or None) == (dim or f"↵ keeps {got['before']}", grey), (text, got)
        assert (got["tab"], got["keys"]) == (_tab(text, tab, rows if text else [got["before"]]), "other-folder"), (text, got)
        assert rows is None or sorted(got["rows"]) == sorted(rows), (text, got)
        # Catches: Enter that takes a folder nobody named, or not the one the dim line says; a session it starts.
        took = (enter or start or "").rstrip("/").replace(H, "~", 1)         # as a person reads it
        if text in NO_FOLDER:
            assert got["folder"] == got["before"] and got["open"] == (None if not text else "in"), (text, got)
        else:
            assert (got["folder"], got["open"], got["focus"]) == (took, None, "new-first-prompt"), (text, got)
        assert got["started"] == [], (text, got)


async def keys_and_starts(person, _app) -> dict:
    """T2 and T3."""
    page, seen = person.page, {}                                             # the page; what was found
    await open_panel(person); first = await page.eval(f"({NEW}).folder")     # open
    await fresh(person, "bil"); await person.key("Enter"); await holds(page, "p.open === null")  # T2
    await person.key("Enter"); await asyncio.sleep(0.8); seen["typed"] = [first, await page.eval(STARTED)]
    await fresh(person, "~/Down"); await click(person, "#panel .act.start"); await asyncio.sleep(0.8)
    seen["half"] = [await page.eval(STARTED), (await page.eval(NEW))["folder"]]
    await fresh(person, "~/code/")                                           # T3: no wait between
    for key, mods in (("Tab", 0), ("Tab", 0), ("Tab", SHIFT)):
        await person.key(key, mods)
    await asyncio.sleep(0.8)
    seen["quick"] = [await page.eval(f"{FIELD}.value"), await page.eval(ON)]
    await person.key("Escape"); await asyncio.sleep(0.3); now = await page.eval(NEW)
    seen["esc"] = [now["open"], now["folder"], now["focus"]]
    await person.key("Escape"); seen["esc-panel"] = await until(page, "document.getElementById('panel').hidden")
    return seen


def test_the_keys_and_the_start(tmp_path, request):
    """T2 and T3."""
    seen = run_pair(tmp_path, request, ("field",), keys_and_starts)          # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: a start sent `~/…` (it takes the absolute folder), sent twice, or in the folder there was before.
    assert seen["typed"][1] == ["/home/user/code/billing"], seen["typed"]
    # Catches: a start in a folder that somebody was still typing.
    assert seen["half"] == [["/home/user/code/billing"], "~/code/billing"], seen["half"]
    # Catches: keys pressed while an answer is awaited acting out of order (the first row, the second, the first again).
    assert seen["quick"] == ["~/code/billing", "billing"], seen["quick"]
    # Catches: Esc taking the walked row, or closing the panel with the list; a second Esc not closing the panel.
    assert seen["esc"] == [None, "~/code/billing", "in"] and seen["esc-panel"] is True, seen


LIST = """(() => { const q = (s) => document.querySelector(s), names = q('.folder-names'), body = names.querySelector('.list-body');
  const more = names.querySelector('.list-more'), b = body.getBoundingClientRect(), top = (e) => Math.round(q(e).getBoundingClientRect().top);
  return { names: names.offsetHeight, whole: [...body.children].filter((e) => { const k = e.getBoundingClientRect();
      return !e.hidden && k.top >= b.top - 0.5 && k.bottom <= b.bottom + 0.5; }).length,
    hint: more.hidden ? null : more.textContent, prompt: top('.prompt-box'), start: top('.act.start') }; })()"""


async def lists(person, _app) -> dict:
    """T4: the known folders, then eight, nine, one and none, and nine at every notch down and back up."""
    page, seen = person.page, {}                                             # the page; what was found
    await open_panel(person); await fresh(person, ""); seen["opened"] = await page.eval(LIST)
    for text in ("~/eight/", "~/Dow", "~/zzz", "~/nine/"):
        await fresh(person, text); seen[text] = await page.eval(LIST)
        await person.shot(f"folder-field-{text.strip('~/')}")
    x, y = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector('.folder-names .list-body').getBoundingClientRect())")
    seen["notches"] = []
    for delta in [100] * 6 + [-100] * 6:                                     # down past the end, then back
        await page.wheel(x, y, delta)
        await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")
        seen["notches"].append(await page.eval(LIST))
    return seen


def test_the_list_keeps_the_height_it_opened_with(tmp_path, request):
    """T4."""
    seen = run_pair(tmp_path, request, ("field",), lists)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    opened, every = seen["opened"], [one for key, one in seen.items() if key != "notches"] + seen["notches"]
    # Catches: a prompt or a start that jumps with each letter typed over them.
    assert {(one["names"], one["prompt"], one["start"]) for one in every} == {
        (opened["names"], opened["prompt"], opened["start"])}, seen
    # Catches: a row cut in two at the list's end; rows hidden silently.
    assert opened["whole"] == 4 and opened["hint"] is None, opened
    assert seen["~/nine/"]["whole"] == 4 and seen["~/nine/"]["hint"] == "… 5 more", seen["~/nine/"]
    assert seen["~/zzz"]["whole"] == 0 and seen["~/Dow"]["hint"] is None, seen
