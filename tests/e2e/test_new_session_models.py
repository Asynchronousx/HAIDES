"""New session's choice of a model for every CLI (`js/panel_choice`, `js/model_list`): the line stands at one place and
says what each CLI says of its models; in headless Chrome on the fake app, every command recorded.

M1. Each account of `many_models` in turn: the line «Model» is the second one for all of them, with its value, its
    note, and boxes, a list, a field for a name, or nothing that can be pressed.
M2. The list by the keys alone: → on the line, words in the field, ↓ ↵; Esc closes the list and not the panel; ↵ then
    starts with what was chosen.
M3. The list by the pointer: one highlight, the wheel, a press; eight lines in the page whatever the list holds.
M4. The one-minute rule is the backend's: each opening asks with `fresh`, and what is known stays meanwhile.
M5. A chosen model that its CLI lists no more: said, and never another one in its place.
M6. Two thousand models: a letter typed, a key, a turn of the wheel each cost a few milliseconds.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_models.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import holds, press_box, press_line, record, sent  # the panel as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.test_new_session_with import new                              # `n` in the list

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MANY = ("whole", "tests.fakes.clis.many_models", "tests.fakes.clis.in_repositories")  # each answers another way
SHOP = "0000000a"                                                            # a session of Claude Code's
LIST = """(() => { const l = document.querySelector('#panel .model-list'), a = document.activeElement;
  const f = l.querySelector('.model-field');
  const rows = [...l.querySelectorAll('.model-line')].filter((r) => r.offsetParent);
  return { shown: l.offsetParent !== null, keys: a === f, words: f.value, hint: f.placeholder,
    count: l.querySelector('.model-count').textContent, more: l.querySelector('.list-more').textContent,
    lines: rows.map((r) => (r.classList.contains('on') ? '>' : '') + (r.classList.contains('chosen') ? '*' : '')
      + (r.classList.contains('head') ? '# ' : '')
      + [...r.children].map((c) => c.textContent).filter(Boolean).join(' | ')),
    named: (document.getElementById(f.getAttribute('aria-activedescendant')) || { getAttribute: () => null })
      .getAttribute('aria-label') }; })()"""                                 # the list as drawn, and as it is heard
AT = """(() => { const r = document.querySelector('#panel .choice-fold[data-row=model]').getBoundingClientRect();
  return Math.round(r.left - document.querySelector('.new-box').getBoundingClientRect().left); })()"""                                         # where the line begins
MOVE = """((n) => { const r = [...document.querySelectorAll('#panel .model-line')][n].getBoundingClientRect();
  return [r.left + 40, r.top + r.height / 2]; })"""                          # the middle of one of the eight
LOSE = """((id) => { const f = window.fetch; window.fetch = async (url, opts) => { const answer = await f(url, opts);
  if (!String((opts && opts.body) || '').includes('"models"')) return answer; const said = await answer.json();
  if (said.result && said.result.models) said.result.models = said.result.models.filter((one) => one.id !== id);
  return new Response(JSON.stringify(said)); }; return 1; })"""              # its CLI lists one no more


async def typed(person, text: str) -> None:
    """Words typed where the keys are."""
    await person.page.send("Input.insertText", {"text": text})


async def mouse(person, kind: str, at: list, **more) -> None:
    """One event of the pointer."""
    await person.page.send("Input.dispatchMouseEvent", {"type": kind, "x": at[0], "y": at[1], **more})


async def on(person, account: str, line: str) -> dict:
    """The list of `with` opened, this account pressed; the panel once its model reads `line`."""
    if (await holds(person.page, "true"))["open"] != "with":
        await press_line(person, "with")
    await press_box(person, "account", f"={account}")
    return await holds(person.page, f"p.lines[2] === {json.dumps(line)}")


async def every(person, _app) -> dict:
    """M1."""
    page, seen = person.page, {}
    await unfolded(person, SHOP); await record(page); await new(person); await holds(page, "p.open === 'with'")
    for account, line in (("codex", "model: Auto · qwen-large"), ("opencode", "model: north/coder-2"),
                          ("agy", "model: Auto"), ("your-cli", "model: qwen-coder"),
                          ("my-cli", "model: chosen in my-cli"),
                          ("pi", "model: Auto"), ("claude@work", "model: Auto")):
        folded = await on(person, account, line)
        await press_line(person, "model")
        seen[account] = [folded["said"], await holds(page, "true"), await page.eval(LIST), await page.eval(AT)]
        await person.shot(f"models-{account}")
    return seen


def test_the_line_stands_for_every_cli(tmp_path, request):
    """M1, one run."""
    seen = run_pair(tmp_path, request, MANY, every)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: a CLI whose line is not there, or stands elsewhere than the others'.
    assert len({place for *_, place in seen.values()}) == 1
    # Catches: «Auto» with no word of what it is; the model that is set, and that no list names, offered by nobody.
    assert seen["codex"][1]["boxes"] == [["model", ["*autoqwen-large", "qwen-large", "gpt-5.5", "gpt-5.5-codex",
                                                    "gpt-5.4-mini"]]]
    # Catches: four hundred boxes; the last used ones lost among them; one that is gone still offered.
    many = seen["opencode"][2]
    assert many["shown"] and many["keys"] and many["count"] == "400 models" and len(many["lines"]) == 8, many
    assert many["lines"][:6] == ["Auto | qwen-large", "# Last used", ">*coder-2 | north", "mini-3 | west",
                                 "# my-server", "qwen-large"] and many["named"] == "coder-2, north", many
    # Catches: a list that is empty and says nothing, or that says it only while the line is folded.
    for account, words in (("agy", "antigravity lists no model. They are set up there: agy login"),
                           ("pi", "Pi could not be asked for its models: no answer from my-server:8080")):
        notes, panel, _, _ = seen[account]
        assert notes.lower() == panel["said"].lower() == words.lower(), panel
        assert panel["boxes"] == [] and panel["open"] == "model", panel
    # Catches: a CLI that lists none with no way to name one.
    name = seen["your-cli"][2]
    assert name["shown"] and name["hint"] == "a model's name" and name["lines"] == [
        "Auto", "# Last used", ">*qwen-coder", "qwen-large"], name
    # Catches: a press that opens an empty row, or the keys on a line that does nothing.
    assert seen["my-cli"][1]["open"] is None and seen["my-cli"][1]["said"] == "", seen["my-cli"]
    assert seen["claude@work"][2]["count"] == "12 models" and seen["claude@work"][2]["shown"]


async def by_keys(person, _app) -> dict:
    """M2, M4."""
    page, seen = person.page, {}
    await unfolded(person, SHOP); await record(page); await new(person); await holds(page, "p.open === 'with'")
    await on(person, "opencode", "model: north/coder-2"); await sent(page, "models")
    await page.eval("document.querySelector('#panel .choice-fold[data-row=model]').focus()")
    await person.key("Enter"); seen["asked"] = await sent(page, "models"); seen["open"] = await page.eval(LIST)
    await typed(person, "west reas"); seen["found"] = await page.eval(LIST)
    await person.key("Escape"); seen["closed"] = [await page.eval(LIST), await holds(page, "true")]
    await person.key("Enter"); seen["again"] = await page.eval(LIST)
    await typed(person, "nobody has it"); await person.key("Enter"); seen["none"] = await page.eval(LIST)
    for _ in "nobody has it": await person.key("Backspace")
    await typed(person, "west reas"); await person.key("ArrowDown"); await person.key("Enter")
    seen["effort"] = await holds(page, "p.focus === 'effort'")               # this one can be told how hard to think
    await person.key("ArrowRight"); await person.key("Enter")
    seen["said"] = await holds(page, "p.lines[2].endsWith(' · low') && p.focus === 'new-first-prompt'")
    await sent(page, "start"); await person.key("Enter"); seen["start"] = await sent(page, "start", wait=1.0)
    return seen


def test_a_model_is_found_by_the_keys(tmp_path, request):
    """M2 and M4, one run."""
    seen = run_pair(tmp_path, request, MANY, by_keys)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: a list as old as the app; a CLI asked at each draw.
    assert seen["asked"] == [{"source": "opencode", "folder": "/home/user/shop", "fresh": True}], seen["asked"]
    assert seen["found"]["lines"][:3] == ["# west", ">reasoner-1", "reasoner-2"], seen["found"]
    assert seen["found"]["named"] == "reasoner-1, west"
    # Catches: Esc that closes New session with everything typed in it; words of the last time still in the field.
    assert not seen["closed"][0]["shown"] and seen["closed"][1]["focus"] == "model", seen["closed"]
    assert seen["again"]["words"] == "" and seen["again"]["lines"] == seen["open"]["lines"]
    # Catches: ↵ in the field that starts a session with the model of before.
    assert seen["none"]["lines"] == ["none has «nobody has it» in its name"] and seen["none"]["shown"], seen["none"]
    assert seen["start"] == [{"folder": "/home/user/shop", "model": "west/reasoner-2", "effort": "low",
                              "source": "opencode"}], seen["start"]


async def by_pointer(person, _app) -> dict:
    """M3, M5."""
    page, seen = person.page, {}
    await unfolded(person, SHOP); await record(page); await new(person); await holds(page, "p.open === 'with'")
    await on(person, "opencode", "model: north/coder-2"); await press_line(person, "model")
    at = await page.eval(f"{MOVE}(5)")
    await mouse(person, "mouseMoved", at); seen["over"] = await page.eval(LIST)
    for _ in range(3): await mouse(person, "mouseWheel", at, deltaX=0, deltaY=100)
    seen["wheel"] = await page.eval(LIST)
    await person.key("ArrowDown"); seen["key"] = await page.eval(LIST)
    seen["count"] = await page.eval("document.querySelectorAll('#panel .model-line').length")
    for _ in range(12): await person.key("ArrowDown")
    seen["far"] = await page.eval(LIST)
    for _ in range(12): await person.key("ArrowUp")
    seen["back"] = await page.eval(LIST)
    await mouse(person, "mouseMoved", [at[0] + 1, at[1]])
    for kind in ("mousePressed", "mouseReleased"): await mouse(person, kind, at, button="left", clickCount=1)
    seen["picked"] = await holds(page, "p.open === null")
    name = seen["picked"]["lines"][2].removeprefix("model: ")
    await page.eval(f"{LOSE}({json.dumps(name)})")                           # and now it is gone
    await press_line(person, "model")
    await person.key("Escape"); seen["gone"] = await holds(page, "p.said !== ''")
    return seen


def test_a_model_is_found_by_the_pointer(tmp_path, request):
    """M3 and M5, one run."""
    seen = run_pair(tmp_path, request, MANY, by_pointer)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    lit = [[n for n, line in enumerate(seen[step]["lines"]) if line.startswith(">")]
           for step in ("over", "wheel", "key")]
    assert lit == [[5], [5], [6]] and seen["count"] == 8, seen               # one highlight, whoever moves it
    # Catches: a highlight that walks out of the eight lines that are seen.
    assert [line for line in seen["far"]["lines"] if line.startswith(">")], seen["far"]
    # Catches: a press that chooses the line that was there before the list moved.
    name = seen["picked"]["lines"][2].removeprefix("model: ")
    assert name.partition("/")[2] in seen["back"]["lines"][5], seen["picked"]
    assert seen["picked"]["focus"] == "new-first-prompt", seen["picked"]
    assert seen["gone"]["said"] == f"{name} is no longer offered: Auto", seen["gone"]
    assert seen["gone"]["lines"][2] == "model: Auto · qwen-large", seen["gone"]


FLOOD = """(() => { const f = window.fetch, many = Array.from({ length: 2000 }, (_, n) => ({
  id: `host-${n % 9}/kind-${n}`, name: `kind-${n}`, efforts: [], group: `host-${n % 9}` }));
  window.fetch = async (url, opts) => {
  const answer = await f(url, opts);
  if (!String((opts && opts.body) || '').includes('"models"')) return answer;
  const said = await answer.json(); if (said.result && said.result.models) said.result.models = many;
  return new Response(JSON.stringify(said)); }; return 1; })()"""            # its CLI lists two thousand
COST = """(() => { const f = document.querySelector('#panel .model-field');
  const box = document.querySelector('#panel .model-lines');
  const took = (act) => { const each = []; for (let n = 0; n < 21; n++) { const at = performance.now(); act(n);
    document.body.offsetHeight; each.push(performance.now() - at); } return each.sort((a, b) => a - b)[10]; };
  const key = took(() => f.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true })));
  const wheel = took(() => box.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, cancelable: true })));
  const letter = took((n) => { f.value = 'kind-1'.slice(0, n % 6 + 1); f.dispatchEvent(new Event('input')); });
  return { key, wheel, letter, lines: document.querySelectorAll('.model-line').length,
    count: document.querySelector('.model-count').textContent }; })()"""     # the middle one of 21, laid out


async def flooded(person, _app) -> dict:
    """M6."""
    page = person.page
    await unfolded(person, SHOP); await new(person); await holds(page, "p.open === 'with'"); await page.eval(FLOOD)
    await on(person, "opencode", "model: Auto · qwen-large")
    await press_line(person, "model")
    return await page.eval(COST)


def test_two_thousand_models_stay_quick(tmp_path, request):
    """M6, one run."""
    seen = run_pair(tmp_path, request, MANY, flooded)
    print(f"seen: {json.dumps(seen)}")
    # Catches: a line in the page for each model; the whole list built again at each key.
    assert seen["lines"] == 8 and seen["count"] == "2000 models", seen
    assert max(seen["key"], seen["wheel"], seen["letter"]) < 25, seen        # ms; a frame is 16, and the PC is shared
