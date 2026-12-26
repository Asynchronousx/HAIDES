"""The start card (the pane's card while nothing is selected), in headless Chrome on the fake app at 1440×900. No
session is started.

C1. (scene `alive`: nothing selected at the start, the last session `TURN` listed) the mark lit with its aura, 128 px,
    over the name HAIDES in the text colour, 22 px high; no title and no line drawn (the backend's title is the card's
    accessible name); three lines one under the other, each 32 px and one line of text: «New session», «Resume where I
    left», «Settings», each with its live key (`n`, `↵`, `,`) in the text colour; the folder and the CLI a new session
    would start with beside «New session», dim; the session's name beside «Resume»,
    dim, cut with `…`; a name of 24 characters would fit whole at 13 px; nothing attached.
C2. Under the pointer a line takes the raised ground and nothing else.
C3. A press on «New session» opens the new-session panel; on «Settings» the settings panel; on «Resume» the last
    session is selected and attached, the card gone.
C4. (a new start) ↵ with the keys in the list resumes the last session.
C5. (scene `dots`: nothing was selected before) two lines, «New session» and «Settings»; the block keeps the height of
    four lines (the switcher's line is drawn only while the list is not shown), so the mark stands where it stood with
    three.
C6. (scene `empty`: a first start) the same two lines.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_card.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.settings_page import click                                    # a real press in a shown element
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.alive import LONG, TURN                              # the last session, its long name

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CARD = """(() => { const card = document.querySelector('#session-tab .pane-card');
  if (!card || card.hidden || card.dataset.kind !== 'none') return null;
  const cs = (e) => getComputedStyle(e), r = (e) => e.getBoundingClientRect();
  const box = card.querySelector('.card-mark-box'), svg = box.firstElementChild, word = box.querySelector('svg.wordmark');
  const acts = card.querySelector('.start-acts');
  return {label: card.getAttribute('aria-label'), title: !!card.querySelector('.pane-card-title').offsetParent,
    lines: !!card.querySelector('.pane-card-lines').offsetParent,
    mark: {cls: svg.getAttribute('class'), size: [r(svg).width, r(svg).height], aura: !!svg.querySelector('filter'),
      rest: cs(svg.querySelector('.mark-rest')).fill, lit: cs(svg.querySelector('.mark-lit')).fill, top: r(svg).top},
    wordmark: {height: r(word).height, fill: cs(word).fill, name: word.getAttribute('aria-label'),
      above: r(word).bottom <= r(acts).top},
    block: r(acts).height,
    acts: [...acts.querySelectorAll('.start-act')].map((a) => { const k = a.querySelector('.start-key'),
      w = a.querySelector('.start-act-word'), n = a.querySelector('.start-act-name');
      return {key: k.textContent, keyColour: cs(k).color, word: w.textContent, wordColour: cs(w).color,
        height: r(a).height, oneLine: a.scrollWidth <= a.clientWidth && r(w).height === parseFloat(cs(w).lineHeight),
        ground: cs(a).backgroundColor, name: n ? {text: n.textContent, colour: cs(n).color,
          cut: n.scrollWidth > n.clientWidth && cs(n).textOverflow === 'ellipsis'} : null}; }),
    attached: window.__ade.state().terminal.kind}; })()"""                  # the card as drawn
FITS = """(() => { const line = [...document.querySelectorAll('.start-act')].find((a) => a.querySelector('.start-act-name'));
  const probe = line.cloneNode(true); probe.querySelector('.start-act-name').textContent = 'made-up name of 24 chars';
  probe.style.width = 'max-content'; line.parentElement.append(probe); const need = probe.getBoundingClientRect().width;
  probe.remove(); return {need, column: line.getBoundingClientRect().width, size: getComputedStyle(line).fontSize}; })()"""
SHOWN = "(n => !document.getElementById('panel').hidden && !!document.querySelector('#panel ' + n))"  # a panel open
HOVER = """(t => { const a = [...document.querySelectorAll('.start-act-word')].find((e) => e.textContent === t);
  const r = a.closest('.start-act').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })"""  # a line's middle


async def roles(page) -> dict:
    """The roles read here, as computed."""
    return {n: await page.eval(f"{ROLE}({n!r})") for n in ("text", "dim", "raised", "accent")}


async def card(page) -> dict:
    """The start card once drawn, with the list read and a second for an attach that should not come."""
    await until(page, "window.__ade.state().rows.length > 0 || !window.__ade.state().rows_problem")
    await asyncio.sleep(1.0)                                                 # a poll, a push: nothing attaches
    return await until(page, f"(c => c && c.acts.length && c)({CARD})", 10.0)  # as drawn


async def alive_checks(person, _app) -> dict:
    """C1-C3."""
    page, seen = person.page, {}                                             # page 1; what was found
    await unfolded(person)                                                   # the manager, nothing selected
    seen["roles"] = await roles(page)                                        # the tones
    seen["card"] = await card(page)                                          # C1
    seen["fits"] = await page.eval(FITS)                                     # a name of 24 characters, measured
    await person.shot("start-card-01")
    x, y = await page.eval(f"{HOVER}('Settings')")                           # C2: the pointer on «Settings»
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    await asyncio.sleep(0.3)                                                 # drawn
    seen["hover"] = (await page.eval(CARD))["acts"]                          # each line as drawn
    await click(person, ".start-act-word", "New session")                    # C3
    seen["new"] = bool(await until(page, f"{SHOWN}('.panel-new')"))          # the new-session panel
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await click(person, ".start-act-word", "Settings")
    seen["settings"] = bool(await until(page, f"{SHOWN}('.panel-settings')"))  # the settings panel
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await click(person, ".start-act-word", "Resume where I left")            # the last session
    seen["resumed"] = await until(page, f"(t => t.session === {TURN!r} && t.kind === 'attach' && "
                                        f"[window.__ade.state().view.selected, t.kind, t.session])"
                                        "(window.__ade.state().terminal)", 15)  # selected, attached
    seen["after"] = await page.eval(CARD)                                    # the card gone
    return seen


async def enter_checks(person, _app) -> dict:
    """C4."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the keys in the list
    await card(page)                                                         # the card drawn, nothing selected
    await person.key("Enter")                                                # ↵
    return {"resumed": await until(page, f"(v => v.selected === {TURN!r} && v.selected)(window.__ade.state().view)", 15)}


