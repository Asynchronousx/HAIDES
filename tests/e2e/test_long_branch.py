"""A long branch name in the Files head and in its list of worktrees: one line, cut in its middle, whole in the box of a
resting pointer. In headless Chrome on the fake app, scene `long_branches`: two branches that differ in their last
letters alone, at 240, 280 and 360 px, zoom 100 and 140.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_long_branch.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # one command; a pause for a push
from tests.e2e.test_branch_worktrees import press                            # a real press
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.long_branches import ONE, TWO                        # the two branches
from tests.fakes.scenes.worktrees import SIDE                                # the worktree beside the own one

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a row of the default fixture
HEAD = """(() => { const head = document.querySelector('#files .section-head'), name = head.querySelector('.branch > span');
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.height]; };
  return { text: name.textContent, title: name.title, whole: name.scrollWidth <= name.clientWidth, name: box(name),
    head: box(head), icon: box(head.querySelector('.branch-icon')), label: box(head.querySelector('.label')),
    path: head.querySelector('.root-text').textContent }; })()"""           # the head, as drawn
ROWS = """[...document.querySelectorAll('#files .wt-list .wt-row')].map((r) => { const b = r.querySelector('.wt-branch');
  const own = r.getBoundingClientRect(), last = r.lastElementChild.getBoundingClientRect();
  return { text: b.textContent, title: b.title, whole: b.scrollWidth <= b.clientWidth, in: last.right <= own.right,
    folder: r.firstChild.textContent }; })"""                               # the list's rows, as drawn


async def widths(person, _app) -> dict:
    """The head on each branch and the open list, at each width and zoom."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person, ROW)                                              # the bar shown, the row attached
    await until(page, f"document.querySelector('#files .branch > span').title.includes({json.dumps(ONE)})", 10.0)
    for zoom in (100, 140):                                                  # the two zooms
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]
        for wide in (240, 280, 360):                                         # the bar's narrowest, and wider
            assert (await command(page, "widths", {"bar": wide}))["ok"]
            await settle(0.5)                                                # drawn at that width
            case = seen[f"{wide} at {zoom}"] = {"one": await page.eval(HEAD)}  # the own worktree's branch
            await person.shot(f"branch-one-{wide}-{zoom}")
            await press(person, "#files .branch-icon", "left")               # the list
            await until(page, "document.querySelectorAll('#files .wt-list .wt-row').length === 3")
            await settle(0.4)                                                # read anew, drawn again
            case["rows"] = await page.eval(ROWS)
            await person.shot(f"branch-list-{wide}-{zoom}")
            await press(person, f"#files .wt-row[data-folder={json.dumps(SIDE)}]", "left")  # the other worktree
            await until(page, f"document.querySelector('#files .branch > span').title.includes({json.dumps(TWO)})")
            await settle(0.4)                                                # its path fitted too
            case["two"] = await page.eval(HEAD)
            await person.shot(f"branch-two-{wide}-{zoom}")
            assert (await command(page, "worktree", {}))["ok"]               # back to its own
            await until(page, f"document.querySelector('#files .branch > span').title.includes({json.dumps(ONE)})")
    return seen


def test_two_long_branches_stay_apart_on_one_line(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("long_branches",), widths)           # two long branches
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for case, now in seen.items():                                           # each width and zoom
        for which, name in (("one", ONE), ("two", TWO)):                     # each branch, in the head
            head = now[which]
            start, _, end = head["text"].partition("…")                      # its two ends
            # Catches: a name cut at its end or its start, wrapped on two lines, or under another part of the head.
            assert start and len(end) >= 2 and name.startswith(start) and name.endswith(end), (case, head)
            assert head["whole"] and head["name"][2] < 2 * head["icon"][2], (case, head)
            assert head["name"][1] <= head["head"][1] and head["icon"][0] >= head["label"][1], (case, head)
            assert name in head["title"], (case, head)                       # whole at a rest of the pointer
        # Catches: two branches that read the same.
        assert now["one"]["text"] != now["two"]["text"], (case, now)
        own, side, _agent = now["rows"]                                      # the list, in its order
        assert own["text"] != side["text"] and own["text"][-1] == "e" and side["text"][-1] == "o", (case, own, side)
        assert [own["title"], side["title"]] == [ONE, TWO] and all(r["whole"] and r["in"] and r["folder"] for r in now["rows"]), (case, now)
