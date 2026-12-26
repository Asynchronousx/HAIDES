"""The filter's folders drawn from every push, in headless Chrome at 1440×900 on the fake app.
No session is started. A state is injected on a clone of the page's own (`js/store.setState`), read at once after it
(no other event between), the pointer moved by the browser's own `mouseMoved`.

1. Scene `folders_offer`. The offer follows the line AND `search` whatever came before: the folders put while the line
   is still closed, then the line opened with the same `search`, draw every folder line at once; the line closed with
   the folders still in `search` draws none; one push that brings both draws them (A1). Then a guard (A2): one folder
   offered none, three folders each with its count, one more row in one of them: that count alone changes.
2. Scene `folders_offer` in a short window (the list scrolls), a low row selected: the line opened shows the offer
   from its top, its first folder line in view (A5). In a tall one, where every row fits until the offer comes, the same
   (A6); the arrows bring a row into view afterwards.
3. Scenes `agents_row`, `view_row`: the agent view's row lit, the line opened: the offer first, the row not drawn
   while the line is open (`js/view_row` `shown`), first again once it closes (C8, a guard).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folders_steady.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders_offer import CAFE, LONG, PLAY_API, WORK_API  # the scene's folders

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LENS = ".filter-ctl"                                                         # the head's lens
LINES = """[...document.querySelectorAll('#sessions .filter-folder')].map((e) => [e.dataset.path,
  e.querySelector('.where').textContent, e.classList.contains('chosen')])"""  # each line as drawn
INJECT = """import('./js/store.js').then((m) => {{ const s = JSON.parse(JSON.stringify(window.__ade.state()));
  {body}; m.setState(s); return {lines}; }})"""                              # a clone changed, pushed, read at once
OPEN = "!!document.querySelector('#sessions .filter-folder')"                # the offer drawn
CLOSED = "document.querySelector('#sessions .filter-line').hidden && !document.querySelector('#sessions .filter-folder')"
PARTS = "#sessions :is(.filter-folder, .filter-folders-more, .filter-folders-gap)"  # every element of the offer
KEEP = """(() => { window.__kept = [...document.querySelectorAll('%s')]; window.__seen = []; if (window.__mo) window.__mo.disconnect();
  window.__mo = new MutationObserver((ms) => ms.forEach((m) => [...m.addedNodes, ...m.removedNodes].forEach((n) =>
    n.classList && /filter-folder/.test(n.className) && window.__seen.push(n.className.split(' ')[0]))));
  window.__mo.observe(document.querySelector('#sessions .list-body'), {childList: true}); return window.__kept.length; })()""" % PARTS
SAME = """(() => { const now = [...document.querySelectorAll('%s')]; return {same: now.length === window.__kept.length && now.every((e) =>
  window.__kept.includes(e)), made: now.filter((e) => !window.__kept.includes(e)).map((e) => e.className),
  mutations: window.__seen.splice(0)}; })()""" % PARTS                       # the nodes kept since `KEEP`, the moves
STEP = """import('./js/filter_folders.js').then((m) => { const body = document.querySelector('#sessions .list-body');
  const first = [...body.children].findIndex((e) => e.classList.contains('row'));
  return [m.elements(window.__ade.state()).length, first]; })"""            # the module's lines, what stands before
IN_VIEW = """(() => { const body = document.querySelector('#sessions .list-body'), b = body.getBoundingClientRect();
  const r = document.querySelector('#sessions .filter-folder').getBoundingClientRect();
  return {top: body.scrollTop, first: r.top >= b.top - 1 && r.bottom <= b.bottom + 1}; })()"""  # the offer's top in view


def inject(body: str) -> str:
    """The page script: `body` changes the clone `s`; the folder lines right after its push."""
    return INJECT.format(body=body, lines=LINES)                             # read in the same task as the push


def folders(*offer: "tuple[str, str, int]") -> str:
    """A `search.folders` value: (path, label, sessions) each."""
    return json.dumps([{"path": p, "label": label, "sessions": n} for p, label, n in offer])  # the pushed shape


async def pointer(person, path: str) -> None:
    """The pointer moved onto the folder line of `path` and left there."""
    x, y = await person.page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector("
                                  f"'#sessions .filter-folder[data-path=\"' + {json.dumps(path)} + '\"]').getBoundingClientRect())")
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # resting there
    await settle(0.2)                                                        # the hover drawn


async def drawn_from_every_push(person, _app) -> dict:
    """A1, then the guard A2."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0)                      # the backend's offer, as pushed
    await page.eval("(window.__F = JSON.parse(JSON.stringify(window.__ade.state().search)), 1)")  # kept
    await person.key("Escape"); await until(page, CLOSED, 5.0)               # closed for real
    seen["closed_with_folders"] = await page.eval(inject("s.search = window.__F"))  # the folders before the line
    seen["then_opened"] = await page.eval(inject("s.view.filter = ''"))      # the same search, the line open
    seen["then_closed"] = await page.eval(inject("s.view.filter = null"))    # the folders still there
    seen["closed_empty"] = await page.eval(inject("s.search = {...window.__F, text: null, keys: [], count: '', "
                                                  "folders: []}"))           # as a close ends
    seen["joined"] = await page.eval(inject("s.view.filter = ''; s.search = window.__F"))  # both in one push
    seen["one_folder"] = await page.eval(inject("s.search.folders = []"))    # rows of one folder: none offered
    three = folders((WORK_API, "work/api", 3), (CAFE, "café crème", 2), (PLAY_API, "play/api", 1))
    seen["three"] = await page.eval(inject(f"s.search.folders = {three}"))   # rows of three folders
    four = folders((WORK_API, "work/api", 3), (CAFE, "café crème", 2), (PLAY_API, "play/api", 2))
    seen["one_more"] = await page.eval(inject(f"s.search.folders = {four}"))  # one more row in play/api
    return seen


