"""New session's past conversations, in headless Chrome at 1440×900 on the fake app with the scene `resume`: one line
under the box, «or resume one», says how many there are, folded at every opening; opened, the chosen folder's
conversations stand under it, newest first, each with the sign of its CLI, with «Sessions» off too, the hidden one
marked, the refused one counted in the dim line; another folder chosen asks again; a press on a row sends one `resume`
with that id and that folder, the panel closes and the conversation's row is in the list, selected and attached; a hidden
one's pick restores it (the history's path); by the keys: Tab to the line, ↵ opens it, ↓ enters the rows and ↑ leaves
them for the line. An answer that comes once the panel was closed and opened anew leaves the new one, its prompt and its
keys alone. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_resume.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW as PANEL, holds, press_folder     # New session, as it is drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.resume import BOOKS, GARDEN, KEPT, LINKED, NEW, OLD, PAST, TWICE  # the scene's conversations

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """[...document.querySelectorAll('#panel .panel-resume .history-row')].map((r) => [r.dataset.sid,
  r.querySelector('.history-line').innerText.replace(/\\s+/g, ' ').trim(), r.querySelector('.history-sub').textContent,
  r.querySelector('.history-acts').textContent, r.classList.contains('chosen'),
  (s => !!s && s.getClientRects().length > 0)(r.querySelector('.cli-sign'))])"""  # each row as drawn
BLOCK = """(b => b ? [!b.hidden, [...b.querySelectorAll('.field-head > *')].map((e) => e.textContent),
  (n => n.hidden ? null : n.textContent)(b.querySelector('.resume-note'))] : null)(
  document.querySelector('#panel .panel-resume'))"""                        # drawn, its head, its dim line
OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
SELECTED = """(s => { const r = s.rows.find((x) => x.key === s.view.selected); return r ? [r.key, r.session_id,
  s.terminal.kind] : [s.view.selected, null, s.terminal.kind]; })(window.__ade.state())"""  # the selection, as pushed
SIDS = f"{ROWS}.map((r) => r[0])"                                            # the rows' conversations


async def open_panel(person, first: str) -> str:
    """`+`: the panel, its line pressed, the first past conversation `first`; what the line said, folded."""
    page = person.page                                                       # the page
    await page.eval(OPEN_NEW)                                                # opened
    said = (await holds(page, "p.resume !== ''", 10.0))["resume"]            # answered: how many there are
    assert await page.eval("document.querySelector('#panel .resume-fold').hidden")  # Catches: rows nobody asked for
    await click(person, "#panel .resume-line")                               # a real press
    await until(page, f"({SIDS})[0] === {json.dumps(first)}", 10.0)          # drawn under it
    return said


async def press_row(person, sid: str) -> None:
    """A real press on the row of `sid`, scrolled to."""
    await person.page.eval(f"document.querySelector('#panel .history-row[data-sid=\"{sid}\"]').scrollIntoView({{block: 'center'}})")
    await click(person, f'#panel .panel-resume .history-row[data-sid="{sid}"]')


async def checks(person, _app) -> dict:
    """Listed, another folder, back; a press resumes; a hidden one's press restores; the keys through the rows."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)                                                    # every command and its arguments
    seen["line"] = [await open_panel(person, NEW)]                           # the garden first (two rows there)
    seen["block"], seen["rows"] = await page.eval(BLOCK), await page.eval(ROWS)
    await person.shot("resume-01-garden")
    await command(page, "setting", {"name": "sessions", "value": "off"}); await settle(0.4)  # the list draws no sign
    await press_folder(person, "~/books")                                    # another folder
    await until(page, f"JSON.stringify({SIDS}) === {json.dumps(json.dumps([PAST]))}", 10.0)
    seen["books"] = [await page.eval(ROWS), await page.eval(BLOCK)]
    seen["line"].append((await page.eval(PANEL))["resume"])                  # the line follows
    await person.shot("resume-02-books")
    await press_folder(person, "~/garden")                                   # the garden again
    await until(page, f"({SIDS}).length === 5", 10.0)
    await page.eval(TAKE)                                                    # nothing recorded before the press
    await press_row(person, TWICE)                                           # resume it
    await until(page, "document.getElementById('panel').hidden", 15.0)      # the panel closes once it is listed
    await until(page, f"({SELECTED})[1] === {json.dumps(TWICE)}", 10.0)      # its row selected
    seen["pick"] = [[c for c in await page.eval(TAKE) if c[0] in ("resume", "restore", "start")],
                    await page.eval(SELECTED)]                               # what was sent; the selection
    await until(page, f"({SELECTED})[2] === 'attach'", 10.0)                 # attached
    seen["line"].append(await open_panel(person, NEW))                       # again: the resumed one is held now
    seen["after"] = await page.eval(SIDS)
    await page.eval(TAKE)
    await press_row(person, KEPT)                                            # the hidden one
    await until(page, "document.getElementById('panel').hidden", 15.0)
    await until(page, f"({SELECTED})[1] === {json.dumps(KEPT)}", 15.0)       # restored, then woken: its row selected
    seen["kept"] = [c for c in await page.eval(TAKE) if c[0] in ("resume", "restore", "start")]
    seen["keys"] = await keys(person)
    return seen


