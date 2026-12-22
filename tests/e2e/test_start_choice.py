"""A start says the model and the effort chosen, in headless Chrome on the fake app with the scene `start_choice` (a
launch prints its redacted line in the pane, waits for Enter, and lists one new session): under the prompt's box the
row «Model and effort», folded at opening on «Auto»; opened, the rows `Model` and `Effort`, drawn as the settings
panel's `Corners` (their words 16 px in, their values allowed to narrow); values pressed in each row are what the fold
and the launch line say, what a forced push leaves, what the keys of the rows move without touching the folder's
choice, and what the launch runs; the panel opened again shows them, folded. A start with nothing chosen:
`test_auto_row.py`; the row by the keys only: `test_auto_keys.py`. A restart of the app keeps them:
`tests/usecases/test_last_choice_kept.py` (the fake app's store is in memory).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_choice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import FOLD, LINE, ROWS, choose, unfold          # the rows, the line, a press in each
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LOOK = """(() => { const host = document.querySelector('.panel-new'), probe = document.createElement('div');
  probe.className = 'settings-line'; probe.innerHTML = '<span class="settings-word">w</span><span class="settings-end">'
    + '<span class="settings-btn chosen">a</span><span class="settings-btn">b</span></span>'; host.append(probe);
  const keys = ['minWidth', 'height', 'paddingLeft', 'paddingRight', 'borderTopWidth', 'borderTopStyle', 'borderTopColor',
    'borderRadius', 'fontSize', 'fontWeight', 'lineHeight', 'backgroundColor', 'color', 'columnGap'];
  const css = (e) => { const s = getComputedStyle(e); return Object.fromEntries(keys.map((k) => [k, s[k]])); };
  const q = (s) => document.querySelector(s), row = q('.panel-new .choice-line[data-row=model]');
  const out = { settings: [probe, probe.firstChild, probe.querySelector('.chosen'), probe.querySelector('.chosen + .settings-btn')].map(css),
    choice: [row, row.querySelector('.choice-word'), row.querySelector('.choice-btn.chosen'), row.querySelector('.choice-btn:not(.chosen)')].map(css) };
  probe.remove(); return out; })()"""                                       # Corners' measures beside the rows'
ORDER = """(() => [...document.querySelector('.panel-new').children].map((e) => e.className)
  .filter((c) => ['prompt-box', 'choice-line choice-fold', 'choice-note', 'choice-line choice-inner', 'problem',
    'rule rule-last', 'act start', 'act cancel', 'launch-line'].includes(c)))()"""
FOLDER = "document.querySelector('.panel-new .folders .folder.chosen').dataset.path"  # the table's chosen folder
FOCUS = """(e => e.dataset.row || e.className)(document.activeElement)"""     # where the keys go
VALUE = f"document.querySelector('{FOLD} .choice-value').textContent"        # what the fold says
KEYS = (("Tab", 0), ("ArrowDown", 0), ("ArrowDown", 0), ("ArrowUp", 0), ("ArrowUp", 0), ("ArrowUp", 0), ("Tab", 0),
        ("ArrowDown", 0), ("ArrowLeft", 0), ("ArrowRight", 0), ("ArrowDown", 0), ("ArrowRight", 0), ("ArrowLeft", 0),
        ("Tab", 8), ("Tab", 0), ("Tab", 0))                                  # Shift is 8


async def keys(person, seen: dict) -> None:
    """Tab from the prompt to the opened fold; ↓ ↑ through the rows and back to the prompt; ← → in each; Tab back."""
    page, steps = person.page, []                                            # the page; what each key left
    for key, mods in KEYS:                                                   # one key at a time
        await person.key(key, mods)                                          # one key
        await page.eval("new Promise((r) => requestAnimationFrame(() => r(1)))")  # drawn
        steps.append([key, mods, await page.eval(FOCUS), await page.eval(FOLDER), await page.eval(LINE)])
    seen["keys"] = steps                                                     # judged by the test


async def checks(person, app) -> dict:
    """The first time, then a choice, the keys, a push, the start, the panel again."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().settings.models.length === 4")   # the lists pushed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, "!!document.querySelector('.panel-new .choice-line')")  # open
    seen["first"] = {"rows": await page.eval(ROWS), "line": await page.eval(LINE), "order": await page.eval(ORDER),
                     "focus": await page.eval(FOCUS), "value": await page.eval(VALUE)}  # the very first time
    await person.shot("start-choice-01-first")
    await choose(person, "sonnet", "high")                                   # the fold opened; a press in each row
    seen["chosen"] = {"rows": await page.eval(ROWS), "line": await page.eval(LINE), "focus": await page.eval(FOCUS),
                      "look": await page.eval(LOOK), "value": await page.eval(VALUE)}  # drawn, the focus kept
    seen["folder"] = await page.eval(FOLDER)                                 # the table's choice before the keys
    shown = await page.eval("window.__ade.state().view.branch_shown")        # a value a push will change
    await command(page, "toggle-branch")                                     # a push forced
    await until(page, f"window.__ade.state().view.branch_shown === {json.dumps(not shown)}")
    seen["pushed"] = {"rows": await page.eval(ROWS), "line": await page.eval(LINE)}  # the presses stay
    await keys(person, seen)                                                 # the rows' keys
    await person.shot("start-choice-03-chosen")
    await person.key("Enter")                                                # from the prompt: the launch runs
    seen["screen"] = await until(page, "(s => s.includes('--settings') && s)(window.__ade.screen())", 15.0)
    seen["panel-closed"] = await until(page, "document.getElementById('panel').hidden")
    await until(page, "document.activeElement.classList.contains('xterm-helper-textarea')")  # the keys, by itself
    await person.key("Enter")                                                # the launch's one line: it ends
    seen["kept"] = await until(page, "(v => v.last_model && [v.last_model, v.last_effort])(window.__ade.state().settings.values)", 15.0)
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # again
    await until(page, "!!document.querySelector('.panel-new .choice-line')")
    seen["again"] = {"rows": await page.eval(ROWS), "line": await page.eval(LINE), "value": await page.eval(VALUE)}
    await unfold(person)                                                     # its two rows
    seen["again-open"] = await page.eval(ROWS)                               # the last choice marked
    await person.shot("start-choice-04-again")
    return seen                                                              # for the assertions


