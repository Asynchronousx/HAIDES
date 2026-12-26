"""Whose the session in front is, said once in the line over it (`js/whose`, clis.css), on the fake app with thirty
sessions on six accounts of five coding CLIs (`tests.fakes.clis.five_accounts` after `whole`), then with the page told
of other accounts (a state pushed inside the page), then with one account.

1. In front: the CLI's sign, its name and the account, dim, right before the marks, 34 px before the first control; the
   CLI's name alone where it has one account. The whole of it is its hint. It takes a press only where another account
   can go on with the session (`tests/e2e/test_change_account.py`); elsewhere nothing in it does.
2. The short form, the sign and one word cut after 12 letters: in a window under 1000 px, and where the session's name
   would keep fewer than 12 letters. A reader hears the whole. Where the line is full (the file pane open) none of it is
   drawn, or the sign alone where it takes a press and has the room, and the tabs stand as they do without it. A mark
   that comes (`#marks`) is never cut for it.
3. With one CLI the account's word alone, without a sign; so with the signs switched off, which leaves the words as they
   are. Nothing while a panel or a view has the pane, while no session is in front, or for an account that left.
4. One account: the line has the parts it always had.
5. Another account's session comes in front while the session stands alone: the word is in the line over it once that is
   there, and never in the top bar, where the marks are meanwhile.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_whose.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.mark_page import NOTICE                                        # what the mark says
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_row_hover import VARS, channels, hexed                   # the palette as pushed; colours as bytes
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX = ("whole", "tests.fakes.clis.five_accounts")                            # the scenes, in this order
GUIDE, FRONT = "0000000d", ("codex/00000007", "claude@work/00000004", "your-cli/00000005")  # a session of each kind
LINE = """(() => { const own = (e) => e && e.getClientRects().length ? e : null;
  const find = (s) => own(document.querySelector(s));
  const box = (e) => { if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.right]; };
  const e = find('#whose'), word = e && own(e.querySelector('.whose-word')), css = e && getComputedStyle(e);
  return {at: box(e), text: e && [...e.children].filter(own).map((one) => one.textContent).join(''), hint: e && e.title,
    sign: !!e && !!e.querySelector('.cli-sign'), cut: !!word && word.scrollWidth > word.clientWidth,
    ink: css && css.color, cursor: css && css.cursor, said: e && e.getAttribute('aria-label'),
    after: e && e.nextElementSibling.id, ctl: box([...document.querySelectorAll('#controls .ctl')].find(own)), marks: box(find('#marks')),
    tabs: ['session', 'diff', 'shell'].map((t) => box(find('.tab-' + t))),
    there: !!document.getElementById('whose')}; })()"""                      # the element, the tabs, what is after it
PARTS = "[...document.querySelectorAll('#tabs > *')].map((e) => e.id || e.className)"  # the line, part by part
OPEN = "(document.querySelector('#files .tree-line[data-path=\"README.md\"]').click(), 1)"  # the file pane
PANEL = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # New session
TOLD = """(async (given) => { const { getState, setState } = await import('./js/store.js'), real = getState();
  setState({...real, ...given});
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  const seen = %s; setState(real); return seen; })""" % LINE                 # told of something else, for a moment
OFF = "(s => ({...s, values: {...s.values, cli_icon: 'off'}}))(window.__ade.state().settings)"  # without the signs
LONG = "the accounts of a big company"                                       # 29 letters
CLAUDE = {"id": "", "can": [], "label": "Claude Code", "cli": "claude", "name": "Claude Code", "letter": "C"}
WORK = {"id": "claude@work", "can": [], "label": "work", "cli": "claude", "account": "work"}  # a second one of its
CODEX = {"id": "codex", "can": [], "label": "Codex", "cli": "codex", "name": "Codex", "letter": "X", "account": ""}
DRIVING = {"outside": NOTICE}                                                # the mark that can stand there


async def of_six(person, _app) -> dict:
    """The line over a session of each kind; narrow; with the file pane, a panel, and other accounts told."""
    page, seen = person.page, {"front": []}
    await unfolded(person, GUIDE); await page.viewport(1280, 860); await settle(1)
    for key in (GUIDE, *FRONT):
        await command(page, "select", {"session": key})
        await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}"); await settle(0.4)
        seen["front"].append(await page.eval(LINE))
    seen["vars"] = await page.eval(VARS); await person.shot("whose-01-letter")
    await command(page, "select", {"session": GUIDE}); await settle(0.6)
    bare = await page.eval("(p => ({panels: {...p, artifacts: []}}))(window.__ade.state().panels)")  # with no page:
                                                                             # the room of a line without their word
    for width in (760, 1080, 999, 820):                                      # a control more in the line since «lead»
        await page.viewport(width, 860); await settle(0.5)
        seen[width] = await page.eval(f"{TOLD}({json.dumps(bare)})")
        seen[f"pages_{width}"] = await page.eval(LINE)                       # as it is: seven pages beside it
    await person.shot("whose-02-820")
    for value, name in (("off", "off_820"), ("several", "on_820")):              # «Sessions» in Settings
        await command(page, "setting", {"name": "cli_icon", "value": value}); await settle(0.5)
        seen[name] = await page.eval(f"{TOLD}({json.dumps(bare)})")
    named = [{**CLAUDE, "account": LONG}, WORK, CODEX]                       # a long name, in the narrow window
    await page.viewport(999, 860); await settle(0.5)
    seen["long"] = await page.eval(f"{TOLD}({json.dumps({**bare, 'sources': named})})")
    await page.viewport(1280, 860); await settle(0.5)
    told = {"long_wide": {"sources": named}, "one_cli": {"sources": [{**CLAUDE, "account": "personal"}, WORK]},
            "left": {"sources": [WORK, CODEX]}, "marks": {"driving": DRIVING}, "off": {"settings": await page.eval(OFF)}}
    for name, given in told.items():
        seen[name] = await page.eval(f"{TOLD}({json.dumps(given)})")
    view, terminal = await page.eval("[window.__ade.state().view, window.__ade.state().terminal]")
    seen["none"] = await page.eval(f"{TOLD}({json.dumps({'view': {**view, 'selected': None}})})")
    seen["view"] = await page.eval(f"{TOLD}({json.dumps({'terminal': {**terminal, 'kind': 'agents'}})})")
    await page.eval(PANEL); await until(page, "!!document.querySelector('.panel-new .choice-fold')")
    seen["panel"] = await page.eval(LINE); await page.eval("(document.querySelector('#panel .act.cancel').click(), 1)")
    await until(page, "!document.querySelector('#pane.panel-open')"); await settle()
    seen["back"] = await page.eval(LINE)
    await page.eval(OPEN); await until(page, "!!document.querySelector('#filepane .file-body')", 10); await settle(0.8)
    seen["file"] = await page.eval(LINE); await person.shot("whose-03-file")
    await page.eval("(document.getElementById('whose').style.display = 'none', 1)"); await settle(0.3)
    seen["without"] = await page.eval(LINE)
    return seen


def test_the_head_says_whose_the_session_in_front_is(tmp_path, request):
    """One page; each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, of_six)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    front = seen["front"]                                                    # Catches: another word than the one rule's
    assert [one["hint"] for one in front] == ["Claude Code · personal", "Codex", "Claude Code · work", "your-cli"]
    assert [one["text"] for one in front] == ["personal", "Codex", "work", "Yyour-cli"]  # after its sign
    pressed = "Claude Code, {}: change account"                              # two accounts of the first CLI, one of others
    assert [(one["cursor"], one["said"]) for one in front] == [
        ("pointer", pressed.format("personal")), ("auto", "Codex"), ("pointer", pressed.format("work")), ("auto", "your-cli")]
    for one in front:
        assert one["sign"] and one["after"] == "marks" and round(one["ctl"][0] - one["at"][1], 1) == 34
        assert hexed(channels(one["ink"])) == seen["vars"]["--dim"]
    # Catches: the CLI's name beside its sign in any window; a word cut that has room; a reader told the short form.
    assert seen[1080]["text"] == "personal"
    # Catches: the pages' word, or the session's name, that gives way before whose it is does, or that leaves the name
    # fewer than 12 letters.
    assert [seen[f"pages_{width}"]["text"] for width in (1080, 999, 820, 760)] == ["personal"] * 3 + [""]  # its sign alone
    wide = lambda one: one["tabs"][0][1] - one["tabs"][0][0]                 # the name's room; the whole name has 19
    assert min(wide(seen[f"pages_{width}"]) for width in (1080, 999, 820, 760)) >= wide(seen[1080]) * 12 / 19
    for width, word in ((999, "personal"), (820, "personal")):               # at 820 the Diff's numbers went first
        assert (seen[width]["text"], seen[width]["cut"], seen[width]["sign"]) == (word, False, True)
        assert seen[width]["said"] == pressed.format("personal")
    assert seen["long"]["text"] == "C" + LONG and seen["long"]["cut"] and not seen["long_wide"]["cut"]
    # Catches: an account named without the sign of its CLI, with one CLI on the computer (#719) or with «off» for the
    # list's rows in Settings; a line that moves for it.
    assert (seen["one_cli"]["text"], seen["one_cli"]["sign"]) == ("Cpersonal", True)  # a letter here
    assert (seen["off"]["text"], seen["off"]["sign"]) == ("personal", True) and seen["off"]["hint"] == front[0]["hint"]
    assert seen["off_820"] == seen["on_820"] == seen[820]
    assert round(seen["off"]["ctl"][0] - seen["off"]["at"][1], 1) == 34 and seen["off"]["tabs"] == front[0]["tabs"]
    # Catches: whose it was, left over nothing, a view, a panel's title, or an account that left.
    assert not any(seen[name]["there"] for name in ("none", "view", "left")) and seen["panel"]["at"] is None
    assert seen["back"] == front[0]                                          # the panel closed: as before
    assert seen["marks"]["marks"][1] <= seen["marks"]["ctl"][0] - 20 and seen["marks"]["text"] in ("personal", None)
    # Catches: a tab that gives way for it.
    assert seen["file"]["at"] is None and seen["file"]["tabs"] == seen["without"]["tabs"]


