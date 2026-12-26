"""The keys of New session's box (`js/new_keys`, `js/new_values`) and its last line, in headless Chrome at 1440×900 on
the fake app, by real keys. No session is started.

K1. In the prompt the arrows move in the text: ↑ on the top row goes to its start first and leaves for `in` only from
    there; ↓ on the last row to its end, then to `model`. With Shift, Ctrl or Alt an arrow is the field's, and so are ←
    and → at the text's ends. A key held down stops at the end.
K2. Tab walks in, with, the prompt, model, the start, `or resume one`, and round; Shift+Tab the other way.
K3. On `in` a letter, a `~` and a dead key each open the field, and the character lands in it: once.
K4. ← → go along a line of values, ↑ ↓ to the line above or below; space opens a value's list and closes it.
R1. (`resume`) `or resume one` says how many there are, here and elsewhere. A press opens them in place: nothing over the
    line moves. The same press folds them again.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_keys.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import ALT, CTRL, SHIFT                                   # held with a key
from tests.e2e.new_session_page import NEW, holds                            # the panel as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_settings import click                                    # a real click in an element's middle

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOP, PROMPT = "0000000a", "new-first-prompt"                                # a row; the prompt's name
FOCUS = "(e => e.dataset.row || e.id || e.className)(document.activeElement)"  # where the keys are
AT = f"[{FOCUS}, document.querySelector('.first-prompt').selectionStart, document.querySelector('.first-prompt').selectionEnd]"
FIELD = "[document.activeElement.className, document.querySelector('.other-folder').value]"  # the field of `in`
TOPS = """['.new-top', '.first-prompt', '.new-low', '.resume-line'].map((what) =>
  Math.round(document.querySelector('#panel ' + what).getBoundingClientRect().top))"""  # what stands over the past ones


async def pressed(person, *keys) -> list:
    """Where the keys and the cursor are after each of these keys, one after the other."""
    seen = []                                                                # per key
    for one in keys:
        await person.key(*(one if isinstance(one, tuple) else (one,))); await settle(0.08)  # a key, with what is held
        seen.append(await person.page.eval(AT))
    return seen


async def cursor(person, at: int) -> None:
    """The keys in the prompt, its cursor there: a made-up Ctrl+Home does not move it."""
    await person.page.eval(f"(f => (f.focus(), f.setSelectionRange({at}, {at}), 1))(document.querySelector('.first-prompt'))")


async def panel(person) -> None:
    """New session, answered, the keys in its prompt."""
    await to_list(person.page); await person.key("n")
    await holds(person.page, f"p.lines.length > 2 && p.focus === '{PROMPT}'"); await settle(0.4)


async def checks(person, _app) -> dict:
    """K1 to K4."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await panel(person)
    await page.send("Input.insertText", {"text": "first row\nsecond"})      # two rows, the cursor at the end
    seen["up"] = await pressed(person, "ArrowUp", "ArrowUp", "ArrowUp", "ArrowDown")  # the row over it; its start; `in`
    await cursor(person, 3)
    seen["down"] = await pressed(person, "ArrowDown", "ArrowDown", "ArrowDown", "ArrowUp")  # the last row, its end, `model`
    await cursor(person, 16); seen["end"] = await pressed(person, "ArrowRight", ("ArrowDown", CTRL), ("ArrowUp", SHIFT))
    await cursor(person, 0); seen["start"] = await pressed(person, "ArrowLeft", ("ArrowUp", ALT), ("ArrowUp", SHIFT))
    seen["tab"] = [one[0] for one in await pressed(person, *["Tab"] * 6)]
    seen["back"] = [one[0] for one in await pressed(person, *[("Tab", SHIFT)] * 6)]
    await cursor(person, 0)
    seen["along"] = [one[0] for one in await pressed(person, "ArrowUp", "ArrowRight", "ArrowRight", "ArrowLeft", "ArrowDown")]
    await cursor(person, 0); await pressed(person, "ArrowUp")                # on `in`
    await person.key(" "); await settle(0.4); seen["space"] = [(await page.eval(NEW))["open"], await page.eval(FIELD)]
    await person.key("Escape"); await person.key("ArrowRight"); seen["with"] = []  # on `with`
    for _ in range(2):
        await person.key(" "); await settle(0.4); seen["with"].append((await page.eval(NEW))["open"])
        await page.eval("(document.querySelector('#panel .choice-fold[data-row=with]').focus(), 1)")  # out of its list
    await person.key("ArrowLeft")                                            # on `in` again
    for name in ("c", "~", "dead"):                                          # K3
        if name == "dead":                                                   # an input method's: the key, then the text
            await page.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": "Dead", "code": "Backquote",
                                                       "windowsVirtualKeyCode": 229})
            await page.send("Input.imeSetComposition", {"text": "~", "selectionStart": 1, "selectionEnd": 1})
            await page.send("Input.insertText", {"text": "~"})
        else:
            await person.type(name)
        await settle(0.5); seen[name] = [(await page.eval(NEW))["open"], await page.eval(FIELD)]
        await person.key("Escape"); await settle(0.2); seen[f"{name} left"] = await page.eval(FOCUS)
    return seen                                                              # for the assertions


