"""Who waits, for how long, and one key to go there, in headless Chrome on the fake
app with the scene `waits` (two waits seeded twelve and three minutes back): the head says `2 need you` and, in an
element of its own after it, the oldest wait; each orange row's second line says its words and then, in an element of
its own, its wait; `w` goes through the orange rows longest wait first and round, the focus kept in the list; the key
menu shows `w` only while a row is orange. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_waits.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import LONG, NEW, SHORT                        # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HEAD = """(() => { const need = document.querySelector('#sessions .label-need');
  const waited = document.querySelector('#sessions .need-waited');
  return {need: need.hidden ? null : need.textContent, waited: waited && !waited.hidden ? waited.textContent : null}; })()"""
ROW = """(k => { const e = document.querySelector(`#sessions .row[data-key="${k}"]`); const w = e.querySelector('.waited');
  return {words: e.querySelector('.words').textContent, waited: w && !w.hidden ? w.textContent : null,
          line: e.querySelector('.line + .line').innerText.replace(/\\s+/g, ' ').trim()}; })"""  # one row's second line
MENU = "document.querySelector('.menu-keys').innerText.replace(/\\s+/g, ' ').trim()"  # the key menu's words
WHERE = "(() => { const a = document.activeElement; return a && a.closest('#sessions') ? 'list' : (a ? a.id || a.tagName : null); })()"


async def checks(person, _app) -> dict:
    """The head and the rows; `w` three times; the menu with and without a row that waits."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    seen["head"] = await until(page, f"(h => h.waited && h)({HEAD})", 10.0)  # the head with the oldest wait
    seen["rows"] = {k: await page.eval(f"{ROW}({json.dumps(k)})") for k in (LONG, SHORT, NEW)}
    seen["menu"] = await page.eval(MENU)                                     # with rows that wait
    await person.shot("waits-01-head-and-rows")
    seen["w"] = []                                                           # after each `w`
    for _ in range(3):
        await person.key("w")                                                # the key, in the list
        await settle(0.6)                                                    # selected and drawn
        seen["w"].append([await page.eval("window.__ade.state().view.selected"), await page.eval(WHERE)])
    for key in (LONG, SHORT):                                                # nobody waits any more
        assert (await command(page, "stop", {"session": key}))["ok"]
    seen["calm_head"] = await until(page, f"(h => h.need === null && h)({HEAD})", 10.0)
    seen["calm_menu"] = await page.eval(MENU)                                # without a row that waits
    await person.shot("waits-02-nobody-waits")
    return seen                                                              # for the assertions


def test_the_head_the_rows_w_and_the_menu(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no age said for who waits, or the count's own words changed by it.
    assert seen["head"] == {"need": "2 need you", "waited": " · 12m"}
    # Catches: the wait written into the words (a test or the layer reading `.words` would see it), or a calm row aged.
    assert seen["rows"] == {LONG: {"words": "needs approval", "waited": " · 12m", "line": "waits needs approval · 12m"},
                            SHORT: {"words": "asks a question", "waited": " · 3m", "line": "waits asks a question · 3m"},
                            NEW: {"words": "", "waited": "", "line": "waits"}}  # at rest: the folder alone
    # Catches: `w` going by the list's order, never round, or taking the focus from the list.
    assert seen["w"] == [[LONG, "list"], [SHORT, "list"], [LONG, "list"]]
    # Catches: `w` in the menu while nobody waits, or missing while someone does.
    assert "w waiting" in seen["menu"] and "w waiting" not in seen["calm_menu"]
    assert seen["calm_head"] == {"need": None, "waited": None}               # the head says nothing either


async def without_w(person, _app) -> dict:
    """With a stored map that has no `w`: the head, the menu, and `w` pressed in the list."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    seen["head"] = await until(page, f"(h => h.waited && h)({HEAD})", 10.0)  # who waits, as with the default map
    seen["menu"] = await page.eval(MENU)                                     # no key to go there
    seen["keys"] = await page.eval("Object.values(window.__ade.state().keys).includes('page:waiting')")
    await person.key("w")                                                    # a key the map does not name
    await settle(0.6)
    seen["selected"] = await page.eval("window.__ade.state().view.selected")  # nothing selected by it
    return seen                                                              # for the assertions


def test_a_stored_key_map_without_w_shows_no_w_and_the_head_still_says_who_waits(tmp_path, request):
    """`keys.json` replaces the default map whole (`usecases/settings`); the app writes none."""
    seen = run_pair(tmp_path, request, ("waits", "waits_keys"), without_w)  # the two scenes, in order
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a `w` drawn from the page's own list of keys rather than the map, or the head's wait tied to the key.
    assert seen["head"] == {"need": "2 need you", "waited": " · 12m"} and seen["keys"] is False
    assert "waiting" not in seen["menu"] and seen["selected"] is None        # no `w`, and `w` does nothing
