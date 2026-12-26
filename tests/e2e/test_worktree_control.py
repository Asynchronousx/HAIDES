"""The Files head, quieter (the person: «the git worktree dropdown menu looks amazing but it's too noisy: need to go on
the git icon click because i dont want to see it everytime»), in headless Chrome at 1440×900 on the fake app, row
`00000002` selected. Every press is a real one; every command the page sends is recorded; no session is started.

W1. (`worktrees`: three) No `<n> worktrees ▾` control in the page; the folder's path is words (no pointer, a press sends
    and opens nothing); the branch's icon is the family's `git-branch`, a bar's sign, with a dot of 4 fifteenths of it
    and 4 px above it; under the pointer it takes the accent, with no box and no ring.
W2. A left press on the icon sends one `worktrees` and opens the list of three; again: closed, nothing sent.
W3. At 240 px the icon and its dot stand whole inside the head.
W4. (`worktrees` + `bar_pass_one_tree`: one) No dot; a left press opens the list of one.
W5. (`worked_folders`: no repository, folders worked in) `folders` in the branch's place, with the dot; a
    left press opens the list of three.
W6. The branch's name hidden: the list ends with «show the branch's name»; ↓ to it and ↵ send `toggle-branch`, the
    name is shown, the list closes; with the name shown, no such row.
W7. The name hidden and a `worktrees` read that answers no row: a left press on the icon opens the list with «show the
    branch's name» alone, and its press shows the name.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_worktree_control.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sign_sizes import BAR                                         # how large a sign is, by its place
from tests.e2e.test_branch_worktrees import press                            # a real press of a button
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DOT = round(BAR * 4 / 15, 1)                                                 # the dot's own grid is 15 units a sign (js/files)
ROW = "00000002"                                                             # a row of the default fixture
HEAD = """(() => { const h = document.querySelector('#files .section-head'), hr = h.getBoundingClientRect();
  const shown = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none' && !e.closest('[hidden]');
  const r2 = (v) => Math.round(v * 100) / 100, root = h.querySelector('.root');
  const icon = [...h.querySelectorAll('.branch-icon, .folder-icon')].find(shown) || null;
  const out = {chip: document.querySelectorAll('.wt-switch').length, root: getComputedStyle(root).cursor, words: root.innerText};
  if (!icon) return {...out, icon: null, dot: null};
  const ir = icon.getBoundingClientRect(), cs = getComputedStyle(icon), px = parseFloat(cs.paddingLeft), py = parseFloat(cs.paddingTop);
  const d = {left: ir.left + px, top: ir.top + py, w: ir.width - 2 * px, h: ir.height - 2 * py};
  const inside = (b) => b.left >= hr.left - 0.5 && b.right <= hr.right + 0.5 && b.top >= hr.top - 0.5 && b.bottom <= hr.bottom + 0.5;
  const dot = icon.querySelector('.opener-dot'), dr = dot && shown(dot) ? dot.getBoundingClientRect() : null;
  return {...out, icon: {kind: icon.classList.contains('branch-icon') ? 'git-branch' : 'folders',
      sign: icon.dataset.icon, cells: !!icon.querySelector('.cells-rest path'), size: [r2(d.w), r2(d.h)],
      colour: cs.color, inside: inside(ir), title: (icon.querySelector('title') || {}).textContent || null},
    dot: dr && {size: [r2(dr.width), r2(dr.height)], after: r2(dr.left - (d.left + d.w)), above: r2(d.top - dr.top),
      fill: getComputedStyle(dot).fill, inside: inside(dr)}}; })()"""      # the head as drawn
LIT = """(e => { const c = getComputedStyle(e); return [c.color, c.backgroundColor, c.boxShadow]; })(
  document.querySelector('#files .branch-icon'))"""                       # the icon under the pointer
LIST = """(() => { const b = document.querySelector('#files .wt-list'); if (!b || b.hidden) return null;
  return [...b.querySelectorAll('.wt-row, .wt-name')].map((r) => r.classList.contains('wt-name') ? ['name', r.innerText, r.classList.contains('on')]
    : ['row', r.dataset.folder, r.classList.contains('on')]); })()"""      # the list's rows, when open
NAME = "(n => n.hidden ? null : n.textContent)(document.querySelector('#files .branch > span'))"  # the branch's words
EMPTY = """(() => { const f = window.fetch; window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null');
  if (b && b.name === 'worktrees') return Promise.resolve(new Response(JSON.stringify({ok: true, result: []}),
    {headers: {'Content-Type': 'application/json'}})); } catch (e) {} return f(url, opts); }; return 1; })()"""  # no row
SHOW_NAME = "show the branch's name"                                         # the list's last row while hidden


async def ready(person) -> None:
    """The manager, the row selected, its Files head drawn; every command recorded from now on."""
    page = person.page                                                       # the page
    await unfolded(person, ROW)                                              # the bar shown, the row attached
    await until(page, "!!window.__ade.state().panels.files && !document.getElementById('files').hidden", 10.0)
    await settle(0.8)
    await page.eval(SENT); await page.eval(TAKE)                             # recorded from now on


async def three(person, _app) -> dict:
    """W1, W2, W6, then W3 at 240 px."""
    page, seen = person.page, {}                                             # the page; per step
    await ready(person)                                                      # the head drawn
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("text", "raised", "line", "dim", "accent")}
    seen["head"] = await page.eval(HEAD)                                     # W1
    await person.shot("wt-head-01")
    await press(person, "#files .root", "left"); await settle(0.6)           # a press on the path
    seen["path_press"] = [await page.eval(TAKE), await page.eval(LIST)]      # nothing sent, nothing opened
    await press(person, "#files .branch-icon", "left")                       # W2: the icon
    seen["open"] = [await until(page, LIST, 5.0), await page.eval(TAKE)]
    await settle(0.3)                                                        # the 120 ms colour change ended
    seen["lit"] = await page.eval(LIT)                                       # the pointer still over it
    await person.shot("wt-head-02-open")
    await press(person, "#files .branch-icon", "left"); await settle(0.6)    # again
    seen["again"] = [await page.eval(LIST), await page.eval(TAKE)]           # closed, nothing sent
    await press(person, "#files .branch > span", "left")                     # W6: the name hidden
    await until(page, f"{NAME} === null", 5.0); await page.eval(TAKE)
    await press(person, "#files .branch-icon", "left")                       # the list, its last row
    seen["hidden_list"] = await until(page, f"(l => l && l.length === 4 && l)({LIST})", 5.0)
    await person.shot("wt-head-03-show-the-name")
    for _ in range(3):                                                       # down to the last row
        await person.key("ArrowDown"); await settle(0.2)
    seen["on_name"] = await page.eval(LIST)                                  # the name's row chosen
    await page.eval(TAKE); await person.key("Enter")                         # picked
    seen["picked"] = [await until(page, f"{NAME}", 5.0), await page.eval(LIST)]
    seen["picked"].append([name for name, _args in await page.eval(TAKE) if name != "worktrees"])
    await press(person, "#files .branch-icon", "left")                       # the name shown: no such row
    seen["shown_list"] = await until(page, LIST, 5.0)
    await person.key("Escape"); await settle(0.4)
    assert (await command(page, "widths", {"bar": 240}))["ok"]               # W3: the narrowest bar
    await until(page, "Math.round(document.getElementById('bar').getBoundingClientRect().width) === 240", 5.0)
    await settle(0.8)
    seen["narrow"] = await page.eval(HEAD)                                   # whole inside the head
    await person.shot("wt-head-04-narrow")
    return seen                                                              # for the assertions


def test_the_branch_icon_is_the_one_opener_with_its_dot(tmp_path, request):
    """W1, W2, W3, W6: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("worktrees",), three)                # three worktrees
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    roles = seen["roles"]                                                    # as drawn
    h = seen["head"]                                                         # W1
    # Catches: the chip still in the page (or only hidden by a sheet), the path still a control.
    assert h["chip"] == 0 and h["root"] != "pointer" and h["words"] == "~/project-1"
    assert seen["path_press"] == [[], None]
    # Catches: another icon, another size or weight, a dot missing, misplaced, or drawn by the sheet at another size.
    assert {k: h["icon"][k] for k in ("kind", "sign", "cells", "size", "colour", "inside")} == {
        "kind": "git-branch", "sign": "git-branch", "cells": True, "size": [BAR, BAR], "colour": roles["dim"], "inside": True}
    assert h["icon"]["title"] == ("Worktrees, and folders this session worked in: the list; right-click shows or "
                                  "hides the branch's name")
    assert h["dot"] == {"size": [DOT, DOT], "after": round(BAR / 15, 1), "above": DOT, "fill": roles["text"], "inside": True}
    # Catches (W2): a press that sends nothing or more than one read, a list of another length, no hover state, or a
    # second press that opens again.
    assert [r[0] for r in seen["open"][0]] == ["row"] * 3 and seen["open"][1] == [["worktrees", {"session": ROW}]]
    assert seen["lit"] == [roles["accent"], "rgba(0, 0, 0, 0)", "none"]          # the colour alone: no box, no ring
    assert seen["again"] == [None, []]
    # Catches (W6): the name hidden for good (no way back through the list), the row read as a worktree, or a pick
    # that does not show the name and close the list.
    assert [r[0] for r in seen["hidden_list"]] == ["row", "row", "row", "name"] and seen["hidden_list"][3][1] == SHOW_NAME
    assert seen["on_name"][3] == ["name", SHOW_NAME, True]
    assert seen["picked"] == ["main", None, ["toggle-branch"]]
    assert [r[0] for r in seen["shown_list"]] == ["row", "row", "row"]
    # Catches (W3): the icon or its dot pushed out of the head, or cut, at the narrowest bar.
    assert seen["narrow"]["icon"]["inside"] is True and seen["narrow"]["dot"]["inside"] is True


