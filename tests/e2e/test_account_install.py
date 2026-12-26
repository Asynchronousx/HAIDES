"""How a CLI that is not on the computer is got, in the form that adds one (`js/account_install`), in headless Chrome on the
fake app: what the backend would answer is made up here, so that no CLI is installed. Its own lines are in `ade/clis`.

I1. Under the act, for each CLI that is not here: its name with the link to its maker's page, then its maker's install
    line, whole, with a copy; one with no line for this system has the link alone. An address longer than the box goes
    on after a «/», never inside a name. A press copies the line as it is and shows a check for a moment; ↓ ↑ reach
    both lines, ↵ presses. Nothing is run.
I2. While the form is open the computer is looked at again every 3 s; one that came is a button by itself, chosen when
    the form was opened for it, and what was typed stays. The form left: no look any more.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_account_install.py [--shots DIR]
"""
import asyncio                                                               # the clock of the looks
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, SENT, RECORD, holds, opened, press, shut  # the box
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE, GUIDE = ("whole", "tests.fakes.clis.one_account"), "0000000d"           # the scene; a row that attaches
LINE = "curl -fsSL https://one.example/a-rather-long-folder/install.sh | sh"  # made up, wider than the box
PAGE = "https://one.example/install"                                         # as made up
TOLD = """(() => { const f = window.fetch, at = (cli, label, more) => ({cli, label, program: cli, several: true, added: false,
    called: label, letter: label[0], ...more});
  window.__here = false; window.__looks = []; window.__opened = [];
  navigator.clipboard.writeText = (text) => { window.__copied = text; return Promise.resolve(); };
  window.fetch = (url, opts) => { const b = JSON.parse((opts && opts.body) || 'null');
    const say = (result) => Promise.resolve(new Response(JSON.stringify({ok: true, result})));
    if (b?.name === 'open-link') { window.__opened.push(b.args.text); return say({problem: null}); }
    if (b?.name !== 'accounts') return f(url, opts);
    window.__looks.push(performance.now());
    return say({accounts: [], unusable: [], addable: [at('claude', 'Claude Code', {found: true, added: true}),
      at('one', 'One', {found: window.__here, install: '%s', page: '%s'}), at('two', 'Two', {found: Boolean(window.__both), page: '%s'})]}); };
  return 1; })()""" % (LINE, PAGE, PAGE + "/two")                            # one with a line, one with its page alone
MARK = "document.querySelector('#tb-menu .install .icon').dataset.icon"      # the copy, or the check
CUT = """[...document.querySelectorAll('#tb-menu .install .word')].flatMap((w) => [...w.childNodes].filter((n) => n.nodeType === 3)
  .map((n) => { const r = document.createRange(); r.selectNodeContents(n);
    return [n.data, new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size]; }))"""  # each part, on how many lines
WHOLE = """(() => { const box = document.querySelector('#tb-menu').getBoundingClientRect(), at = (e) => e.getBoundingClientRect();
  return [...document.querySelectorAll('#tb-menu .install, #tb-menu .install *')].filter((e) => e.getClientRects().length).every((e) => at(e).right <= box.right && at(e).left >= box.left)
    && document.querySelector('#tb-menu').scrollWidth <= document.querySelector('#tb-menu').clientWidth; })()"""  # in it


async def form(person) -> None:
    """The form, by the last line of the box."""
    await opened(person, "head signed in"); await press(person, "#tb-menu .tb-menu-line", "Add a CLI…")
    await until(person.page, f"((b) => b && b.role === 'dialog')({BOX})", 10.0)


