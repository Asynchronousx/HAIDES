"""The session rows' menu, its entries and its acts (the person: «a basic menu with new, rename, archive/delete or
history that opens the respective functionalities»), in headless Chrome at 1440×900 on the fake app with the scene
`waits`, every command the page sends recorded with its arguments. A right press on a session row opens «Pin» ·
«Rename» · «Hide» ‖ «New session in waits» · «History» (its start: `test_start_here.py`; the ground's menu and its
«New session», which opens the panel: `test_sessions_menu_targets.py`); a right press opens and selects no session.
«History» opens its panel (History open already stays open); «Rename» opens the
row's field, ↵ sends one `rename`, Esc none, the edit mode left as it was; «Hide» pressed once sends nothing and
reads «again to hide · esc cancel» in a box of the same size, pressed again sends one `hide` of that row; Esc after the
first press removes nothing and a new menu starts un-armed; a row that leaves the list while armed closes the menu.
No menu on a row's trash nor on an open rename field; the row keeps its band while its menu is open, across a push
that redraws the list. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sessions_menu.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import unfolded                                      # the manager, the keys in the list
from tests.e2e.pane_page import command, settle                              # a command as the page sends it; a pause
from tests.e2e.sessions_menu_page import (AGAIN, BANDED, BOX, FIELD, IN_FIELD, KEYS, MENU, MODE_ON, PANEL, PENCIL,
                                          SELECTED, choose, esc, press, record, row, row_menu, run, sent,
                                          to_list)                           # the shared means
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import BUSY, DONE, FLIP, LONG, NEW, SHORT      # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW_MENU = row_menu("waits")                                                 # a session row's, its folder named


async def entries(person) -> dict:
    """A session row's menu, closed by Esc; nothing sent, nothing selected."""
    page, seen = person.page, {"selected": await person.page.eval(SELECTED)}  # the page; the selection before
    seen["row"] = await press(person, row(DONE))                             # a session row
    await person.shot("sessions-menu-01-row"); await esc(person)
    seen["sent"], seen["selected_after"] = await sent(page), await page.eval(SELECTED)  # a right press is no press
    return seen


async def panels(person) -> dict:
    """«History» from a row, then again with History open (a row's start is `test_start_here.py`'s)."""
    page, seen = person.page, {}                                             # the page; per step
    await press(person, row(LONG)); await choose(person, "History")          # the history panel
    seen["history"] = await until(page, f"{PANEL} === 'history' && 'history'", 5)
    await press(person, row(SHORT)); await choose(person, "History")         # asked again while open
    await settle(0.4); seen["again"] = await page.eval(PANEL)                # still open (never the clock's toggle)
    await person.key("Escape"); await until(page, f"{PANEL} === null", 5)    # closed
    seen["sent"] = await sent(page)                                          # the panels' own reads alone
    return seen


async def rename(person) -> dict:
    """«Rename» with the mode off: ↵ (one `rename`), Esc (none); with the mode on: ↵, the mode still on."""
    page, seen = person.page, {}                                             # the page; per step
    await to_list(page); await press(person, row(DONE)); await choose(person, "Rename")  # the field, the mode off
    seen["field"] = [await until(page, FIELD, 5), await page.eval(IN_FIELD), await page.eval(MODE_ON)]
    await person.type("renamed by menu"); await person.key("Enter")          # saved
    seen["enter"] = [await sent(page, 1.0), await page.eval(FIELD), await page.eval(MODE_ON)]
    await press(person, row(LONG)); await choose(person, "Rename")           # another field
    await until(page, FIELD, 5); await person.key("Escape")                  # cancelled
    seen["esc"] = [await sent(page), await page.eval(FIELD), await page.eval(MODE_ON)]
    await page.eval(PENCIL); await settle(0.3)                               # the mode on
    await press(person, row(BUSY)); await choose(person, "Rename")           # a field in the mode
    await until(page, FIELD, 5); await person.key("Enter")                   # saved as it stands
    seen["mode_on"] = [await sent(page, 1.0), await page.eval(MODE_ON)]      # one rename, the mode kept
    return seen


async def targets(person) -> dict:
    """In the mode, a right press on a row's trash opens nothing; on an open rename field, no menu of ours."""
    page, seen = person.page, {}                                             # the page; per step
    seen["trash"] = await press(person, f"{row(NEW)} .row-act", 0.5)         # the trash
    seen["trash_sent"] = await sent(page)                                    # not armed, nothing sent
    await page.eval(PENCIL); await settle(0.3)                               # the mode off
    await press(person, row(NEW)); await choose(person, "Rename")            # a field
    await until(page, FIELD, 5)                                              # open
    seen["field"] = [await press(person, "#sessions .rename-field", 0.5), await page.eval(IN_FIELD)]  # the field's
    await person.key("Escape"); await settle(0.3)                            # cancelled
    seen["field_sent"] = await sent(page)                                    # nothing
    return seen


