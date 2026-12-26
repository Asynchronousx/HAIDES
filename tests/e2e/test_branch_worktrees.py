"""The two presses on the branch in the Files head (the person's words: «One of the two should open the menu, while
the other should expand the name of the worktree, that as today isnt showable in any way»): a LEFT press on the icon
opens the worktree list, a RIGHT press on the branch (its icon; its name too while the name is shown) shows or hides
the branch's name, and a left press on the name hides it. In headless Chrome at 1440×900 on the fake app, row
`00000002` selected. Every press is a real one through the browser's protocol; every command the page sends is
recorded; no session is started.

1. Scene `worktrees` (three): the dot on the icon; the two hints; a left press on the name hides it and opens no list;
   a right press on the icon shows it (one `toggle-branch`, the pushed `branch_shown` true, no list, the browser's
   own menu prevented), again hides it; a right press on the shown name hides it; a left press on the icon opens the
   list of three; with the list open a right press on the name only closes it (nothing sent, the name as it was, the
   press swallowed whole and its menu prevented); a pick of the side worktree sends `worktree` and the head says
   «other worktree».
2. Scenes `worktrees` and `bar_pass_one_tree` (one): no dot, and a left press on the icon opens a list of one, the
   session's own.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_branch_worktrees.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for a push
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.worktrees import AGENT, CHECKOUT, SIDE               # the own worktree, two others

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a row of the default fixture
MIDDLE = "(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector(%s).getBoundingClientRect())"
LIST = """(() => { const b = document.querySelector('#files .wt-list'); if (!b || b.hidden) return null;
  return [...b.querySelectorAll('.wt-row')].map((r) => r.dataset.folder); })()"""  # the list's rows, when open
MENUS = """(() => { if (!window.__menus) { window.__menus = []; window.__prevented = [];
  window.addEventListener('contextmenu', (e) => window.__menus.push(e.defaultPrevented));
  const keep = Event.prototype.preventDefault; Event.prototype.preventDefault = function () {
    if (this.type === 'contextmenu' && !window.__prevented.includes(this)) window.__prevented.push(this);
    return keep.call(this); }; } return 1; })()"""                         # a menu reaching the page; each one kept off
MENUS_SEEN = "[window.__menus.splice(0), window.__prevented.splice(0).length]"  # since the last read
SHOWN = "window.__ade.state().view.branch_shown"                             # the name shown, as pushed
HINTS = """[(t => t && t.textContent)(document.querySelector('#files .branch-icon title')),
  document.querySelector('#files .branch > span').title,
  (t => t && t.textContent)(document.querySelector('#files .folder-icon title'))]"""  # the icon's, the name's, folders'
ICON_HINT = "Worktrees, and folders this session worked in: the list; right-click shows or hides the branch's name"
NAME_HINT = "Branch main: click or right-click to hide it"                   # the name's hint: whole, and what a press does
FOLDERS_HINT = "Worktrees, and folders this session worked in: the list"     # the `folders` opener's: no right press
NAME = "(n => n.hidden ? null : n.textContent)(document.querySelector('#files .branch > span'))"  # the branch's words
CHIP = "(d => !!d && !d.hasAttribute('hidden'))(document.querySelector('#files .branch-icon .opener-dot'))"  # the dot
HEAD = "document.querySelector('#files .section-head').innerText"           # the head's words


async def press(person, selector: str, button: str) -> None:
    """A real press and release of `button` in the middle of `selector`."""
    page = await person.front()                                              # the page in front
    x, y = await person.page.eval(MIDDLE % json.dumps(selector))             # where it is drawn
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # over it
    for kind in ("mousePressed", "mouseReleased"):                           # down, then up
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button,
                                                     "buttons": 2 if button == "right" and kind == "mousePressed" else 0,
                                                     "clickCount": 1})        # as the browser would send it


async def ready(person) -> None:
    """The manager, the row selected, its branch drawn; every command and every context menu recorded."""
    page = person.page                                                       # the page
    await unfolded(person, ROW)                                              # the bar shown, the row attached
    await until(page, "(b => !!b && !b.hidden)(document.querySelector('#files .branch'))", 10.0)  # its branch
    await settle(0.6)
    await page.eval(SENT); await page.eval(MENUS); await page.eval(TAKE)     # recorded from now on


async def toggled(page, shown: bool) -> list:
    """After a right press: the pushed `branch_shown` waited for, then the name's words, the list, the flag, the
    commands sent and the menus."""
    await until(page, f"{SHOWN} === {'true' if shown else 'false'}", 5.0)    # as pushed
    await settle(0.6)                                                        # drawn; a wrong list would be open
    return [await page.eval(NAME), await page.eval(LIST), await page.eval(SHOWN), await page.eval(TAKE),
            await page.eval(MENUS_SEEN)]                                     # what the press did


async def three(person, _app) -> dict:
    """The left press on the name; the right presses on the icon and the name; the left press on the icon; a right
    press with the list open; a pick."""
    page, seen = person.page, {}                                             # the page; per step
    await ready(person)                                                      # the head drawn
    seen["chip"], seen["hints"] = await page.eval(CHIP), await page.eval(HINTS)  # the dot; the hints
    name = await page.eval(NAME)                                             # the branch's words
    await press(person, "#files .branch > span", "left"); await settle(0.8)  # a left press on its name
    seen["left"] = [name, await page.eval(NAME), await page.eval(LIST), await page.eval(TAKE)]
    await press(person, "#files .branch-icon", "right")                      # hidden: a right press on the icon
    seen["icon_shows"] = await toggled(page, True)                           # shown
    await person.shot("branch-01-right-press-shows")
    await press(person, "#files .branch-icon", "right")                      # shown: the icon again
    seen["icon_hides"] = await toggled(page, False)                          # hidden
    await press(person, "#files .branch-icon", "right"); await toggled(page, True)  # shown again
    await press(person, "#files .branch > span", "right")                    # shown: a right press on the name
    seen["name_hides"] = await toggled(page, False)                          # hidden
    await press(person, "#files .branch-icon", "right")                      # shown for the rest
    seen["back"] = await toggled(page, True)
    await press(person, "#files .branch-icon", "left")                       # a left press on the icon
    seen["list"] = [await until(page, LIST, 5.0), await page.eval(TAKE), await page.eval(MENUS_SEEN)]
    await person.shot("branch-02-left-press-list")
    await press(person, "#files .branch > span", "right"); await settle(0.8)  # the list open: a right press
    seen["open_right"] = [await page.eval(NAME), await page.eval(LIST), await page.eval(SHOWN), await page.eval(TAKE),
                          await page.eval(MENUS_SEEN)]                       # closed; nothing else
    await press(person, "#files .branch-icon", "left")                       # the list again
    await until(page, LIST, 5.0); await page.eval(TAKE)
    await press(person, f"#files .wt-row[data-folder={json.dumps(SIDE)}]", "left"); await settle(1.0)  # the side one
    seen["pick"] = [await page.eval(TAKE), await page.eval(LIST),
                    await until(page, f"(h => h.includes('other worktree') && h)({HEAD})", 5.0)]
    return seen


async def one(person, _app) -> dict:
    """One worktree: no dot; a left press on the icon opens a list of one."""
    page, seen = person.page, {}                                             # the page; per step
    await ready(person)                                                      # the head drawn
    seen["chip"] = await page.eval(CHIP)                                     # none with one
    await press(person, "#files .branch-icon", "left")                       # a left press on its icon
    seen["left"] = [await until(page, LIST, 5.0), await page.eval(TAKE), await page.eval(MENUS_SEEN)]
    await person.shot("branch-03-left-press-one")
    await press(person, f"#files .wt-row[data-folder={json.dumps(CHECKOUT)}]", "left"); await settle(1.0)  # its own
    seen["pick"] = [await page.eval(TAKE), await page.eval(LIST)]
    return seen


def test_the_right_press_shows_or_hides_the_name_and_the_left_press_opens_the_list_of_three(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("worktrees",), three)                # three worktrees
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    name = seen["left"][0]                                                   # the branch's words
    # Catches: a hint that says another press's job, or the `folders` opener told of a right press it does not have.
    assert seen["hints"] == [ICON_HINT, NAME_HINT, FOLDERS_HINT] and seen["chip"] is True
    # Catches: a left press on the name that lost its job (the name shown or hidden) or that opens the list.
    assert seen["left"][1] is None and seen["left"][2] is None and seen["left"][3] == [["toggle-branch", {}]]
    # Catches (the remark): a right press that opens the list, does not show or hide the name, or lets the menu.
    toggle, menu = [["toggle-branch", {}]], [[True], 1]                      # one command; the menu kept off
    assert seen["icon_shows"] == [name, None, True, toggle, menu]
    assert seen["icon_hides"] == [None, None, False, toggle, menu]
    assert seen["name_hides"] == [None, None, False, toggle, menu] and seen["back"] == [name, None, True, toggle, menu]
    # Catches: the left press on the icon no longer opening the list of three.
    assert seen["list"] == [[CHECKOUT, SIDE, AGENT], [["worktrees", {"session": ROW}]], [[], 0]]
    # Catches: a right press with the list open that also hides the name, sends anything, or lets the menu.
    assert seen["open_right"] == [name, None, True, [], [[], 1]]
    # Catches: a pick that sends another command than the list's (`worktree` with the folder), or stays open.
    assert seen["pick"][0] == [["worktree", {"path": SIDE}]] and seen["pick"][1] is None and seen["pick"][2]


def test_the_left_press_on_the_icon_opens_a_list_of_one(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("worktrees", "bar_pass_one_tree"), one)  # one worktree
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the dot's rule changed (drawn with one).
    assert seen["chip"] is False
    # Catches: a list opened only with two worktrees or more (the pushed rule).
    assert seen["left"] == [[CHECKOUT], [["worktrees", {"session": ROW}]], [[], 0]]
    # Catches: a pick of the own row that sends anything but the list's own pick, or keeps the list open.
    assert seen["pick"] == [[["worktree", {}]], None]
