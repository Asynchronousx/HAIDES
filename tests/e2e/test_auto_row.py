"""A folder and Enter start a session: the new-session panel's one row «Model and effort», in headless Chrome on the
fake app with the scene `start_choice` (a launch prints its redacted line in the pane, waits for Enter, and lists one
new session), at 1440×900. At opening the row says «Auto» with a dim chevron, the dim line under it says what Auto
is, and no `Model` or `Effort` row is shown; Enter starts with no `--model` and no `--effort` and keeps nothing; a
press opens the row: the two rows, `auto` first and marked, no button past the column's edge; `opus` pressed: the row
says «opus · auto», the launch line names `opus`, the launch has `--model opus` and no `--effort`, and the next opening
shows «opus · auto», folded. With the row on auto, `agent-view` carries no model and no effort.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_auto_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import LINE                                       # the launch line, whole
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOWN = """(() => { const p = document.querySelector('.panel-new'), col = p.getBoundingClientRect();
  const lines = [...p.querySelectorAll('.choice-line')].filter((e) => !!e.offsetParent).map((r) => ({row: r.dataset.row,
    word: r.querySelector('.choice-word').textContent,
    value: (v => v ? v.textContent : null)(r.querySelector('.choice-value')),
    chevron: (i => i ? i.dataset.icon : null)(r.querySelector('.choice-end > svg')),
    values: [...r.querySelectorAll('.choice-btn')].map((b) => b.textContent),
    chosen: [...r.querySelectorAll('.choice-btn.chosen')].map((b) => b.textContent),
    past: [...r.querySelectorAll('.choice-btn')].filter((b) => b.getBoundingClientRect().right > col.right + 0.5).length,
    right: Math.round(([...r.querySelectorAll('.choice-btn')].pop() || r).getBoundingClientRect().right)}));
  const note = [...p.querySelectorAll('.choice-note')].filter((e) => !!e.offsetParent).map((e) => e.textContent);
  return {lines, note, line: p.querySelector('.launch-line').dataset.line}; })()"""  # what the panel shows
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`, as the bar's press
FOLD = ".panel-new .choice-fold"                                             # the row «Model and effort»
VALUES = "(v => [v.last_model, v.last_effort])(window.__ade.state().settings.values)"  # the kept choice, as pushed
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys are in the pane
LAUNCHED = "(s => s.split('\\n').filter((l) => l.includes('claude --bg')).pop() || null)(window.__ade.screen())"


async def opened(page) -> None:
    """The panel opened by its event, its row drawn."""
    await page.eval(OPEN)                                                    # `+`
    await until(page, "!!document.querySelector('.panel-new .choice-line')")  # open


async def started(person, n: int) -> str:
    """Enter from the prompt: the launch's line as the pane shows it, then Enter in the pane ends it and the n-th
    session of the scene is listed and attached."""
    page = person.page                                                       # the page
    await person.key("Enter")                                                # a folder and Enter
    shown = await until(page, LAUNCHED, 15.0)                                # the launch's own line, redacted
    await until(page, "document.getElementById('panel').hidden")             # the panel closed
    await until(page, IN_TERM)                                               # by itself: what it asks is answered there
    await person.key("Enter")                                                # the launch's one line: it ends
    await until(page, f"window.__ade.state().rows.some((r) => r.id === '{0xc0 + n:08x}') "
                      "&& window.__ade.state().terminal.kind === 'attach'", 15.0)  # listed and attached
    return shown                                                             # as the pane showed it


async def checks(person, app) -> dict:
    """At opening, an auto start, the row opened, `opus`, its start, the panel again, the agent view on auto."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the study's window
    await until(page, "window.__ade.state().settings.models.length === 4")   # the lists pushed
    await page.eval(SENT)                                                    # every command and its arguments
    await opened(page)                                                       # the panel
    seen["first"] = await page.eval(SHOWN)                                   # at opening
    await person.shot("auto-row-01-first")
    seen["auto-start"] = await started(person, 1)                            # Enter: a session starts
    seen["kept-after-auto"] = await page.eval(VALUES)                        # nothing kept
    await opened(page)                                                       # again
    await click(person, FOLD)                                                # a press opens the row
    await until(page, f"document.querySelector('{FOLD}').getAttribute('aria-expanded') === 'true'")
    seen["open"] = await page.eval(SHOWN)                                    # the two rows
    await person.shot("auto-row-02-open")
    await click(person, ".panel-new .choice-line[data-row=model] .choice-btn[data-value=opus]")  # `opus`
    await until(page, f"{LINE}.includes(' · opus · ')")                     # the line names it
    seen["opus"] = await page.eval(SHOWN)                                    # the row says it
    await person.shot("auto-row-03-opus")
    seen["opus-start"] = await started(person, 2)                            # Enter: started with `--model opus`
    seen["kept"] = await until(page, f"(v => v[0] && v)({VALUES})", 15.0)    # kept after the start
    await opened(page)                                                       # the next opening
    seen["again"] = await page.eval(SHOWN)                                   # folded, on the kept choice
    await click(person, FOLD)                                                # opened
    await click(person, ".panel-new .choice-line[data-row=model] .choice-btn[data-value=auto]")  # the model on auto
    await until(page, f"document.querySelector('{FOLD} .choice-value').textContent === 'Auto'")
    await page.eval(TAKE)                                                    # nothing recorded before
    await click(person, "#panel .agents-row")                                # the agent view's row
    await until(page, "document.getElementById('panel').hidden", 10.0)       # sent: the panel closes
    seen["agent-view"] = [a for n, a in await page.eval(TAKE) if n == "agent-view"]  # what it carried
    return seen                                                              # for the assertions