async def remove(person) -> dict:
    """«Hide» twice on FLIP; once then Esc on LONG; LONG's menu again starts un-armed."""
    page, seen = person.page, {}                                             # the page; per step
    await to_list(page); await press(person, row(FLIP)); before = await page.eval(BOX)  # the box un-armed
    await choose(person, "Hide")                                           # the first press
    seen["first"] = {"menu": await page.eval(MENU), "sent": await sent(page), "same": await page.eval(BOX) == before}
    await person.shot("sessions-menu-02-armed")
    await choose(person, AGAIN)                                              # the second
    seen["second"] = {"menu": await page.eval(MENU), "sent": await sent(page, 1.0)}
    seen["listed"] = await until(page, f"!{KEYS}.includes({json.dumps(FLIP)}) && {KEYS}", 5)  # gone
    await press(person, row(LONG)); await choose(person, "Hide"); await esc(person)  # armed, then Esc
    seen["esc"] = await sent(page)                                           # nothing removed
    seen["reopened"] = await press(person, row(LONG))                        # un-armed
    await choose(person, "Hide")                                           # a first press again
    seen["again"] = {"menu": await page.eval(MENU), "sent": await sent(page)}  # nothing sent
    await esc(person)                                                        # closed
    return seen


async def band(person) -> dict:
    """SHORT's band while its menu is open, across a push that redraws the list; then SHORT leaves while armed."""
    page, seen = person.page, {}                                             # the page; per step
    await press(person, row(SHORT)); seen["open"] = await page.eval(BANDED)  # banded
    await command(page, "stop", {"session": BUSY})                           # a row's state changes: the list redrawn
    await until(page, f"window.__ade.state().rows.find((r) => r.key === {json.dumps(BUSY)}).state !== 'working'", 8)
    await settle(0.4); seen["redrawn"] = [await page.eval(BANDED), await page.eval(MENU)]
    await choose(person, "Hide"); await page.eval("window.__args.splice(0)")  # armed; the record emptied
    await command(page, "hide", {"session": SHORT})                          # the row leaves, by the check's own call
    seen["left"] = [await until(page, f"{MENU} === null && 'closed'", 5), await page.eval(BANDED)]
    seen["left_sent"] = await sent(page, 1.0)                                # the check's one call, nothing more
    return seen


async def checks(person, _app) -> dict:
    """Every value read once, then judged."""
    await unfolded(person)                                                   # the manager, the keys in the list
    await record(person.page)                                                # every command from here
    return {"entries": await entries(person), "panels": await panels(person), "rename": await rename(person),
            "targets": await targets(person), "remove": await remove(person), "band": await band(person)}


def test_the_menu_of_each_target_and_each_act(tmp_path, request):
    """Every value read once, then judged."""
    seen = run(tmp_path, request, ("waits",), checks)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    e, p, r, t, m, b = (seen[n] for n in ("entries", "panels", "rename", "targets", "remove", "band"))
    # Catches: an entry missing, added, dimmed into the list or reordered; a right press that opens or selects a row.
    assert e["row"] == ROW_MENU, e
    assert e["sent"] == [] and e["selected_after"] == e["selected"], e
    # Catches: a panel not opened; «History» closing an open History (the clock's toggle); a menu that sends anything
    # but the panel's own reads (the history's rows).
    assert (p["history"], p["again"]) == ("history", "history"), p
    assert [c for c in p["sent"] if c[0] not in ("history",)] == [], p
    # Catches: a field not focused, a second `rename`, the mode turned on by the menu or left on after.
    assert r["field"] == ["made-up finished", True, False], r
    assert r["enter"] == [[["rename", {"session": DONE, "label": "renamed by menu"}]], None, False], r
    assert r["esc"] == [[], None, False], r
    assert r["mode_on"] == [[["rename", {"session": BUSY, "label": "made-up works"}]], True], r
    # Catches: a menu on the trash (or the trash armed by a right press); a menu of ours over the rename field.
    assert t["trash"] is None and t["trash_sent"] == [], t
    assert t["field"] == [None, True] and t["field_sent"] == [], t
    # Catches: a first press that sends or closes; a box that changes size; a second that sends twice or another row.
    assert m["first"] == {"menu": ["Pin", "Rename", *ROW_MENU[2:4], AGAIN, "|", "New session in waits", "History"], "sent": [], "same": True}, m
    assert m["second"] == {"menu": None, "sent": [["hide", {"session": FLIP}]]}, m
    assert FLIP not in m["listed"], m
    # Catches: Esc after the first press removing; a pending press surviving its menu.
    assert m["esc"] == [] and m["reopened"] == ROW_MENU, m
    assert m["again"] == {"menu": ["Pin", "Rename", *ROW_MENU[2:4], AGAIN, "|", "New session in waits", "History"], "sent": []}, m
    # Catches: the band lost while open, or lost when a push redraws the row; a menu left open on a row that left.
    assert b["open"] == [SHORT] and b["redrawn"] == [[SHORT], ROW_MENU], b
    assert b["left"] == ["closed", []] and b["left_sent"] == [["hide", {"session": SHORT}]], b
