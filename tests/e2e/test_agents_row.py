"""The row that opens Claude Code's agent view in the pane, the last of what New session's line «or resume one» folds, in
headless Chrome at 1440×900 on the fake app with the scene `agents_row`, with and without the scene `elsewhere`
(sessions that run elsewhere) and with and without a past conversation in the folder: ↓ from the line and along the
sections reaches it and ↑ leaves it to the stop it came from; where there is nothing else the line names it; ↵ or a press
sends `agent-view` in the folder the panel shows, with the model and the effort it shows; the panel closes when the view
shows and not before; a refusal's words are drawn in the row's block and the panel stays; a start pressed while the view
is open closes the panel only when the launch shows; in a low window the keys bring the row into sight. No session is
started: the scene's pty draws a made-up view.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_agents_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import choose                                     # a real press on a model and an effort
from tests.e2e.new_session_page import NEW, holds, press_folder              # New session, as it is drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.resume_page import OPEN_NEW, said, to_line, unfold_resume, walk  # the line, and what it folds
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import BOOKS, GARDEN, GONE, PLAIN, VIEW_TEXT, WORKS  # the scene's facts

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HIDDEN = "document.getElementById('panel').hidden"                          # the panel closed
CLOSED = """(() => { if (!window.__closed) { window.__closed = []; new MutationObserver(() => {
  if (document.getElementById('panel').hidden) window.__closed.push(window.__ade.state().terminal.kind); }).observe(
  document.getElementById('panel'), {attributes: true, attributeFilter: ['hidden']}); } return 1; })()"""  # the pane's
                                                                             # kind each time the panel closes
END = """(() => { const f = document.querySelector('#panel .resume-fold'), all = [...f.children];
  const last = all[all.length - 1], shown = all.filter((e) => !e.hidden && e.getBoundingClientRect().height > 0);
  const over = shown.length > 1 ? shown[shown.length - 2] : document.querySelector('#panel .resume-line');
  const row = f.querySelector('.agents-row');
  return [last.className, shown[shown.length - 1] === last, row.getBoundingClientRect().top >= over.getBoundingClientRect().bottom,
    [...row.querySelectorAll('.agents-name, .agents-what, .agents-open')].map((e) => e.textContent)]; })()"""  # its end
SAID = "document.querySelector('#panel .agents-said').textContent"           # the row's words
KIND = "window.__ade.state().terminal.kind"                                  # what the pane runs
LIT = """(() => { const e = document.querySelector('#panel :is(.panel-resume .history-row, .elsewhere-row, .agents-row).chosen');
  if (!e) return null; const r = e.getBoundingClientRect(), p = document.getElementById('panel').getBoundingClientRect();
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return r.top >= p.top - 0.5 && r.bottom <= p.bottom + 0.5 && e.contains(hit); })()"""  # the lit row whole in sight
BEGIN = "(import('./js/panel_new.js').then((m) => m.begin({folder: %s, source: null})), 1)"  # as a row's menu hands one in


async def open_panel(person, words: str) -> None:
    """`+`: the panel, its line once it says `words`, pressed open."""
    await person.page.eval(OPEN_NEW)                                         # opened
    await said(person.page, words)                                           # every section has answered
    await unfold_resume(person)


async def folder(person, name: str, words: str) -> None:
    """A folder typed in the list of `in` and taken by ↵; the line then."""
    page = person.page
    await click(person, "#panel .choice-fold[data-row=in]"); await holds(page, "p.open === 'in'")
    await person.type(name); await holds(page, f"p.dim.includes({json.dumps(name)})")
    await person.key("Enter"); await holds(page, f"p.open === null && p.folder === {json.dumps(name)}")
    await said(page, words)


async def pressed(person, press) -> list:
    """`press()` run, then the panel closed and the view in the pane: the `agent-view` sent, and the pane's kind at the
    moment the panel closed."""
    page = person.page                                                       # the page
    await page.eval(TAKE)                                                    # nothing recorded before
    await press()                                                            # the press
    await until(page, HIDDEN, 10.0)                                          # the panel closed
    await until(page, f"{KIND} === 'agents'", 10.0)                          # the view in the pane
    return [[a for n, a in await page.eval(TAKE) if n == "agent-view"], (await page.eval("window.__closed"))[-1]]


async def with_elsewhere(person, _app) -> dict:
    """Three sessions elsewhere: the end, the chain with and without a past conversation, ↵ on the row, the view in the
    pane, then a start while it is open."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # the garden's session selected
    await page.eval(SENT); await page.eval(CLOSED)                           # every command; every close
    await open_panel(person, "2 here, 3 elsewhere")                          # the panel, on the garden
    seen["end"] = await page.eval(END)                                       # the end of what the line folds
    await person.shot("agents-row-01-panel-end")                            # the row under «elsewhere»
    await to_line(person)                                                    # the keys on the line
    seen["chain_past"] = await walk(person, ["ArrowDown"] * 6 + ["ArrowUp"])  # 2 + 3 rows, the row; ↑
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from «elsewhere»
    await open_panel(person, "2 here, 3 elsewhere")                          # again
    await folder(person, "~/plain", "3 elsewhere")                           # a folder with no past conversation
    await to_line(person)
    seen["chain_none"] = await walk(person, ["ArrowDown"] * 4 + ["ArrowUp", "ArrowDown"])  # 3 rows, the row
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from the row
    await open_panel(person, "2 here, 3 elsewhere")                          # again
    await choose(person, "opus", "high")                                     # what the values show
    await to_line(person); await walk(person, ["ArrowDown"] * 6)             # 2 + 3 rows, the row
    seen["keys"] = await pressed(person, lambda: person.key("Enter"))        # ↵ on the row
    seen["screen"] = await person.wait_screen(lambda s: VIEW_TEXT in s) is not None  # the made-up view drawn
    await person.shot("agents-row-02-view-in-the-pane")                     # the pane with the view
    await page.eval(OPEN_NEW); await said(page, "here")                      # the panel over the view
    await choose(person, "haiku", "low")                                     # a start's choice
    await page.eval(TAKE)                                                    # nothing recorded before
    await person.key("Enter")                                                # ↵ start in the garden
    await until(page, HIDDEN, 15.0)                                          # closed once the launch shows
    seen["start"] = [[n for n, _a in await page.eval(TAKE) if n in ("start", "agent-view")],
                     (await page.eval("window.__closed"))[-1]]               # what was sent; the kind at the close
    return seen