async def keys(person) -> list:
    """The books chosen, then `~/garden` typed in the list of `in` (the home's spelling). Tab to the line, ↵, ↓ into the
    rows, ↓ the second, ↑ ↑ back to the line; ↓ and Esc in the rows closes the panel."""
    page = person.page                                                       # the page
    await page.eval(OPEN_NEW); await holds(page, "p.focus === 'new-first-prompt'")  # the panel, the prompt focused
    await press_folder(person, "~/books")
    await click(person, "#panel .choice-fold[data-row=in]"); await holds(page, "p.open === 'in'")
    await person.type("~/garden"); await holds(page, "p.dim.includes('~/garden')")  # a whole folder, by the home's link
    await person.key("Enter"); await holds(page, "p.open === null && p.folder === '~/garden' && p.resume.includes('3 here')", 10.0)
    for _ in range(3):                                                       # model, the start, the line
        await person.key("Tab")
    got = [(await page.eval(PANEL))["focus"].split(" ")[0]]                  # where the keys are, step by step
    await person.key("Enter")                                                # opened
    await until(page, f"({SIDS})[0] === {json.dumps(NEW)}", 10.0)            # those of the typed folder
    for n, key in enumerate(("ArrowDown", "ArrowDown", "ArrowUp", "ArrowUp")):  # rows, second, first, the line
        await person.key(key); await settle(0.25)
        lit = [r[4] for r in await page.eval(ROWS)]                          # the highlighted row
        got.append([(await page.eval(PANEL))["focus"].split(" ")[0], lit.index(True) if True in lit else -1])
        if n == 1:                                                           # the second row highlighted
            await person.shot("resume-03-keys")                              # the panel's chosen rule on it
    await person.key("ArrowDown"); await settle(0.25)                        # into the rows again
    await person.key("Escape"); await settle(0.3)                            # Esc there
    got.append(await page.eval("document.getElementById('panel').hidden"))   # the panel closed
    return got


