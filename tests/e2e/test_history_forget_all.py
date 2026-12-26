"""The history cleared in one go («the history should be erased entirely in one click»): one control «forget all» at
the right of the history panel's head, drawn as a row's forget is, and like it pressed twice: a first press forgets
nothing and shows «again to forget all · esc cancel» in place of the head's note, as a row's pending press shows its words;
Esc then cancels it; a second press within five seconds sends `forget-all` once and the panel shows its empty line,
the control gone with the rows. In headless Chrome at 1440×900 on the fake app with the scenes `hidden` and
`forget_all` (Claude Code accepts each delete); no session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_history_forget_all.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_history_page import open_by_h                            # the panel opened by `h`
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HEAD = """(() => { const h = document.querySelector('#panel .panel-history > .field-head');
  const c = h && h.querySelector('.history-forget-all'); const r = c && c.getBoundingClientRect();
  return {words: h ? [...h.children].map((e) => e.innerText.trim()) : null,
    control: c ? {title: c.title, drawn: c.getClientRects().length > 0, icon: !!c.querySelector('svg.icon'),
      last: h.lastElementChild === c, cx: r.left + r.width / 2, cy: r.top + r.height / 2} : null,
    rows: document.querySelectorAll('#panel .history-row').length,
    empty: (e => !!e && !e.hidden && e.textContent)(document.querySelector('#panel .history-empty'))}; })()"""
NOTE = "the last first"                                                      # the head's note
PENDING = "again to forget all · esc cancel"                                        # the first press's words


async def press(person, at: dict) -> None:
    """A real press on the control, where it was drawn."""
    await (await person.front()).mouse(at["cx"], at["cy"])                   # pressed and released


def sent(names: list) -> list:
    """The commands sent but the panel's own reads."""
    return [n for n, _a in names if n not in ("history", "collapse")]        # what the presses sent


async def checks(person, _app) -> dict:
    """The head with the control; one press, Esc; two presses; the empty line."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)                                                    # every command and its arguments
    await open_by_h(person)                                                  # the panel, its rows
    seen["head"] = await page.eval(HEAD)                                     # the control at the head's right
    assert seen["head"]["control"], "no «forget all» in the history's head"  # nothing to press
    await person.shot("forget-all-01-head")
    await press(person, seen["head"]["control"]); await settle(0.3)          # a first press
    seen["armed"] = [await page.eval(HEAD), sent(await page.eval(TAKE))]     # its words, nothing sent
    await person.shot("forget-all-02-pending")
    await person.key("Escape"); await settle(0.3)                            # the pending press only
    seen["esc"] = [await page.eval(HEAD), sent(await page.eval(TAKE)), await page.eval(
        "!document.getElementById('panel').hidden")]                         # cancelled, the panel still open
    await press(person, seen["head"]["control"]); await settle(0.3)          # a first press again
    await press(person, seen["head"]["control"])                             # and the second
    seen["empty"] = await until(page, f"(h => h.empty && h)({HEAD})", 10.0)  # the empty line
    await settle(0.5); seen["sent"] = sent(await page.eval(TAKE))            # sent once
    return seen                                                              # for the assertions


def test_forget_all_pressed_twice_empties_the_history_and_esc_cancels_it(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden", "forget_all"), checks)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    head, (armed, armed_sent), (esc, esc_sent, still) = seen["head"], seen["armed"], seen["esc"]
    # Catches: no control, one in another place than the head's right, one not drawn as a forget (the trash).
    assert head["control"]["last"] is True and head["control"]["drawn"] is True and head["control"]["icon"] is True
    assert head["words"] == ["Hidden sessions", NOTE, "forget all"] and head["rows"] == 7
    # Catches: a first press that forgets (every hidden session gone at one press), or one that says nothing.
    assert armed["words"] == ["Hidden sessions", PENDING, "forget all"] and armed["rows"] == 7 and armed_sent == []
    # Catches: Esc that forgets, closes the panel with a press pending, or leaves the pending words.
    assert esc["words"] == ["Hidden sessions", NOTE, "forget all"] and esc["rows"] == 7 and esc_sent == []
    assert still is True
    # Catches: a second press that sends nothing or sends twice, rows left, or the control left with no row.
    assert seen["sent"] == ["forget-all"] and seen["empty"]["rows"] == 0 and seen["empty"]["control"]["drawn"] is False
    assert seen["empty"]["empty"] == "nothing hidden: a hidden session waits here"