async def two_checks(person, _app) -> dict:
    """C5, C6: the card with two actions."""
    await unfolded(person)                                                   # the manager, nothing selected
    return {"card": await card(person.page)}                                 # as drawn


def test_the_start_card(tmp_path, request):
    """C1-C6."""
    seen = run_pair(tmp_path, request, ("alive",), alive_checks)             # the last session listed
    seen["enter"] = run_pair(tmp_path / "enter", request, ("alive",), enter_checks)  # ↵
    seen["none"] = run_pair(tmp_path / "none", request, ("dots",), two_checks)  # no last session
    seen["first"] = run_pair(tmp_path / "first", request, ("empty",), two_checks)  # no session at all
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role, c = seen["roles"], seen["card"]                                    # C1
    # Catches: the pressed mark kept, a mark without its aura or of another size, the name in dim, the old title.
    assert c["mark"]["cls"] == "card-mark card-first" and c["mark"]["size"] == [128, 128] and c["mark"]["aura"]
    assert (c["mark"]["rest"], c["mark"]["lit"]) == (role["dim"], role["accent"])
    assert c["wordmark"] == {"height": 22, "fill": role["text"], "name": "HAIDES", "above": True}
    assert (c["title"], c["lines"], c["label"]) == (False, False, "No session selected")
    # Catches: an action missing or out of order, a key that is not the key map's, a line that wraps or grows.
    lines = [(a["key"], a["keyColour"], a["word"], a["wordColour"], a["height"], a["oneLine"]) for a in c["acts"]]
    assert lines == [("n", role["text"], "New session", role["text"], 32, True),
                     ("↵", role["text"], "Resume where I left", role["text"], 32, True),
                     (",", role["text"], "Settings", role["text"], 32, True)]
    # Catches: «Resume» that does not say which session, a name in the text colour, or one that wraps instead of cut.
    assert c["acts"][1]["name"] == {"text": LONG, "colour": role["dim"], "cut": True}
    assert c["acts"][0]["name"] == {"text": "~/alive · Claude Code", "colour": role["dim"], "cut": False}
    assert c["acts"][2]["name"] is None and c["block"] == 140  # four lines of 32, gaps of 4
    # Catches: a column too narrow for «Resume where I left» and a name of 24 characters at 13 px.
    assert seen["fits"]["size"] == "13px" and seen["fits"]["need"] <= seen["fits"]["column"]
    # Catches: a session attached before the person picks.
    assert c["attached"] is None
    # Catches: a line under the pointer that changes colour (only its ground), or the ground left on another line.
    assert [(a["ground"], a["wordColour"], a["keyColour"]) for a in seen["hover"]] == [
        ("rgba(0, 0, 0, 0)", role["text"], role["text"])] * 2 + [(role["raised"], role["text"], role["text"])]
    # Catches: a press that does nothing, opens another panel, or resumes another session (or none).
    assert (seen["new"], seen["settings"]) == (True, True)
    assert seen["resumed"] == [TURN, "attach", TURN] and seen["after"] is None
    # Catches: ↵ with nothing selected saying «no session is selected» although the card offers a session.
    assert seen["enter"]["resumed"] == TURN
    # Catches: «Resume» offered with nothing to resume, or the block shrinking so that the mark moves.
    for name, start in (("none", "~/dots · Claude Code"), ("first", "Claude Code")):                                          # C5, C6
        two = seen[name]["card"]                                             # as drawn
        assert [(a["key"], a["word"], a["name"] and a["name"]["text"]) for a in two["acts"]] == [
            ("n", "New session", start), (",", "Settings", None)], name
        assert (two["block"], two["mark"]["top"], two["attached"]) == (140, c["mark"]["top"], None), name
        # Catches: a first start or a list with rows given another mark, or the name in another tone.
        assert (two["mark"]["cls"], two["mark"]["size"], two["mark"]["aura"]) == ("card-mark card-first", [128, 128], True)
        assert two["wordmark"]["fill"] == role["text"] and two["title"] is False, name