def test_the_offer_is_drawn_from_every_push_whatever_came_before(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), drawn_from_every_push)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    four, paths = [WORK_API, CAFE, LONG, PLAY_API], {k: [line[0] for line in v] for k, v in seen.items()}  # by path
    # Catches (A1): a redraw test blind to the line, which keeps a closed line's list when it opens with the same
    # `search`, or keeps the offer under a line that closed.
    assert paths["closed_with_folders"] == [] and paths["then_opened"] == four and paths["then_closed"] == []
    assert paths["closed_empty"] == [] and paths["joined"] == four
    # Catches (A2, a guard): an offer of one folder, a count drawn stale, a change of one count that reaches another.
    assert seen["one_folder"] == []
    assert seen["three"] == [[WORK_API, " · 3 sessions", False], [CAFE, " · 2 sessions", False],
                             [PLAY_API, " · 1 session", False]]
    assert seen["one_more"] == seen["three"][:2] + [[PLAY_API, " · 2 sessions", False]]


async def short_window(person, _app) -> dict:
    """A5: a short window, a low row selected, the lens pressed."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager
    await page.viewport(1440, 480); await settle(0.6)                        # the rows overflow; the room settled
    for key in ("000000a5", "000000a7"):                                     # a low row, selected in that room
        assert (await command(page, "select", {"session": key}))["ok"]; await settle(0.6)
    await settle(0.6)                                                        # brought into view
    scrolled = await page.eval("document.querySelector('#sessions .list-body').scrollTop")
    await press_head(person, LENS); await until(page, OPEN, 5.0); await settle(1.0)  # opened; every room settled
    return {"scrolled": scrolled, "in_view": await page.eval(IN_VIEW)}


def test_the_line_opened_in_a_short_window_shows_the_offer(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), short_window)    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (A5): the selection held in view at the room the line itself takes, scrolling the offer away.
    assert seen["scrolled"] > 0 and seen["in_view"] == {"top": 0, "first": True}


HELD = """((key) => { const body = document.querySelector('#sessions .list-body'), b = body.getBoundingClientRect();
  const r = document.querySelector(`#sessions .row[data-key="${key}"]`).getBoundingClientRect();
  return r.top >= b.top - 1 && r.bottom <= b.bottom + 1; })(window.__ade.state().view.selected)"""  # the selection in view
FITS = "!document.querySelector('#sessions .list-overflow')"                 # every row in view, no hint of more


async def tall_window(person, _app) -> dict:
    """A6: every row in view, the last one selected, the lens pressed; then the arrows."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager

    async def last_at(high: int) -> bool:
        """The window at this height, the first row selected, then the last one; whether every row is in view."""
        await page.viewport(1440, high); await settle(0.4)
        for at in (0, -1):
            key = await page.eval(f"window.__ade.state().rows.at({at}).key")
            assert (await command(page, "select", {"session": key}))["ok"]; await settle(0.7)
        return await page.eval(FITS)
    seen = {"fits": True}                                                    # nothing to scroll: the selection waits
    for high in range(700, 1000, 40):                                        # up to where the rows fit, the offer not
        seen["fits"] = await last_at(high)
        await press_head(person, LENS); await until(page, OPEN, 5.0); await settle(0.8)
        if seen["fits"] and not await page.eval(FITS):
            break
        await person.key("Escape"); await until(page, CLOSED, 5.0); await settle(0.3)
    seen.update(scrolls=not await page.eval(FITS), in_view=await page.eval(IN_VIEW))
    await command(page, "select", {"session": await page.eval("window.__ade.state().rows.at(-2).key")}); await settle(0.6)
    seen["moved"] = await page.eval(HELD)                                    # as an arrow moves it
    return seen


def test_the_line_opened_over_rows_that_all_fit_shows_the_offer(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), tall_window)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (A6): a selection that waited for a list that scrolls, brought into view by the offer's own lines.
    assert seen["fits"] and seen["scrolls"] and seen["in_view"] == {"top": 0, "first": True}
    assert seen["moved"] is True                                             # Catches: a list that follows no more


async def with_the_view(person, _app) -> dict:
    """The agent view lit, then the line opened and closed."""
    from tests.fakes.scenes.agents_row import GARDEN                         # the scene's folder
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await command(page, "agent-view", {"folder": GARDEN, "model": "opus", "effort": "high"})  # the view, lit
    await until(page, "!!document.querySelector('#sessions .row[data-key=\"agents\"].selected')", 10.0)
    first = "[...document.querySelector('#sessions .list-body').children].slice(0, 2).map((e) => e.dataset.key || e.className)"
    await press_head(person, LENS); await until(page, OPEN, 5.0)             # the line opened
    seen["open"] = await page.eval(first)                                    # the offer first
    await person.key("Escape"); await until(page, CLOSED, 5.0); await settle(0.4)
    seen["closed"] = await page.eval(first)                                  # the row first again
    return seen


def test_the_agent_views_row_is_never_drawn_with_the_offer(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "view_row"), with_the_view)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (C8, a guard): the view's row drawn among or after the offer, or lost at the close.
    assert seen["open"] == ["filter-folder", "filter-folder"] and seen["closed"][0] == "agents"