WHERE = """(e => !e ? null : [e.closest('#topbar') ? 'top bar' : e.closest('#tabs') ? 'line' : 'nowhere',
  e.nextElementSibling && e.nextElementSibling.id, e.getClientRects().length > 0])(document.getElementById('whose'))"""
ALONE = "document.getElementById('app').hasAttribute('data-alone')"          # nothing but the session


async def alone(person, _app) -> dict:
    """The session alone, another account's in front, then the rest back."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await command(page, "fold"); await until(page, ALONE)
    await command(page, "select", {"session": FRONT[0]})                     # as Ctrl+Tab brings it
    await until(page, f"window.__ade.state().view.selected === {FRONT[0]!r}"); await settle(0.5)
    seen["alone"] = await page.eval(WHERE)
    await command(page, "unfold"); await until(page, f"!{ALONE}"); await settle(0.5)
    seen["back"] = await page.eval(WHERE); await person.shot("whose-after-alone")
    return seen


def test_it_stands_in_its_line_though_it_came_with_the_session_alone(tmp_path, request):
    """Catches: the account's name in the top bar, beside Settings, until another session is chosen."""
    seen = run_pair(tmp_path, request, SIX, alone)
    assert seen == {"alone": ["line", "controls", False], "back": ["line", "marks", True]}, seen


async def of_one(person, _app) -> list:
    """One account: the line's parts."""
    await unfolded(person, GUIDE); await settle(1)
    return await person.page.eval(PARTS)


def test_with_one_account_the_line_is_what_it_was(tmp_path, request):
    """Catches: an element of several accounts in the window of one."""
    parts = run_pair(tmp_path, request, ("whole",), of_one)
    assert parts == ["ctl", "tab-row", "tab tab-pages", "pane-title", "spacer", "marks", "controls"]