def test_the_keys_go_from_one_stop_to_the_next(tmp_path, request):
    """K1 to K4, one run."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an arrow that takes the keys out of a text that is being read; one that never leaves it.
    assert seen["up"] == [[PROMPT, 6, 6], [PROMPT, 0, 0], ["in", 0, 0], [PROMPT, 0, 0]], seen["up"]
    assert seen["down"] == [[PROMPT, 13, 13], [PROMPT, 16, 16], ["model", 16, 16], [PROMPT, 16, 16]], seen["down"]
    # Catches: a selection by the keys lost to the panel; ← or → that leaves the text at its end.
    assert [one[0] for one in seen["end"] + seen["start"]] == [PROMPT] * 6, [seen["end"], seen["start"]]
    assert seen["end"][0] == [PROMPT, 16, 16] and seen["end"][2][1] < 10 == seen["end"][2][2] - 6 and seen["start"][0] == [PROMPT, 0, 0], seen["end"]
    # Catches: a stop left out, or one out of its order; Tab that leaves the panel.
    assert seen["tab"] == ["model", "act start", "resume-line", "in", "with", PROMPT], seen["tab"]
    assert seen["back"] == ["with", "in", "resume-line", "act start", "model", PROMPT], seen["back"]
    assert seen["along"] == ["in", "with", "with", "in", PROMPT], seen["along"]  # held at a line's end
    # Catches: a space written in the field it opens; a list that the same key does not close.
    assert seen["space"] == ["in", ["other-folder", ""]] and seen["with"] == ["with", None], [seen["space"], seen["with"]]
    for name, holds_ in (("c", "c"), ("~", "~"), ("dead", "~")):
        # Catches: a character lost on the way into the field, or written twice.
        assert seen[name] == ["in", ["other-folder", holds_]] and seen[f"{name} left"] == "in", (name, seen[name])


async def last_line(person, _app) -> dict:
    """R1."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person); await panel(person)
    seen["line"] = (await holds(page, "p.resume"))["resume"]; seen["tops"] = [await page.eval(TOPS)]
    for step in ("open", "shut"):
        await click(person, "#panel .resume-line"); await settle(0.5); seen["tops"].append(await page.eval(TOPS))
        seen[step] = await page.eval("[...document.querySelectorAll('.resume-fold :is([role=option], .agents-row)')].filter((e) => e.offsetParent).length")
        await person.shot(f"new-session-resume-{step}")
    return seen                                                              # for the assertions


def test_what_can_be_resumed_opens_under_its_line(tmp_path, request):
    """R1."""
    seen = run_pair(tmp_path, request, ("resume",), last_line)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: a line that does not say what is under it; past conversations in sight unasked; a box that moves.
    assert seen["line"].startswith("or resume one") and " here" in seen["line"], seen["line"]
    assert seen["open"] > 1 and seen["shut"] == 0 and seen["tops"][0] == seen["tops"][1] == seen["tops"][2], seen
