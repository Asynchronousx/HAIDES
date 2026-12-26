"""How the field of `in` begins and what it takes, in headless Chrome at 1440×900 on the fake app, with real presses and
keys. A start the page sends is held by the test and never run. The first key on the value itself: `test_new_session_keys`.

G1. (`field`) A press on `in`: the field is empty with the keys in it, its dim line says which folder ↵ keeps, the known
    folders stand under it with that one first. Enter on the empty field keeps it, the keys in the prompt.
G2. `/`, `~`, a pasted path and a dead key's `~` are read as they are written, and a path edited in its middle keeps the
    rest; a field emptied by hand lists the known folders again.
G3. A press on `~/` cannot be made where folders are known; a row pressed is taken at once.
G4. The page told of the third system: a drive and a share stand as typed.
G5. (`field`, `empty`) No session listed: the list of `in` stands open with the keys in its field and the home's folders in
    it; Enter takes nothing and says why; the arrows pass the home itself; a press takes it. A folder that is listed
    meanwhile takes nobody's place.
G6. A CLI that offers little: the same field.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_begin.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # held with a key
from tests.e2e.clip_page import clipboard_on                                 # the clipboard
from tests.e2e.new_session_page import NEW, holds, press_folder, press_line  # the panel as drawn; a press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.reader_page import heard                                      # what a screen reader is given
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_folder_field import HOLD, ON, STARTED                    # starts held; the list's rows
from tests.e2e.test_third_page import SERVED                                 # every push names the third system
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.update_page import again                                      # a new page life
from tests.unit.model.test_complete_shell import HOME_NAMES                  # the made-up home's folders

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LITTLE = "tests.fakes.clis.few_abilities"                                    # the scene of a CLI that offers little
OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
ALL = "[...document.querySelectorAll('.folder-names .folder-name')].map((e) => e.dataset.name)"  # the home's row too
LOOK = f"""(() => {{ const q = (s) => document.querySelector(s), f = q('.other-folder'), p = {NEW};
  return {{ holds: f.value, at: f.selectionStart, dim: q('.folder-said').dataset.line || '', open: p.open, focus: p.focus,
    folder: p.folder, rows: {ALL} }}; }})()"""                               # as drawn
PASTE = {"type": "rawKeyDown", "key": "v", "code": "KeyV", "windowsVirtualKeyCode": 86, "modifiers": CTRL,
         "commands": ["paste"]}                                              # Ctrl+V, with what a browser does at it
KNOWN = ["~/code/billing", "~/old-docs/notes", "~/code/shop-app", "~/work/billing-docs"]  # the scene's, by their latest start


async def opened(person) -> None:
    """The panel, its starts held."""
    await person.page.eval(HOLD); await person.page.eval(OPEN_NEW)           # recorded, never run; `+`
    await holds(person.page, "p.lines.length > 1"); await settle(0.4)        # drawn, answered


async def look(person, pause: float = 0.45) -> dict:
    """The list and the value once the answer is there."""
    await settle(pause)                                                      # typing's pause, then the answer
    return await person.page.eval(LOOK)


async def written(person, text: str) -> dict:
    """The field emptied by keys, then `text` typed."""
    await person.key("a", CTRL); await person.key("Backspace")               # as a person empties it
    await person.type(text)                                                  # one key at a time
    return await look(person)


async def every_way(person, _app) -> dict:
    """G1 to G3."""
    page, seen = person.page, {}                                             # the page; step → as drawn
    await unfolded(person)                                                   # 1440×900
    await until(page, "window.__ade.state().panels.folders.length === 4")    # the scene's rows
    await clipboard_on(person); await opened(person)                         # a paste of the page's own; the panel
    await press_line(person, "in"); seen["begins"] = await look(person)      # G1
    seen["heard"] = (await heard(page, ".other-folder"))[0]
    await person.key("Enter"); seen["kept"] = await look(person)
    await press_line(person, "in")                                           # G2
    for text in ("/", "~", "/home/user/code", "zzz"):
        seen[text] = await written(person, text)
    seen["emptied"] = await written(person, "")
    await page.eval("navigator.clipboard.writeText('/home/user/work').then(() => 1)")
    await page.send("Input.dispatchKeyEvent", PASTE); seen["paste"] = await look(person)
    await written(person, "")                                                # a `~` typed with a dead key: composed
    await page.send("Input.imeSetComposition", {"text": "~", "selectionStart": 1, "selectionEnd": 1})
    await page.send("Input.insertText", {"text": "~"}); seen["dead key"] = await look(person)
    await written(person, "~/code/billing")                                  # a path edited in its middle
    for _ in "/billing": await person.key("ArrowLeft")
    for _ in "code": await person.key("Backspace")
    seen["edited"] = await look(person)
    await written(person, ""); await press_folder(person, KNOWN[1]); seen["pressed"] = await look(person)  # G3
    seen["started"] = await page.eval(STARTED)
    return seen


def test_the_field_begins_empty_and_takes_what_is_written(tmp_path, request):
    """G1 to G3, every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("field",), every_way)                # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first, begins = KNOWN[0], seen["begins"]                                 # the folder there is; the list as it opens
    # Catches: a text to be deleted before a name can be typed; the folder there is lost from sight; another order.
    assert begins == {"holds": "", "at": 0, "dim": f"↵ keeps {first}", "open": "in", "focus": "other-folder",
                      "folder": first, "rows": KNOWN}, begins
    assert {k: seen["heard"].get(k) for k in ("role", "name", "more")} == {
        "role": "combobox", "name": "Folder", "more": f"enter keeps {first}"}
    # Catches: Enter by habit that takes something else, or that starts.
    assert (seen["kept"]["open"], seen["kept"]["folder"], seen["kept"]["focus"]) == (None, first, "new-first-prompt")
    # Catches: no way to the root or to the home; a path of its own changed; a paste or a dead key's letter lost.
    for name, text in (("/", "/"), ("~", "~"), ("/home/user/code", "/home/user/code"), ("paste", "/home/user/work"),
                       ("dead key", "~")):
        assert (seen[name]["holds"], seen[name]["dim"]) == (text, text), (name, seen[name])
    assert (seen["zzz"]["dim"], seen["zzz"]["rows"]) == ("no folder matches", []), seen["zzz"]
    assert (seen["emptied"]["rows"], seen["emptied"]["dim"]) == (KNOWN, f"↵ keeps {first}"), seen["emptied"]
    # Catches: the middle name of a path deleted, and with it what stands round it.
    assert (seen["edited"]["holds"], seen["edited"]["at"]) == ("~//billing", 2), seen["edited"]
    assert (seen["pressed"]["open"], seen["pressed"]["folder"]) == (None, KNOWN[1]) and seen["started"] == [], seen["pressed"]


