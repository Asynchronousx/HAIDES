"""A folder and Enter start a session, in headless Chrome on the fake app with the scene `start_choice` (a launch prints
its redacted line in the pane, waits for Enter, and lists one new session), at 1440×900. At opening the value `model` of
New session says «Auto» and its list is closed; Enter starts with no `--model` and no `--effort` and keeps nothing; a
press opens the list: the models, then the effort, `auto` first and marked in each, no box past the box's edge; `opus`
pressed, then `auto`: the value says «opus · auto», the launch has `--model opus` and no `--effort`, and the next opening
says it too. With both on auto, `agent-view` carries no model and no effort.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_auto_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import choose                                     # a press on a model, on an effort
from tests.e2e.new_session_page import holds, press_line                     # the panel as drawn; a press on a value
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PAST = """(() => { const right = document.querySelector('.new-box').getBoundingClientRect().right;
  return [...document.querySelectorAll('.new-box .choice-btn')].filter((b) => b.offsetParent
    && b.getBoundingClientRect().right > right - 8).length; })()"""          # boxes past the box's edge
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`, as the bar's press
VALUES = "(v => [v.last_model, v.last_effort])(window.__ade.state().settings.values)"  # the kept choice, as pushed
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys are in the pane
LAUNCHED = "(s => s.split('\\n').filter((l) => l.includes('claude --bg')).pop() || null)(window.__ade.screen())"


async def opened(page) -> dict:
    """The panel opened by its event, as drawn."""
    await page.eval(OPEN)                                                    # `+`
    return await holds(page, "p.lines.length > 2")                           # open, and answered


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
    """At opening, an auto start, the list opened, `opus`, its start, the panel again, the agent view on auto."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the study's window
    await until(page, "window.__ade.state().settings.models.length === 4")   # the lists pushed
    await page.eval(SENT)                                                    # every command and its arguments
    seen["first"] = await opened(page)                                       # at opening
    await person.shot("auto-row-01-first")
    seen["auto-start"] = await started(person, 1)                            # Enter: a session starts
    seen["kept-after-auto"] = await page.eval(VALUES)                        # nothing kept
    await opened(page); await press_line(person, "model")                    # again; a press opens the list
    seen["open"], seen["past"] = await holds(page, "p.open === 'model'"), await page.eval(PAST)
    await person.shot("auto-row-02-open")
    await choose(person, "opus", "auto"); await person.shot("auto-row-03-opus")
    seen["opus-start"] = await started(person, 2)                            # Enter: started with `--model opus`
    seen["kept"] = await until(page, f"(v => v[0] && v)({VALUES})", 15.0)    # kept after the start
    seen["again"] = await opened(page)                                       # the next opening, on the kept choice
    await press_line(person, "model"); await click(person, "#panel .choice-inner[data-row=model] .choice-btn[data-value=auto]")
    await click(person, "#panel .choice-inner[data-row=effort] .choice-btn[data-value=auto]")
    await holds(page, "p.lines.includes('model: Auto')"); await page.eval(TAKE)  # nothing recorded before
    await click(person, "#panel .resume-line"); await click(person, "#panel .agents-row")  # the agent view's row
    await until(page, "document.getElementById('panel').hidden", 10.0)       # sent: the panel closes
    seen["agent-view"] = [a for n, a in await page.eval(TAKE) if n == "agent-view"]  # what it carried
    return seen                                                              # for the assertions


def test_a_folder_and_enter_start_and_the_model_is_said(tmp_path, request):
    """The value `model`, on the fake app."""
    seen = run_pair(tmp_path, request, ("start_choice",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first = seen["first"]                                                    # at opening
    # Catches: the list open at opening, «Auto» not said, a line under the box where there is nothing to say.
    assert first["lines"][2] == "model: Auto" and (first["open"], first["said"]) == (None, ""), first
    # Catches: a start refused for its choice, a flag written for auto (`--model auto` included), or auto kept.
    assert seen["auto-start"].startswith("claude --bg --settings ") and "--model" not in seen["auto-start"] \
        and "--effort" not in seen["auto-start"] and seen["kept-after-auto"] == [None, None]
    # Catches: a list a press does not open, `auto` not first or not marked, or a box past the edge.
    assert seen["open"]["boxes"] == [["model", ["*auto", "haiku", "sonnet", "opus", "fable"]],
                                     ["effort", ["*auto", "low", "medium", "high", "xhigh", "max"]]], seen["open"]
    assert seen["past"] == 0, seen["past"]
    # Catches: the launch without the model pressed, or with an effort nobody chose.
    assert seen["opus-start"].startswith("claude --bg --model opus --settings ") and "--effort" not in seen["opus-start"]
    # Catches: the choice not kept, or the next opening not on it, or with its list open.
    assert seen["kept"] == ["opus", None]
    assert seen["again"]["lines"][2] == "model: opus · auto" and seen["again"]["open"] is None, seen["again"]
    # Catches: the word `auto` sent to the agent view, or a model or an effort the person set back to auto.
    assert len(seen["agent-view"]) == 1 and set(seen["agent-view"][0]) == {"folder"}