def test_the_panel_lists_a_folders_past_conversations_and_a_press_resumes_one(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("resume",), checks)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no block, its words wrong, the refused file not said.
    assert seen["block"] == [True, ["Resume a conversation", "started in this folder"], "1 could not be read"]
    # Catches: a line that says another number than the rows, that of the last folder, or one that is now in the list.
    assert seen["line"] == ["or resume one5 here", "or resume one1 here", "or resume one4 here"]
    # Catches: a conversation without the sign of its CLI (the last value of a row), with «Sessions» off too; one that
    # a row holds offered, another folder's, a subagent's, one with no prompt, one listed twice, the link's spelling missed, the order not newest first, the hidden one not marked, a made-up time.
    assert seen["rows"] == [
        [NEW, "4a90d3e7 · garden · 2h ago", "made-up newest question about pruning the apple trees before the frost",
         "↵ resume", False, True],
        [LINKED, "c2a85e70 · garden · 4h ago", "made-up question asked through the home's link", "↵ resume", False, True],
        [TWICE, "9d4f6a13 · garden · 5h ago", "made-up question about the greenhouse, moved once", "↵ resume", False, True],
        [KEPT, "made-up compost notes · garden · 10h ago · hidden", "made-up question about the compost, hidden later",
         "↵ resume", False, True],
        [OLD, "5e0b7d21 · garden · 11h ago", "made-up question about the watering schedule of the beds", "↵ resume",
         False, True]]
    # Catches: a block that keeps the last folder's rows; the refused file left unsaid for another folder (nobody can
    # tell which folder it was started in).
    assert seen["books"] == [[[PAST, "3b7e5f92 · books · 1h ago", "made-up question about the ledger's March totals",
                               "↵ resume", False, True]], [True, ["Resume a conversation", "started in this folder"],
                                                     "1 could not be read"]]
    # Catches: a press that sends another id or folder, two commands, a start, or a row not selected and attached.
    assert seen["pick"][0] == [["resume", {"session_id": TWICE, "folder": GARDEN}]]
    assert seen["pick"][1][1] == TWICE and seen["pick"][1][0].startswith("0000e0")  # the row the resume listed
    # Catches: the resumed conversation offered again while its row runs.
    assert TWICE not in seen["after"] and seen["after"][0] == NEW
    # Catches: a hidden one resumed by a second path instead of the history's restore (the backend decides).
    assert seen["kept"] == [["resume", {"session_id": KEPT, "folder": GARDEN}]]
    # Catches: a line that Tab passes, rows that ↓ cannot reach from it or ↑ cannot leave, or Esc doing anything else.
    assert seen["keys"] == ["resume-line", ["resume-list", 0], ["resume-list", 1], ["resume-list", 0],
                            ["resume-line", -1], True]
    assert BOOKS.endswith("/books")                                          # the scene's second folder


SLOW = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  if (!String((opts && opts.body) || '').includes('"name":"resume"')) return f(url, opts);
  window.fetch = f; return new Promise((done) => setTimeout(() => done(f(url, opts)), 2000)); }; return 1; })()"""  # once
CLOSED = "document.getElementById('panel').hidden"                           # the centre is back
WORDS = "please stop the server and show me the steps"                      # letters of the list's keys among them


async def late(person, _app) -> dict:
    """A conversation picked, Esc before it is there, New session again, a prompt typed while the answer comes."""
    page = person.page
    await unfolded(person); await page.eval(SENT); await open_panel(person, NEW)
    await page.eval(SLOW); await press_row(person, TWICE); await settle(0.3)
    await person.key("Escape"); await until(page, CLOSED)                    # not that one
    await page.eval(OPEN_NEW); await until(page, f"!({CLOSED})"); await settle(0.4); await page.eval(TAKE)
    for letter in WORDS:                                                     # at a usual pace
        await person.type(letter); await settle(0.07)
    await until(page, "window.__args.length > 0 || window.__ade.state().view.selected !== null", 5.0); await settle(0.5)
    return {"text": await page.eval("(document.querySelector('#panel .first-prompt') || {}).value ?? null"),
            "acts": [name for name, _ in await page.eval(TAKE) if name in ("stop", "hide", "restart", "start")]}


def test_a_late_answer_leaves_the_next_panel_alone(tmp_path, request):
    """The conversation is in the list, and the prompt goes on being typed."""
    # Catches: a panel that closes under the hand, the rest of its prompt typed into the conversation picked before.
    assert run_pair(tmp_path, request, ("resume",), late) == {"text": WORDS, "acts": []}
