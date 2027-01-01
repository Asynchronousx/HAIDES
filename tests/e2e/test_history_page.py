"""The history, a panel of its own («the history panel that shouldnt be in the new
session but on a separate one»), in headless Chrome at 1440×900 on the fake app with the scene
`hidden`: opened by `h` and by its control in the Sessions head (lit while open), the hidden sessions the last hidden
first, `name · folder · since` and the first prompt cut at 80; as many whole rows as the panel's height allows, never
fewer than five, the rest under `… n more`; on open the keys in the list, its first row highlighted, ↑ held there;
↵ restores the highlighted row and sends no `start`, the panel closed and the keys to the session; a row's forget
control pressed twice sends `forget`, also with a push between the presses, the highlight then on the row that took
its place; Esc cancels a pending press, then closes the panel and gives the keys to the list; Tab does nothing; with
none hidden, one dim line. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_history_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hidden import GONE, HELD, LONG_PROMPT, sid           # the scene's hidden sessions

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """[...document.querySelectorAll('#panel .history-row')].map((r) => [r.dataset.sid,
  r.querySelector('.history-line').innerText.replace(/\\s+/g, ' ').trim(),
  r.querySelector('.history-sub').textContent, r.classList.contains('chosen')])"""  # each row as drawn
IN_SIGHT = """(l => { const b = l.querySelector('.list-body').getBoundingClientRect(); return [...l.querySelectorAll(
  '.history-row')].filter((r) => { const x = r.getBoundingClientRect(); return x.height > 0 && !r.hidden
  && x.top >= b.top - 0.5 && x.bottom <= b.bottom + 0.5; }).length; })(document.querySelector('#panel .history-list'))"""
MORE = "(m => m && !m.hidden ? m.textContent : null)(document.querySelector('#panel .panel-history > .list-more'))"
WHERE = """(() => { const a = document.activeElement; if (!a) return null; if (a.closest('#term')) return 'terminal';
  if (a.closest('#sessions')) return 'list'; if (a.closest('#panel')) return a.className.split(' ')[0];
  return a.id || a.tagName; })()"""
PANEL = "(p => p.hidden ? null : document.getElementById('pane').dataset.panel || null)(document.getElementById('panel'))"
CONTROL = """(c => c ? [c.title, c.classList.contains('on'), [...c.parentElement.children].indexOf(c)
  - [...c.parentElement.children].indexOf(c.parentElement.querySelector('.pencil'))] : null)(
  document.querySelector('#sessions .section-head .history-ctl'))"""        # its words, lit, its place after the pencil
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # as the reserved chord does


async def open_by_h(person) -> None:
    """The focus in the list, `h` typed: the panel, its history answered."""
    await person.page.eval(TO_LIST); await settle(0.3)                       # the list's keys
    await (await person.front()).key("h", text="h")                          # the key map's `h`
    await until(person.page, "document.querySelectorAll('#panel .history-row').length > 0", 10.0)
    await settle(0.4)                                                        # fitted


async def keys_and_restore(person) -> dict:
    """On open: the keys in the list, the first highlighted; ↑ held; Tab nothing; ↓, ↵ restores the second."""
    page, seen = person.page, {}                                             # the page; per case
    seen["open"] = [await page.eval(WHERE), [r[3] for r in await page.eval(ROWS)][:2], await page.eval(CONTROL)]
    await person.key("ArrowUp"); await settle(0.2)                           # held on the first
    await person.key("Tab"); await settle(0.2); await person.key("Tab", SHIFT); await settle(0.2)  # nothing
    seen["held"] = [[r[3] for r in await page.eval(ROWS)][:2], await page.eval(WHERE), await page.eval(PANEL)]
    await page.eval(TAKE)
    await page.eval("(window.__focus = [], document.addEventListener('ade:focus', (e) => window.__focus.push(e.detail)), 1)")
    await person.key("ArrowDown"); await settle(0.2)                         # the second
    await person.key("Enter")                                                # restore it
    await until(page, "document.getElementById('panel').hidden", 10.0)      # the panel closes
    await settle(0.5)
    sent = await page.eval(TAKE)
    seen["restore"] = [[n for n, _a in sent], [a for n, a in sent if n == "restore"],
                       await page.eval("window.__ade.state().view.selected"),
                       await page.eval("window.__ade.state().rows.map((r) => r.key)"), await page.eval("window.__focus"),
                       await page.eval(CONTROL)]                         # the focus asked for: the session's
    return seen


async def forget_and_esc(person) -> dict:
    """From the list's keys: the control of a row pressed twice with a push between; then Esc with a press pending, and
    again."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval(TO_LIST); await settle(0.3)                              # not the session's just restored: here it has
                                                                             # no terminal that Esc could give them back to
    await page.eval("document.querySelector('#sessions .section-head .history-ctl').click()")  # its control
    await until(page, "document.querySelectorAll('#panel .history-row').length > 0", 10.0); await settle(0.4)
    seen["by_control"] = [await page.eval(PANEL), await page.eval(CONTROL)]
    target = sid(GONE[1])                                                    # another row
    await person.key("ArrowDown"); await settle(0.2)                         # the highlight on the second row
    index = [r[0] for r in await page.eval(ROWS)].index(target)              # its place
    forget = f'#panel .history-row[data-sid="{target}"] .history-trash'      # its control
    await page.eval(f"document.querySelector('{forget}').click()"); await settle(0.3)  # a first press
    seen["armed"] = [r[2] for r in await page.eval(ROWS) if r[0] == target]
    await person.shot("history-02-armed")
    await command(page, "collapse", {"section": "files", "collapsed": True})  # a push between the presses
    await settle(0.6)
    await page.eval(f"document.querySelector('{forget}').click()"); await settle(0.8)  # the second
    rows = await page.eval(ROWS)                                             # after it
    seen["forget"] = [[n for n, _a in await page.eval(TAKE) if n not in ("collapse", "history")],
                      target in [r[0] for r in rows], [r[0] for r in rows if r[3]], [rows[index][0]] if index < len(rows) else [],
                      await page.eval(WHERE)]                                # the highlight where the row was
    await page.eval(f"document.querySelector('#panel .history-row .history-trash').click()"); await settle(0.3)
    await person.key("Escape"); await settle(0.3)                            # the pending press only
    seen["esc_pending"] = [await page.eval(PANEL), "again to forget · esc cancel" in [r[2] for r in await page.eval(ROWS)]]
    await person.key("Escape"); await settle(0.4)                            # then the panel
    seen["esc"] = [await page.eval(PANEL), await page.eval(WHERE), await page.eval(CONTROL)]
    return seen


