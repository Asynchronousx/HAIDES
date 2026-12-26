"""The About panel (the person: «a about with creator/github/version»), in headless Chrome at 1440×900 on the fake app
with the scene `whole`, opened by the mark. Every press is a real one; every command the page sends is recorded; no
session is started.

A1. Opened by the mark: the title «About»; the wordmark named «HAIDES»; the rows version (as pyproject.toml says),
    creator, repository, licence and the notice; one `about` sent.
A2. No placeholder is left (product.json names the maintainer, 19 Dec): no value is dim and dashed; nothing is sent.
A3. Esc closes it; the keys go back to the list they came from.
A4. Help's first line is About's, between the «Keys» head and the key list, its mark 16 px, its words; the key list
    keeps one row per chord of the key map; help's heads are as before; a press on the line opens About and closes help.
A5. A click on another row closes About.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_about_panel.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed
import tomllib                                                               # the version, read by the check
from pathlib import Path                                                     # the repository

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.identity_page import ABOUT, ABOUT_OPEN, HELP_OPEN, KEYS, marks  # the shared probes
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
VERSION = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
MANAGER = "!document.getElementById('bar').hidden && !document.getElementById('app').hasAttribute('data-alone')"
PLACEHOLDERS = """[...document.querySelectorAll('#panel .about-rows .help-what.about-placeholder')].map((e) => {
  const c = getComputedStyle(e), r = e.getBoundingClientRect();
  return [e.innerText, c.color, c.textDecorationLine, c.textDecorationStyle, r.left + r.width / 2, r.top + r.height / 2]; })"""
HELP_LINE = """(() => { const box = document.querySelector('#panel .panel-help'), line = box.querySelector('.help-about');
  if (!line) return null; const svg = line.querySelector('svg.mark-svg'), r = line.getBoundingClientRect();
  return {before: (e => e && e.innerText.split('\\n')[0])(line.previousElementSibling),
    after: line.nextElementSibling && line.nextElementSibling.classList.contains('help-keys'),
    inKeys: !!line.closest('.help-keys'), mark: svg && [svg.getBoundingClientRect().width, svg.getBoundingClientRect().height],
    words: line.querySelector('.help-what').innerText, role: line.getAttribute('role'), centre: [r.left + r.width / 2, r.top + r.height / 2],
    keys: box.querySelectorAll('.help-keys .help-row').length, chords: new Set(Object.values(window.__ade.state().keys)).size,
    heads: [...box.querySelectorAll('.help-head')].map((h) => h.innerText)}; })()"""  # help's first line, as drawn


async def opened(page) -> dict:
    """Wait until About is open with its five rows drawn; the panel as drawn."""
    return await until(page, f"({ABOUT_OPEN}) && (a => a && a.rows.length === 5 && a)({ABOUT})", 5.0)


async def checks(person, _app) -> dict:
    """The mark pressed from the list; a placeholder pressed; Esc; help's line; About again; another row."""
    page, seen = person.page, {}                                             # the page; per step
    await page.viewport(1440, 900)                                           # the drawn window's size
    guide = await attach_guide(page)                                         # the guide selected
    await person.key("q", CTRL); await until(page, MANAGER, 5.0); await asyncio.sleep(0.6)  # the manager, list keys
    seen["from"] = await page.eval(KEYS)                                     # where the keys are
    await page.eval(SENT); await page.eval(TAKE)                             # recorded from now on
    mark = (await marks(person))[0]["centre"]                                # the top bar's mark
    await (await person.front()).mouse(*mark)                                # a real press
    seen["about"] = await opened(page)                                       # A1
    await asyncio.sleep(0.4)
    seen["sent"] = await page.eval(TAKE)                                     # one `about`
    await person.shot("about-01-opened-by-the-mark")
    seen["placeholders"] = await page.eval(PLACEHOLDERS)                     # A2
    seen["roles"] = [await page.eval(f"{ROLE}('dim')")]
    if seen["placeholders"]:                                                 # one to press
        await (await person.front()).mouse(*seen["placeholders"][0][4:6]); await asyncio.sleep(0.6)
    seen["placeholder_press"] = [await page.eval(TAKE), await page.eval(ABOUT_OPEN)]  # nothing sent, still open
    await person.key("Escape")                                               # A3
    seen["closed"] = [bool(await until(page, "document.getElementById('panel').hidden", 5.0))]
    await asyncio.sleep(0.4); seen["closed"].append(await page.eval(KEYS))   # the keys back in the list
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")
    await until(page, HELP_OPEN, 5.0); await asyncio.sleep(0.6)
    seen["help"] = await page.eval(HELP_LINE)                                # A4
    await person.shot("about-02-help-line")
    if seen["help"]:                                                         # one to press
        await (await person.front()).mouse(*seen["help"]["centre"])          # a real press on the line
    seen["from_help"] = [bool(await opened(page)), await page.eval(HELP_OPEN)]  # About open, help closed
    other = await page.eval(f"window.__ade.state().rows.find((r) => r.key !== {json.dumps(guide)}).key")
    await click_row(person, other)                                           # A5: another row
    seen["row"] = await until(page, f"window.__ade.state().view.selected === {json.dumps(other)} && "
                                    f"[document.getElementById('panel').hidden, !document.querySelector('.panel-about')]", 5.0)
    return seen                                                              # for the assertions


def test_about_opened_by_the_mark_says_the_products_own_words(tmp_path, request):
    """A1–A5: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (A1): a panel of made-up words, a version not the project's, rows in another order, a wordmark with no
    # name for a screen reader, or more than one read per opening.
    assert seen["about"]["title"] == "About" and seen["about"]["wordmark"] == "HAIDES"
    assert seen["about"]["rows"] == [["version", VERSION], ["creator", "Asynchronousx"],  # product.json's maintainer
                                     ["repository", "https://github.com/Asynchronousx/HAIDES"], ["licence", "AGPL-3.0-only"],
                                     ["", "HAIDES is an independent open-source project. It is not affiliated "
                                      "with, endorsed by or sponsored by the makers of the coding CLIs it runs. Claude "
                                      "and Claude Code are trademarks of Anthropic, PBC; the names of the other CLIs "
                                      "belong to their makers."]]
    assert seen["about"]["foot"] == "esc close" and seen["sent"] == [["about", {}]]
    # Catches (A2): a real value drawn as a placeholder (dim and dashed) now that every field is named, or a panel
    # that sends something or closes while it is read.
    assert seen["placeholders"] == []                                        # none left: the maintainer is named
    assert seen["placeholder_press"] == [[], True]                           # nothing sent, still open
    # Catches (A3): an Esc that leaves the panel open, or keys handed to the terminal instead of the list.
    assert seen["closed"] == [True, "list"]
    # Catches (A4): the line inside the key list (one row of the map lost from view, or counted as a chord), its mark
    # at another size, other words, help's blocks changed, or a press that leaves help open.
    h = seen["help"]                                                         # as drawn
    assert (h["before"], h["after"], h["inKeys"], h["mark"], h["role"]) == ("Keys", True, False, [16, 16], "button")
    assert h["words"] == "about HAIDES: version, creator, repository, licence"
    # (`c`, the menu of the CLIs, is not listed: this window has one account, where that key does nothing.)
    assert h["keys"] == h["chords"] and h["heads"] == ["Keys", "The dot", "Limits", "Commands"]
    assert seen["from_help"] == [True, False]
    # Catches (A5): About left open over the session another row asks for.
    assert seen["row"] == [True, True]