async def copied(person, _app) -> dict:
    """I1."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.eval(TOLD); await page.eval(RECORD); await form(person); await settle(0.4)
    seen["box"], seen["whole"] = await page.eval(BOX), await page.eval(WHOLE); await person.shot("account-install")
    seen["parts"] = await page.eval(CUT)
    await press(person, "#tb-menu .install", LINE); await until(page, "!!window.__copied"); await settle(0.2)
    seen["copied"] = [await page.eval("window.__copied"), await page.eval(MARK)]; await person.shot("account-install-copied")
    await settle(1.8); seen["back"] = await page.eval(MARK)
    await page.eval("(window.__copied = '', 1)"); seen["keys"] = []
    for _ in range(3):                                                       # on from the line: the second CLI's page, …
        await person.key("ArrowDown"); await settle(0.2); seen["keys"].append((await page.eval(BOX))["lit"])
    while (await page.eval(BOX))["lit"] != [LINE]:                           # back up to the line
        await person.key("ArrowUp"); await settle(0.1)
    await person.key("Enter"); await settle(0.3); seen["by key"] = await page.eval("window.__copied")
    await person.key("ArrowUp"); await person.key("Enter"); await settle(0.3); seen["opened"] = await page.eval("window.__opened")
    seen["sent"] = [name for name, _ in await page.eval(SENT)]
    return seen


def test_a_cli_that_is_not_here_has_its_makers_line_to_copy_and_page_to_open(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, ONE, copied)
    print(json.dumps(seen, ensure_ascii=False))
    lines = seen["box"]["lines"]
    # Catches: a line cut or changed on its way, one for a CLI that has none, a box that grows sideways.
    assert [one for one in lines if one.startswith("line ")][1:] == ["line One | its page", f"line {LINE}", "line Two | its page"], lines
    assert seen["whole"] is True and seen["copied"] == [LINE, "check"] and seen["back"] == "copy"
    # Catches: an address that ends its line inside «install.sh», read as two words.
    assert ["https://one.example/", 1] in seen["parts"] and all(rows == 1 for _part, rows in seen["parts"]), seen["parts"]
    # Catches: a line the keys do not reach, a press that runs anything.
    assert seen["by key"] == LINE and seen["opened"] == [PAGE], seen
    assert set(seen["sent"]) <= {"account", "accounts", "open-link"}, seen["sent"]


async def looked(person, _app) -> dict:
    """I2."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.eval(TOLD)
    await page.eval("import('./js/accounts_menu.js').then((menu) => { menu.offer('one'); return 1; })")  # as a sign does
    await holds(page, "clis"); await settle(0.4); seen["lit"] = (await page.eval(BOX))["lit"]
    await press(person, "#tb-menu .choice-btn", "Claude Code"); await holds(page, "name"); await person.type("ab"); await settle(0.2)
    await until(page, "window.__looks.length >= 3", 10.0)
    seen["typed"] = (await page.eval(BOX))["lines"]
    await page.eval("(window.__here = true, 1)")                             # installed meanwhile
    seen["came"] = (await until(page, f"((b) => b.lines.some((one) => one.includes('*One')) && b)({BOX})", 5.0))["lines"]
    await press(person, "#tb-menu .choice-btn", "Claude Code"); await settle(0.3); looks = await page.eval("window.__looks.length")
    await until(page, f"window.__looks.length > {looks}", 5.0); await settle(0.3)
    await page.eval("(window.__both = true, 1)")                             # another one, installed later
    seen["stays"] = (await until(page, f"((b) => b.lines.some((one) => one.endsWith('One, Two')) && b)({BOX})", 5.0))["lines"]
    seen["gaps"] = await page.eval("window.__looks.slice(1).map((at, i) => Math.round(at - window.__looks[i]))")
    await person.key("Escape"); await shut(page); looks = await page.eval("window.__looks.length"); await asyncio.sleep(4)
    seen["after"] = await page.eval("window.__looks.length") - looks
    return seen


def test_one_that_was_installed_meanwhile_appears_by_itself(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, ONE, looked)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["lit"] == [LINE]                                             # Catches: a form that opens on another CLI
    assert "name [ab]" in seen["typed"], seen["typed"]                       # Catches: a look that empties the field
    # Catches: one that waits for a restart, or that is offered under the one the person chose before.
    assert any(one == "clis Claude Code, *One" for one in seen["came"]) and f"line {LINE}" not in seen["came"], seen["came"]
    assert "clis *Claude Code, One, Two" in seen["stays"] and "name [ab]" in seen["stays"], seen["stays"]
    assert min(seen["gaps"]) >= 2900 and seen["after"] == 0, (seen["gaps"], seen["after"])  # Catches: a poll that stays