def test_the_last_row_with_sessions_elsewhere(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "elsewhere"), with_elsewhere)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a row that is not the last of what the line folds, drawn over «elsewhere», or with other words.
    assert seen["end"] == ["panel-agents", True, True, ["Claude Code's agent view", "↵ open it",
                           "every background session, in Claude Code's own list"]]
    # Catches: ↓ that cannot reach the row past the past conversations and «elsewhere», or ↑ that skips «elsewhere».
    assert seen["chain_past"] == [["resume-list", 0, -1, False], ["resume-list", 1, -1, False],
                                  ["elsewhere-list", -1, 0, False], ["elsewhere-list", -1, 1, False],
                                  ["elsewhere-list", -1, 2, False], ["agents-row", -1, -1, True],
                                  ["elsewhere-list", -1, 2, False]]
    assert seen["chain_none"] == [["elsewhere-list", -1, 0, False], ["elsewhere-list", -1, 1, False],
                                  ["elsewhere-list", -1, 2, False], ["agents-row", -1, -1, True],
                                  ["elsewhere-list", -1, 2, False], ["agents-row", -1, -1, True]]
    # Catches: ↵ on the row sending nothing, another folder, a start, or the choice not as shown; a panel closed
    # before the pane shows the view.
    assert seen["keys"] == [[{"folder": GARDEN, "model": "opus", "effort": "high"}], "agents"]
    assert seen["screen"] is True                                            # the view's stand-in, in the pane
    # Catches: a start pressed over the view closing the panel at once (the pane shows `agents`, not the launch).
    assert seen["start"] == [["start"], "launch"]