def test_a_folder_and_enter_start_and_the_row_holds_model_and_effort(tmp_path, request):
    """The row «Model and effort», on the fake app."""
    seen = run_pair(tmp_path, request, ("start_choice",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first = seen["first"]                                                    # at opening
    # Catches: the two rows still shown at opening, «Auto» not said, the chevron missing, or no dim line saying it.
    assert [{k: r[k] for k in ("row", "word", "value", "chevron", "values")} for r in first["lines"]] == [
        {"row": "model-effort", "word": "Model and effort", "value": "Auto", "chevron": "chevron-right", "values": []}]
    assert first["note"] == ["Auto: Claude Code's own default model and effort"]
    assert first["line"] == "claude --bg · ~/project-1 · edits in place"     # only what will be passed
    # Catches: a start refused for its choice, a flag written for auto (`--model auto` included), or auto kept.
    assert seen["auto-start"].startswith("claude --bg --settings ") and "--model" not in seen["auto-start"] \
        and "--effort" not in seen["auto-start"] and seen["kept-after-auto"] == [None, None]
    opened_rows = seen["open"]                                               # the row opened
    # Catches: the rows not shown by a press, `auto` not first or not marked, the note left under open rows, or a
    # button past the column's right edge (the picture's Effort row).
    assert [(r["row"], r["chevron"], r["values"], r["chosen"]) for r in opened_rows["lines"]] == [
        ("model-effort", "chevron-down", [], []),
        ("model", None, ["auto", "haiku", "sonnet", "opus", "fable"], ["auto"]),
        ("effort", None, ["auto", "low", "medium", "high", "xhigh", "max"], ["auto"])]
    assert opened_rows["note"] == [] and [r["past"] for r in opened_rows["lines"]] == [0, 0, 0]
    assert opened_rows["lines"][1]["right"] == opened_rows["lines"][2]["right"]  # the two rows end together
    # Catches: a press not said on the row or on the launch line.
    assert seen["opus"]["lines"][0]["value"] == "opus · auto" and seen["opus"]["lines"][1]["chosen"] == ["opus"]
    assert seen["opus"]["line"] == "claude --bg · ~/project-1 · opus · edits in place"
    # Catches: the launch without the model pressed, or with an effort nobody chose.
    assert seen["opus-start"].startswith("claude --bg --model opus --settings ") and "--effort" not in seen["opus-start"]
    # Catches: the choice not kept, or the next opening unfolded or not on it.
    assert seen["kept"] == ["opus", None]
    assert [(r["row"], r["value"], r["chevron"]) for r in seen["again"]["lines"]] == [
        ("model-effort", "opus · auto", "chevron-right")] and seen["again"]["note"] == []
    # Catches: the word `auto` sent to the agent view, or a model or an effort the person set back to auto.
    assert len(seen["agent-view"]) == 1 and set(seen["agent-view"][0]) == {"folder"}
