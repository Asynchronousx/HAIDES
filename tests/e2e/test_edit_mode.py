"""The session list's edit mode, in headless Chrome on the fake app
with the scene `waits`, the focus in the list: the pencil and `m` enter, the tag `edit` shows, Esc leaves; ↵ opens a
field with the row's name; typed letters of the key map stay in it and send nothing; ↵ sends one `rename`, Esc none;
the field keeps its text across a push of the list; a click on a row sends `select` with neither `open` nor `now`, a
double press on its name opens the field; `d` twice hides; the key menu shows the mode's keys; outside the mode nothing of it
is drawn; Esc's order, a step per case; the reserved chord in the field gives the list its focus back. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_edit_mode.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_key_menu import IN_LIST                                  # the focus in the list
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import DONE, FLIP, NEW                         # three rows of the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SENT = """(() => { if (!window.__args) { window.__args = []; const f = window.fetch;
  window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null'); if (b && b.name)
  window.__args.push([b.name, b.args]); } catch (e) {} return f(url, opts); }; } return 1; })()"""  # name and args
TAKE = "window.__args.splice(0)"                                             # the commands sent since the last read
MODE = """({tag: (t => t ? !t.hidden : null)(document.querySelector('#sessions .label-edit')),
  pencil: !!document.querySelector('#sessions .section-head .pencil.on'),
  field: (f => f ? f.value : null)(document.querySelector('#sessions .rename-field')),
  menu: document.querySelector('#keymenu .menu-keys').innerText.replace(/\\s+/g, ' ').trim(),
  focus: document.activeElement && document.activeElement.className})"""   # the mode as drawn
PENCIL = "document.querySelector('#sessions .section-head .pencil').click()"  # a click on the pencil
FIELD_OPEN = "!!document.querySelector('#sessions .rename-field')"            # the field is open
SECOND = '#sessions .row[data-key="%s"] .line + .line'                       # a row's second line: not its name
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the list takes the keys


async def to_list(page) -> None:
    """The focus in the list, as the reserved chord gives it."""
    await page.eval(TO_LIST)                                                 # `ade:focus` list
    await until(page, IN_LIST, 5.0)                                          # there


async def press_on(person, selector: str) -> None:
    """A real click in the middle of the element `selector`."""
    box = await person.page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])("
                                 f"document.querySelector({json.dumps(selector)}).getBoundingClientRect())")
    await (await person.front()).mouse(box[0], box[1])                       # pressed and released


async def enter_and_leave(person) -> dict:
    """The pencil enters and Esc leaves; `m` enters; outside the mode nothing of it is drawn."""
    page, seen = person.page, {}                                             # the page; per case
    seen["off"] = await page.eval(MODE)                                      # before
    await page.eval(PENCIL); await settle(0.3)                               # the pencil
    seen["pencil"] = await page.eval(MODE)
    await to_list(page); await person.key("Escape"); await settle(0.3)       # Esc leaves
    seen["esc"] = [await page.eval(MODE), await page.eval(TAKE)]             # and sends nothing
    await person.key("m"); await settle(0.3)                                 # `m` enters
    seen["m"] = await page.eval(MODE)
    await person.shot("edit-01-on")
    return seen


async def rename_in_place(person) -> dict:
    """↵ on the selected row, letters typed, ↵ sends one `rename`; again, Esc sends none; the field across a push."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval(TAKE)                                                    # nothing recorded before
    await person.key("Enter"); await until(page, FIELD_OPEN, 5.0)            # the field, the name in it
    seen["opened"] = (await page.eval(MODE))["field"]
    await person.type("sdfnom")                                              # letters of the key map, typed
    await settle(0.3)
    seen["typed"] = [(await page.eval(MODE))["field"], await page.eval(TAKE)]  # in the field, nothing sent
    await person.key("Enter"); await settle(0.6)                             # saved
    seen["saved"] = [await page.eval(TAKE), (await page.eval(MODE))["field"]]
    await person.key("Enter"); await until(page, FIELD_OPEN, 5.0)            # again
    await person.type("xyz")                                                 # typed over the name
    await command(page, "restart", {"session": FLIP})                        # FLIP moves on: a push of the list
    await until(page, "window.__ade.state().rows.find((r) => r.key === %s).orange" % json.dumps(FLIP), 10.0)
    seen["pushed"] = (await page.eval(MODE))["field"]                        # the field survived it
    await page.eval(TAKE)
    await person.shot("edit-02-renaming")
    await person.key("Escape"); await settle(0.4)                            # cancelled
    seen["cancelled"] = [await page.eval(TAKE), (await page.eval(MODE))["field"], (await page.eval(MODE))["tag"]]
    return seen