def test_every_start_says_a_model_and_an_effort(tmp_path, request):
    """The panel's choice rows, on the fake app."""
    seen = run_pair(tmp_path, request, ("start_choice",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    models, efforts = ["auto", "haiku", "sonnet", "opus", "fable"], ["auto", "low", "medium", "high", "xhigh", "max"]
    fold = {"row": "model-effort", "word": "Model and effort", "values": [], "chosen": []}  # the fold as ROWS reads it
    first = seen["first"]                                                    # the very first time
    # Catches: the rows shown at opening, the fold in another place than under the prompt's box, or a value chosen
    # for the person.
    assert first["rows"] == [fold] and first["value"] == "Auto"
    assert first["order"] == ["prompt-box", "choice-line choice-fold", "choice-note", "choice-line choice-inner",
                              "choice-line choice-inner", "problem", "rule rule-last", "act start", "act cancel",
                              "launch-line"]                                 # the line on its own row, last
    assert first["line"] == "claude --bg · ~/project-1 · edits in place" and first["focus"] == "first-prompt"
    chosen = seen["chosen"]                                                  # a press in each row
    # Catches: a press not shown inverse, the fold or the line not saying it, or the press taking the focus.
    assert chosen["rows"] == [fold, {"row": "model", "word": "Model", "values": models, "chosen": ["sonnet"]},
                              {"row": "effort", "word": "Effort", "values": efforts, "chosen": ["high"]}]
    assert chosen["line"] == "claude --bg · ~/project-1 · sonnet · high · edits in place"
    assert chosen["value"] == "sonnet · high" and chosen["focus"] == "first-prompt"
    settings, rows = chosen["look"]["settings"], chosen["look"]["choice"]    # Corners' and the rows' computed values
    # Catches: rows drawn otherwise than Corners (another size, padding, border, weight, or the chosen one not
    # inverse); the two differences are the picture's: the word 16 px in, a value that may narrow to its words.
    assert rows[1]["paddingLeft"] == "16px" and rows[2]["minWidth"] == rows[3]["minWidth"] == "min-content"
    same = lambda found, skip: {k: v for k, v in found.items() if k != skip}  # one measure set apart
    assert [rows[0], same(rows[1], "paddingLeft"), same(rows[2], "minWidth"), same(rows[3], "minWidth")] == [
        settings[0], same(settings[1], "paddingLeft"), same(settings[2], "minWidth"), same(settings[3], "minWidth")], \
        json.dumps(chosen["look"])                                           # line, word, chosen, plain: equal
    assert rows[2]["backgroundColor"] != rows[3]["backgroundColor"] and rows[2]["borderTopColor"] == rows[2]["color"] \
        and rows[2]["fontWeight"] == "700"                                    # raised, a `text` line, bold
    # Catches: a push (any state change) undoing a press made before Enter.
    assert seen["pushed"] == {"rows": chosen["rows"], "line": chosen["line"]}
    steps = seen["keys"]                                                     # [key, shift, focus, folder, line] each
    # Catches: a key of the rows changing the folder's choice (the panel's ↑ ↓ choose folders), or the keys leaving
    # the panel; ← → choosing the neighbouring value (← from `sonnet` is `haiku`: low to high).
    assert {s[3] for s in steps} == {seen["folder"]}                         # the folder's choice never moved
    assert [s[2] for s in steps] == ["model-effort", "model", "effort", "model", "model-effort", "first-prompt",
                                     "model-effort", "model", "model", "model", "effort", "effort", "effort", "model",
                                     "effort", "first-prompt"]
    assert [s[4].split(" · ")[2:4] for s in steps][8:13] == [["haiku", "high"], ["sonnet", "high"], ["sonnet", "high"],
                                                             ["sonnet", "xhigh"], ["sonnet", "high"]]
    # Catches: a launch run with another model or effort than shown, or the two flags after the settings.
    assert "claude --bg --model sonnet --effort high --settings " in seen["screen"] and seen["panel-closed"]
    # Catches: a start that worked not kept as the person's last choice, or the panel not opening on it, folded.
    assert seen["kept"] == ["sonnet", "high"]
    assert seen["again"]["rows"] == [fold] and seen["again"]["value"] == "sonnet · high"
    assert [r["chosen"] for r in seen["again-open"]] == [[], ["sonnet"], ["high"]]
    assert seen["again"]["line"].endswith(" · sonnet · high · edits in place")
