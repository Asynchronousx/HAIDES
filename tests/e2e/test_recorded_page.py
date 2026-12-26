"""Lost sessions on the page: headless Chrome on the fake app with the scene `recorded`. Two sessions the
last run recorded open are left out of the list: they are drawn at their place among the listed rows, asleep (dim, not
orange, `still`), and selecting one shows the `asleep` card with no pty. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_recorded_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from ade.model.session import WORDS_ASLEEP                                   # a recorded row's words
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.recorded import DONE, GO, LOST_BG, LOST_I, WORKS     # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """(() => [...document.querySelectorAll('#sessions .row')].filter((r) => !r.hidden).map((r) => {
  const s = window.__ade.state().rows.find((x) => x.key === r.dataset.key);
  return {key: r.dataset.key, still: r.classList.contains('still'), dot: r.querySelector('.dot').className,
          words: ['.words', '.words-more'].map((part) => r.querySelector(part).textContent).join('')
            + r.querySelector('.where-ends').textContent.slice(r.querySelector('.words').textContent ? 0 : 3),
          orange: r.querySelector('.words').classList.contains('orange'),
          recorded: s.recorded, actions: s.actions}; }))()"""                 # each row as drawn and as pushed
PANE = """(() => { const t = window.__ade.state().terminal;
  return {kind: t.kind, card: t.card && t.card.kind, need_you: window.__ade.state().need_you,
          drawn: !document.querySelector('.pane-card').hidden}; })()"""   # the pane as pushed and drawn


async def checks(person, _app) -> dict:
    """The list as drawn once both lost rows are there; then an arrow onto each lost row."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await until(page, "window.__ade.state().rows.filter((r) => r.recorded).length === 2", 15.0)  # drawn
    seen["rows"] = await page.eval(ROWS)                                     # as drawn
    await person.shot("recorded-01-list")
    for key in (LOST_BG, LOST_I):                                            # an arrow onto each
        await command(page, "select", {"session": key})                      # as the list's arrow sends it
        await until(page, f"(t => t.card && t.card.kind === 'asleep' && t.session === {json.dumps(key)})"
                          "(window.__ade.state().terminal)")                # its card
        seen[key] = await page.eval(PANE)                                    # the pane then
    await person.shot("recorded-02-asleep-card")
    return seen                                                              # for the assertions


def test_lost_sessions_are_drawn_asleep_at_their_place_and_open_no_pty(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("recorded",), checks)                # the scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    rows = seen["rows"]                                                      # as drawn
    # Catches: a lost session missing from the list, drawn at another place, or drawn as running or orange.
    assert [r["key"] for r in rows] == [WORKS, LOST_BG, LOST_I, DONE, GO]    # by the first start, newest first
    asleep = [r for r in rows if r["recorded"]]                              # the two lost rows
    assert [(r["key"], r["still"], r["dot"], r["words"], r["orange"], r["actions"]) for r in asleep] == [
        (LOST_BG, True, "dot dim", WORDS_ASLEEP, False, ["select", "hide", "rename"]),  # hidden, renamed
        (LOST_I, True, "dot dim", WORDS_ASLEEP, False, ["select", "hide", "rename"])]
    # Catches: a recorded row attached (it has no process), shown as another terminal's, or counted as needing you.
    for key in (LOST_BG, LOST_I):                                            # each lost row selected
        assert seen[key] == {"kind": None, "card": "asleep", "need_you": 0, "drawn": True}