async def clicks_and_hide(person) -> dict:
    """A click on a row selects it with neither `open` nor `now`; on its name, the field; `d` twice hides."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval(TAKE)
    await press_on(person, SECOND % DONE); await settle(0.6)                         # a row's click in the mode
    seen["click"] = [await page.eval(TAKE), await page.eval("window.__ade.state().view.selected")]
    from tests.e2e.double_press import double_press_on                       # a real double press
    await double_press_on(person, f'#sessions .row[data-key="{NEW}"] .name'); await until(page, FIELD_OPEN, 5.0)  # on a name
    seen["name_click"] = [(await page.eval(MODE))["field"], await page.eval(TAKE)]
    await person.key("q", CTRL)                                              # the reserved chord, in the field
    seen["reserved"] = [await until(page, IN_LIST, 5.0), (await page.eval(MODE))["field"]]
    await page.eval(TAKE)
    await to_list(page); await press_on(person, SECOND % DONE); await settle(0.4)    # DONE selected again
    await page.eval(TAKE)
    await person.key("d"); await settle(0.3); await person.key("d")         # twice
    await until(page, "!window.__ade.state().rows.some((r) => r.key === %s)" % json.dumps(DONE), 10.0)
    seen["hide"] = [n for n, _a in await page.eval(TAKE)]
    return seen


async def esc_order(person) -> dict:
    """Esc's order, one step a case: a pending press, a field, a panel, the mode, then `unfold`."""
    page, seen = person.page, {}                                             # the page; per case
    await to_list(page); await page.eval(TAKE)
    await person.key("d"); await settle(0.3); await person.key("Escape"); await settle(0.4)  # a pending press
    seen["pending"] = [(await page.eval(MODE))["tag"], await page.eval(TAKE)]
    await person.key("Enter"); await until(page, FIELD_OPEN, 5.0)
    await person.key("Escape"); await settle(0.4)                            # the field
    seen["field"] = [(await page.eval(MODE))["field"], (await page.eval(MODE))["tag"], await page.eval(TAKE)]
    await page.eval("document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'}))")  # a panel
    await until(page, "!document.getElementById('panel').hidden", 5.0)
    await to_list(page); await person.key("Escape"); await settle(0.4)      # the panel closes first
    seen["panel"] = [await page.eval("document.getElementById('panel').hidden"), (await page.eval(MODE))["tag"]]
    await page.eval(TAKE)                                                    # the panel's own `history` read
    await to_list(page); await person.key("Escape"); await settle(0.4)      # the mode
    seen["mode"] = [(await page.eval(MODE))["tag"], await page.eval(TAKE)]
    await to_list(page); await person.key("Escape"); await settle(0.4)      # then unfold
    seen["unfold"] = [n for n, _a in await page.eval(TAKE)]
    return seen


async def checks(person, _app) -> dict:
    """Each part in turn, from the list, NEW selected."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command and its arguments
    await person.key("ArrowDown")                                            # NEW selected
    await until(page, f"window.__ade.state().view.selected === {json.dumps(NEW)}", 5.0)
    await settle(0.5); await page.eval(TAKE)
    seen = {"enter": await enter_and_leave(person), "rename": await rename_in_place(person)}
    seen["clicks"] = await clicks_and_hide(person)
    seen["esc"] = await esc_order(person)
    return seen


def test_the_edit_mode_renames_in_place_hides_and_leaves_in_esc_s_order(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    e, r, c, x = seen["enter"], seen["rename"], seen["clicks"], seen["esc"]  # the four parts
    # Catches: a tag drawn outside the mode, a pencil or `m` that does nothing, an Esc that leaves nothing or unfolds.
    assert (e["off"]["tag"], e["off"]["pencil"], e["pencil"]["tag"], e["pencil"]["pencil"]) == (False, False, True, True)
    assert e["esc"][0]["tag"] is False and e["esc"][1] == [] and e["m"]["tag"] is True
    assert e["m"]["menu"] == "↵ rename d hide p pin esc done"          # the mode's keys only
    # Catches: a letter of the key map run as a command from the field, a rename sent twice or never.
    assert r["opened"] == "made-up newest finished" and r["typed"] == ["sdfnom", []]
    assert r["saved"] == [[["rename", {"session": NEW, "label": "sdfnom"}]], None]
    assert r["pushed"] == "xyz" and r["cancelled"] == [[], None, True]       # survived a push; Esc sent nothing
    # Catches: a click in the mode that opens or wakes (`now`), or a click on a name that opens the row.
    assert c["click"] == [[["select", {"session": DONE}]], DONE] and c["name_click"][1] == [["select", {"session": NEW}], ["select", {"session": NEW}]]
    assert c["name_click"][0] is not None and c["reserved"] == ["list", None] and c["hide"] == ["hide"]
    # Catches: Esc closing the wrong thing first, or the mode left before a panel.
    assert x["pending"] == [True, []] and x["field"] == [None, True, []] and x["panel"] == [True, True]
    assert x["mode"] == [False, []] and x["unfold"] == ["unfold"]