async def checks(person, _app) -> dict:
    """The panel at 1440×900 with the scene's history; at a short window; keys, restore, forget, Esc."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)                                                    # every command and its arguments
    await open_by_h(person)
    seen["rows"] = await page.eval(ROWS)                                     # as drawn
    seen["sight"] = [await page.eval(IN_SIGHT), await page.eval(MORE)]       # every row fits at 900
    await person.shot("history-01-panel")
    await page.viewport(1440, 560); await settle(0.8)                        # a short window
    seen["short"] = [await page.eval(IN_SIGHT), await page.eval(MORE)]       # never fewer than five
    await page.viewport(1440, 900); await settle(0.6)
    seen["keys"] = await keys_and_restore(person)
    seen["act"] = await forget_and_esc(person)
    return seen


def test_the_history_is_a_panel_that_lists_restores_and_forgets_with_its_own_keys(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden",), checks)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rows = seen["rows"]                                                      # as drawn
    # Catches: the history in another order, its words, a prompt over 80 characters.
    assert [r[0] for r in rows] == [sid(HELD)] + [sid(k) for k in GONE]      # the last hidden first
    assert rows[0][1] == f"made-up {HELD} · garden · 1m ago" and rows[1][1].endswith("· garden · 1h ago")
    assert rows[1][2] == LONG_PROMPT[:79].rstrip() + "…" and rows[2][2] == f"made-up first prompt of {GONE[1]}"
    # Catches: rows cut by a fixed five where the panel has room, or fewer than five in a short window.
    assert seen["sight"] == [len(rows), None] and seen["short"] == [5, f"… {len(rows) - 5} more"]
    # Catches: the panel opened without the keys or a highlight, ↑ leaving it, Tab taking the focus out.
    title = "History: the hidden sessions (h)"
    assert seen["keys"]["open"] == ["history-list", [True, False], [title, True, 1]]
    assert seen["keys"]["held"] == [[True, False], "history-list", "history"]
    # Catches: ↵ starting a session, a restored row not selected at its place, the keys left in the panel.
    restore = seen["keys"]["restore"]
    assert restore[0] == ["restore"] and restore[1] == [{"session_id": sid(GONE[0])}] and restore[2] == GONE[0]
    assert GONE[0] in restore[3] and restore[4] == ["terminal"] and restore[5] == [title, False, 1]  # as a panel's
                                                                             # close after a restore asked before
    # Catches: a pending press cancelled by a push, the entry left, the highlight lost after a forget.
    act = seen["act"]
    assert act["by_control"] == ["history", [title, True, 1]] and act["armed"] == ["again to forget · esc cancel"]
    assert act["forget"][0] == ["forget"] and act["forget"][1] is False and act["forget"][2] == act["forget"][3]
    assert act["forget"][4] == "history-list"
    # Catches: Esc that closes with a press pending, or that leaves the keys nowhere.
    assert act["esc_pending"] == ["history", False] and act["esc"] == [None, "list", [title, False, 1]]


async def none_hidden(person, _app) -> dict:
    """The panel with nothing hidden: one dim line, no list."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await page.eval(TO_LIST); await settle(0.3)
    await (await person.front()).key("h", text="h")                          # the panel
    await until(page, "!!document.querySelector('#panel .history-empty') && "
                      "!document.querySelector('#panel .history-empty').hidden && "
                      "document.querySelector('#panel .history-list').hidden", 10.0)  # the history's answer came
    return {"empty": await page.eval("document.querySelector('#panel .history-empty').textContent"),
            "list": await page.eval("document.querySelector('#panel .history-list').hidden"),
            "new": await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), "
                                   "!!document.querySelector('#panel .history-list, #panel .panel-history'))")}


def test_with_nothing_hidden_the_history_is_one_dim_line(tmp_path, request):
    """The scene `waits` hides nothing; the new-session panel holds no history any more."""
    seen = run_pair(tmp_path, request, ("waits",), none_hidden)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: an empty list drawn as nothing (no word of the history), a list frame with no row, or the history
    # still mounted under the new-session panel.
    assert seen == {"empty": "nothing hidden: a hidden session waits here", "list": True, "new": False}