async def one(person, _app) -> dict:
    """W4, then W7: the name hidden and a read with no row."""
    page, seen = person.page, {}                                             # the page; per step
    await ready(person)                                                      # the head drawn
    seen["head"] = await page.eval(HEAD)                                     # no dot
    await press(person, "#files .branch-icon", "left")                       # a left press
    seen["open"] = await until(page, LIST, 5.0)                              # the list of one
    await person.key("Escape"); await settle(0.4)
    await press(person, "#files .branch > span", "left")                     # W7: the name hidden
    await until(page, f"{NAME} === null", 5.0)
    await page.eval(EMPTY); await page.eval(TAKE)                            # the read answers no row
    await press(person, "#files .branch-icon", "left")                       # a left press
    seen["empty"] = await until(page, LIST, 5.0)                             # the name's row alone
    await person.shot("wt-head-05-name-row-alone")
    await press(person, "#files .wt-list .wt-name", "left")                  # its press
    seen["shown"] = [await until(page, f"{NAME}", 5.0), await page.eval(LIST),
                     [name for name, _args in await page.eval(TAKE) if name != "worktrees"]]
    return seen                                                              # for the assertions


def test_one_worktree_has_no_dot_and_the_name_stays_reachable(tmp_path, request):
    """W4, W7: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("worktrees", "bar_pass_one_tree"), one)  # one worktree
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (W4): a dot with nothing behind it, or a press that opens nothing with one worktree.
    assert seen["head"]["dot"] is None and seen["head"]["icon"]["kind"] == "git-branch"
    assert [r[0] for r in seen["open"]] == ["row"]
    # Catches (W7): a failed or empty read leaving the name hidden for good.
    assert seen["empty"] == [["name", SHOW_NAME, True]]
    assert seen["shown"] == ["main", None, ["toggle-branch"]]


async def folders(person, _app) -> dict:
    """W5: no repository, folders worked in."""
    page, seen = person.page, {}                                             # the page; per step
    await ready(person)                                                      # the head drawn
    await until(page, "!!window.__ade.state().panels.files.worktrees", 10.0); await settle(0.6)
    seen["roles"] = {"text": await page.eval(f"{ROLE}('text')")}
    seen["head"] = await page.eval(HEAD)                                     # `folders` with its dot
    await person.shot("wt-head-06-folders")
    await press(person, "#files .wt-folders", "left")                        # a left press
    seen["open"] = await until(page, LIST, 5.0)                              # the list of three
    return seen                                                              # for the assertions


def test_a_folder_that_is_no_repository_shows_folders_in_the_branchs_place(tmp_path, request):
    """W5: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("worked_folders",), folders)         # no repository
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: nothing to open the list from where there is no branch, or a dot missing there.
    assert seen["head"]["icon"]["kind"] == "folders" and seen["head"]["icon"]["size"] == [BAR, BAR]
    assert seen["head"]["icon"]["title"] == "Worktrees, and folders this session worked in: the list"  # no right press
    assert seen["head"]["dot"]["size"] == [DOT, DOT] and seen["head"]["dot"]["fill"] == seen["roles"]["text"]
    assert [r[0] for r in seen["open"]] == ["row"] * 3