async def third_system(person, _app) -> dict:
    """G4."""
    page, seen = person.page, {}                                             # the page; text → as drawn
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": SERVED})  # every push names it
    await again(page)                                                        # from the page's first one
    await until(page, "window.__ade.state().host === 'windows'", 10)         # named
    await unfolded(person); await opened(person); await press_line(person, "in"); await settle(0.4)
    for text in ("C:", "D:/data", "\\\\server", "code", "/"):
        seen[text] = (await written(person, text))["holds"]
    return seen


def test_on_the_third_system_a_drive_and_a_share_stand_as_typed(tmp_path, request):
    # Catches: a drive or a `\` of a share lost or changed on its way into the field.
    seen = run_pair(tmp_path, request, ("field",), third_system)             # one run
    assert all(text == holds_ for text, holds_ in seen.items()) and len(seen) == 5, seen


PUSHED = """((name) => import('./js/store.js').then(({ getState, setState }) => { const s = getState();
  setState({...s, panels: {...s.panels, folders: [{path: `/home/user/${name}`, shown: `~/${name}`}]}}); return 1; }))"""
                                                                             # the one folder known now


async def nothing_to_choose(person, _app) -> dict:
    """G5."""
    page, seen = person.page, {}                                             # the page; step → as drawn
    await unfolded(person); await opened(person)                             # no session is listed
    seen["opened"] = await look(person); await person.shot("folder-begin-nothing-open")
    await person.key("Enter"); seen["enter"] = await look(person)            # nothing to start in
    await person.key("ArrowDown"); seen["arrow"] = [await page.eval(ON), (await look(person))["open"]]
    await person.key("ArrowUp"); await person.type("cod"); await page.eval(f"{PUSHED}('work')")  # listed meanwhile
    seen["one appears"] = await look(person); await person.key("Enter"); seen["taken"] = await look(person)
    await person.key("Escape"); await page.eval(f"{PUSHED}('nine')")         # another panel, another folder known
    await opened(person); seen["next"] = (await look(person))["folder"]
    return seen


