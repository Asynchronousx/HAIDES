"""The folders New session knows, in the list of `in`, on the fake app with the scene `folders` (fifteen folders that
sessions run in) in headless Chrome at 1440×900: the chosen one first, then by their latest start, with no count of
sessions; as many rows as there is room for, eight at most, and `… n more`; a wheel notch moves one row; ↓ keeps the lit
row in view and stops at the last, ↑ from the first lights none; the pointer and the keys share one light; a press takes a
row: the list closes, the value says it, the keys are in the prompt. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_table.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import holds, press_folder, press_line       # New session, as it is drawn
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.resume_page import OPEN_NEW                                   # `+`
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
KNOWN = "window.__ade.state().panels.folders.map((f) => f.shown)"            # as pushed, in their order
LIST = """(() => { const t = document.querySelector('#panel .folder-names'), more = t.querySelector(':scope > .list-more');
  const b = t.querySelector(':scope > .list-body').getBoundingClientRect(), all = [...t.querySelectorAll('.folder-name')];
  const whole = (r) => { const q = r.getBoundingClientRect(); return !r.hidden && q.top >= b.top - 0.5 && q.bottom <= b.bottom + 0.5; };
  const lit = all.filter((r) => r.classList.contains('on'));
  return { shown: all.filter(whole).map((r) => r.querySelector('.path').dataset.whole), text: all.map((r) => [...r.children].map((e) => e.dataset.whole ?? e.textContent).join(' ')),
    cut: all[0].textContent, fits: all[0].firstChild.scrollWidth <= all[0].firstChild.clientWidth,
    hint: more.hidden ? null : more.textContent, lit: lit.map((r) => r.dataset.name), litIn: lit.every(whole),
    keys: document.activeElement.className }; })()"""                        # the list as the person sees it
CENTRE = ("(r => [r.left + r.width / 2, r.top + r.height / 2])"
          "(document.querySelector('#panel .folder-names > .list-body').getBoundingClientRect())")  # the wheel's place
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out, drawn


async def seen_list(page) -> dict:
    """The list as drawn, once the page laid it out."""
    await page.eval(FRAMES)
    return await page.eval(LIST)


async def keys(person, key: str, times: int) -> dict:
    """`key` pressed `times` times; the list then."""
    for _ in range(times):                                                   # one at a time
        await person.key(key)
    return await seen_list(person.page)


async def checks(person, _app) -> dict:
    """The list opened by a press; the wheel, the arrows, the pointer, a press on a row."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)
    await until(page, f"{KNOWN}.length === 15"); seen["known"] = await page.eval(KNOWN)  # the scene's rows listed
    await page.eval(OPEN_NEW); await holds(page, "p.focus === 'new-first-prompt'")
    await press_line(person, "in"); await holds(page, "p.open === 'in'")
    seen["start"] = await seen_list(page); await person.shot("panel-table")
    x, y = await page.eval(CENTRE)                                           # over the rows
    await page.wheel(x, y, 100); seen["down"] = await seen_list(page)        # one notch down
    await page.wheel(x, y, -100); seen["up"] = await seen_list(page)         # and up
    seen["third"] = await keys(person, "ArrowDown", 3)
    seen["last"] = await keys(person, "ArrowDown", 14)                       # past the end
    await person.shot("panel-table-last")
    seen["none"] = await keys(person, "ArrowUp", 15)                         # over the first
    await press_folder(person, seen["known"][4])                             # a row in sight
    seen["taken"] = await holds(page, "p.open === null")
    return seen


def test_the_known_folders_scroll_and_a_press_takes_one(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders",), checks)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    known, start = seen["known"], seen["start"]
    # Catches: another order than the backend's, a count of sessions beside a folder, a list that grows with every
    # folder, or one that clips with no `… n more`; a row lit before anybody lit one (↵ would take it).
    assert start["text"] == known and start["shown"] == known[:8] and start["hint"] == "… 7 more", start
    assert start["lit"] == [] and start["keys"] == "other-folder"
    # Catches: a long folder that runs out of the list, or loses the end that tells it from the others.
    assert "…" in start["cut"] and start["cut"].startswith("~/work/a-made-up") and start["cut"].endswith("-end") and start["fits"]
    # Catches: a list the wheel does not turn, or turns by more than one row a notch.
    assert (seen["down"]["shown"], seen["down"]["hint"]) == (known[1:9], "… 6 more")
    assert (seen["up"]["shown"], seen["up"]["hint"]) == (known[:8], "… 7 more")
    # Catches: two lights, ↓ lighting a row that stays hidden below the list's edge, or one that goes round.
    lit = [(seen[one]["lit"], seen[one]["litIn"], seen[one]["keys"]) for one in ("third", "last", "none")]
    assert lit == [([known[2]], True, "other-folder"), ([known[14]], True, "other-folder"), ([], True, "other-folder")], lit
    assert seen["last"]["hint"] is None
    # Catches: a press that only lights the row, a list left open, or keys left in it.
    assert (seen["taken"]["folder"], seen["taken"]["focus"]) == (known[4], "new-first-prompt"), seen["taken"]