async def low(person, _app) -> dict:
    """A window 600 px high: the line opened by its key, then the keys down to the row."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS); await page.viewport(1440, 600)            # the garden's session selected
    await page.eval(OPEN_NEW); await said(page, "2 here, 3 elsewhere")
    await to_line(person); await person.key("Enter"); await settle(0.4)      # opened, the keys on it
    seen["keys"] = []
    for _ in range(6):                                                       # 2 + 3 rows, the row
        seen["keys"].append([(await walk(person, ["ArrowDown"]))[0][0], await page.eval(LIT)])
    await person.shot("agents-row-06-low-window")
    return seen


def test_in_a_low_window_the_keys_bring_each_row_into_sight(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "elsewhere"), low)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a row the keys choose that stays under the panel's edge or under the box.
    assert seen["keys"] == [["resume-list", True]] * 2 + [["elsewhere-list", True]] * 3 + [["agents-row", True]], seen


async def alone(person, _app) -> dict:
    """No session elsewhere: the end, the chain with a past conversation, the view alone, a refusal, and a press in a
    folder chosen."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # the garden's session selected
    await page.eval(SENT); await page.eval(CLOSED)                           # every command; every close
    await open_panel(person, "2 here")                                       # the panel
    seen["end"] = await page.eval(END)
    await to_line(person)
    seen["chain_past"] = await walk(person, ["ArrowDown"] * 3 + ["ArrowUp"])  # 2 rows, the row; ↑
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from the past conversations
    await page.eval(OPEN_NEW); await said(page, "2 here")                    # again
    await folder(person, "~/plain", "agent view")                            # a folder with no past conversation
    seen["alone"] = (await page.eval(NEW))["resume"]                         # what the line says then
    await person.shot("agents-row-03-alone")
    await to_line(person); await person.key("Enter")                         # opened by its key
    seen["chain_none"] = await walk(person, ["ArrowDown", "ArrowUp", "ArrowDown"])  # the row, the line
    await choose(person, "sonnet", "low")                                    # what the values show
    await to_line(person); await walk(person, ["ArrowDown"])
    seen["typed"] = await pressed(person, lambda: person.key("Enter"))       # ↵ on the row
    await page.eval(BEGIN % json.dumps(GONE))                                # a folder that no pty opens in
    await said(page, "agent view"); await unfold_resume(person)
    await page.eval(TAKE)                                                    # nothing recorded before
    await click(person, "#panel .agents-row")                                # refused
    await until(page, f"{SAID}.startsWith('the agent view could not open')", 10.0)  # its words
    seen["refused"] = [await page.eval(SAID), await page.eval(HIDDEN),
                       [a for n, a in await page.eval(TAKE) if n == "agent-view"]]
    await person.shot("agents-row-04-refused")                               # the words in the row's block
    await person.key("Escape"); await until(page, HIDDEN)                    # closed
    await page.eval(OPEN_NEW); await said(page, "2 here")                    # again, over the view
    await choose(person, "fable", "max")                                     # what the values show
    await press_folder(person, "~/books"); await said(page, "agent view"); await unfold_resume(person)
    seen["mouse"] = await pressed(person, lambda: click(person, "#panel .agents-row"))  # a press, over the open view
    return seen


def test_the_last_row_alone_its_folders_and_its_refusal(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row",), alone)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a row missing with no section «elsewhere» above it, or drawn somewhere else than the end.
    assert seen["end"][:3] == ["panel-agents", True, True]
    # Catches: ↓ from the past conversations' last row that stops there, or ↑ that goes past them.
    assert seen["chain_past"] == [["resume-list", 0, -1, False], ["resume-list", 1, -1, False],
                                  ["agents-row", -1, -1, True], ["resume-list", 1, -1, False]]
    # Catches: a line that speaks of conversations where there is the view alone, or leaves with them.
    assert seen["alone"] == "or open Claude Code's agent view"
    # Catches: a row that ↓ from the line cannot reach when no section is drawn, or ↑ that loses the keys.
    assert seen["chain_none"] == [["agents-row", -1, -1, True], ["resume-line", -1, -1, False], ["agents-row", -1, -1, True]]
    # Catches: a refusal not said, said elsewhere, or the panel closed on it.
    assert seen["refused"] == [f"the agent view could not open in {GONE}: No such file or directory; nothing was "
                               "opened", False, [{"folder": GONE}]]
    # Catches: a folder typed and taken that is not the one sent, or the choice not as shown.
    assert seen["typed"] == [[{"folder": PLAIN, "model": "sonnet", "effort": "low"}], "agents"]
    # Catches: a press that ignores the folder chosen from the list; a panel left open when the view is opened over an
    # open one (nothing pushed changes: the close rule is asked again at the answer).
    assert seen["mouse"] == [[{"folder": BOOKS, "model": "fable", "effort": "max"}], "agents"]