async def the_home(person, _app) -> dict:
    """G5: a press on the home itself, and its start."""
    page = person.page                                                       # the page
    await unfolded(person); await opened(person); await click(person, ".folder-names .folder-name[data-home]")
    now = await holds(page, "p.open === null"); await person.key("Enter"); await settle(0.8)
    return {"folder": now["folder"], "started": await page.eval(STARTED)}


def test_with_no_folder_known_the_list_stands_open(tmp_path, request):
    """G5: a first start, where the folder is the first thing to say."""
    seen = run_pair(tmp_path, request, ("field", "empty"), nothing_to_choose)  # that home, and no session at all
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    opened_ = seen["opened"]
    # Catches: the keys in the prompt while there is no folder to start in; an empty list to choose from.
    assert (opened_["open"], opened_["focus"], opened_["folder"], opened_["holds"]) == ("in", "other-folder", "which folder?", "")
    assert opened_["rows"] == ["~/", *HOME_NAMES], opened_
    # Catches: a session one Enter away from the whole home; an Enter that says nothing; a light on the home.
    assert (seen["enter"]["dim"], seen["enter"]["folder"]) == ("choose a folder first", "which folder?"), seen["enter"]
    assert seen["arrow"] == [HOME_NAMES[0], "in"], seen["arrow"]
    # Catches: the folder a person types exchanged for the first one that is listed meanwhile.
    assert (seen["one appears"]["holds"], seen["one appears"]["folder"]) == ("cod", "which folder?"), seen["one appears"]
    assert (seen["taken"]["folder"], seen["taken"]["open"], seen["taken"]["focus"]) == ("~/code", None, "new-first-prompt")
    assert seen["next"] == "~/nine", seen["next"]                            # catches: a choice that outlives its panel


def test_the_home_itself_is_taken_by_a_press(tmp_path, request):
    # Catches: the way to a start in the whole home lost with the rule that keeps it from habit.
    seen = run_pair(tmp_path, request, ("field", "empty"), the_home)         # one run
    assert seen == {"folder": "~", "started": ["/home/user"]}, seen


async def with_another(person, _app) -> dict:
    """G6."""
    await unfolded(person); await opened(person); await press_line(person, "in"); seen = {"begins": await look(person)}
    await person.type("~/Doc"); await settle(0.45); await person.key("Enter"); await holds(person.page, "p.open === null")
    await person.key("Enter"); await settle(0.8)
    return {**seen, "started": await person.page.eval(STARTED)}


def test_a_cli_that_offers_little_has_the_same_field(tmp_path, request):
    # Catches: a part of the field that waits for what Claude Code alone offers (its models, its agent view).
    seen = run_pair(tmp_path, request, ("field", LITTLE), with_another)      # one run
    assert seen["begins"]["rows"] == KNOWN and seen["started"] == ["/home/user/Documents"], seen
