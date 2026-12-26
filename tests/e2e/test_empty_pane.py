"""The pane where nothing is selected, in headless Chrome on the fake app. No session is started. The start card's
actions, keys and presses are `test_start_card`'s.

E1. (scene `look`, nothing selected, none left to resume) the start card: the mark lit with its own aura, 128 px, above
    the name, the name above its two actions; no title and no line drawn; no rule under the empty line; with the
    settings panel open the rule is back, in the accent (the panel has the keys).
E2. (scene `no_claude`) the verdict's card keeps its words and takes no mark and no action.
E3. A row selected after E1: the card goes, its mark and its actions with it; the pane is no longer empty.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_empty_pane.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CARD = """(() => { const card = document.querySelector('#session-tab .pane-card'); if (!card || card.hidden) return null;
  const r = (e) => e && e.getBoundingClientRect(), on = (e) => !!e && !!e.offsetParent;
  const box = card.querySelector('.card-mark-box'), svg = on(box) ? box.querySelector('svg.card-mark') : null;
  const word = on(box) ? box.querySelector('svg.wordmark') : null, acts = card.querySelector('.start-acts');
  return {kind: card.dataset.kind, title: on(card.querySelector('.pane-card-title')) ?
      card.querySelector('.pane-card-title').textContent : null,
    lines: [...card.querySelectorAll('.pane-card-line')].map((l) => l.textContent),
    mark: svg && {cls: svg.getAttribute('class'), size: [r(svg).width, r(svg).height], aura: !!svg.querySelector('filter'),
      order: r(svg).bottom <= r(word).top && r(word).bottom <= r(acts).top},
    acts: on(acts) ? acts.querySelectorAll('.start-act').length : 0,
    empty: document.getElementById('pane').hasAttribute('data-empty'),
    under: getComputedStyle(document.getElementById('tabs')).borderBottomColor}; })()"""  # the card as drawn


async def look_checks(person, _app) -> dict:
    """E1, then E3."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900); await command(page, "unfold")            # the wings
    await until(page, "!document.getElementById('bar').hidden")
    seen["line"] = await page.eval(f"{ROLE}('line')")                        # the rule's tone
    seen["accent"] = await page.eval(f"{ROLE}('accent')")                    # where the keys are
    seen["card"] = await until(page, f"(c => c && c.kind === 'none' && c.acts && c)({CARD})")  # E1
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)")
    await until(page, "document.getElementById('pane').classList.contains('panel-open')")
    seen["panel"] = await page.eval("getComputedStyle(document.getElementById('tabs')).borderBottomColor")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    key = await page.eval("window.__ade.state().rows[0].key")                # a row
    await command(page, "select", {"session": key}); await asyncio.sleep(1.0)  # selected
    seen["selected"] = await page.eval("(c => [c && !c.hidden && c.dataset.kind === 'none', "
                                       "document.getElementById('pane').hasAttribute('data-empty')])"
                                       "(document.querySelector('#session-tab .pane-card'))")  # E3
    return seen


async def verdict_checks(person, _app) -> dict:
    """E2."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)
    card = await until(page, "(c => c && c.kind !== 'none' && c)(window.__ade.state().terminal.card)", 15)
    await asyncio.sleep(0.6)                                                 # drawn
    return {"pushed": card, "card": await page.eval(CARD)}


def test_the_pane_where_nothing_is_selected(tmp_path, request):
    """E1-E3."""
    seen = run_pair(tmp_path, request, ("look",), look_checks)               # nothing selected
    seen["verdict"] = run_pair(tmp_path, request, ("no_claude",), verdict_checks)  # Claude Code absent
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    card = seen["card"]                                                      # E1
    # Catches: the pressed mark kept while the list has rows, a mark without its aura, or the parts out of order.
    assert card["mark"] == {"cls": "card-mark card-first", "size": [128, 128], "aura": True, "order": True}
    # Catches: the old title or a line drawn on the page, or the actions missing (two: the scene left no session).
    assert (card["title"], card["lines"], card["acts"]) == (None, [], 2)
    # Catches: the rule left over nothing, or not drawn again under a panel's title (lit: the panel has the keys).
    assert (card["empty"], card["under"], seen["panel"]) == (True, "rgba(0, 0, 0, 0)", seen["accent"])
    # Catches: the mark or the empty state left on after a row is selected.
    assert seen["selected"] == [False, False]
    v = seen["verdict"]                                                      # E2
    # Catches: the mark or the actions drawn on every card, or a verdict's words replaced by the start card's.
    assert (v["card"]["mark"], v["card"]["acts"], v["card"]["title"], v["card"]["lines"]) == (
        None, 0, v["pushed"]["title"], v["pushed"]["lines"])
