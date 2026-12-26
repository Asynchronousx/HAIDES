"""The page where the backend serves the second system's keys, in headless Chrome at 1440×900 on the fake app: Meta is
the main key, in a session's terminal and in the list, and nothing waits for a key's release while it is held (that
system may never tell of one). The harness puts the system's name and its first key map into every pushed state as it
arrives (`Page.addScriptToEvaluateOnNewDocument`, as `test_third_page.py` does); no hook in the page. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_second_page.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # the map, into the page

import pytest                                                                # the `browser` marker

from ade.model.keymap import default_keys, window_chords                     # the map the backend would push there
from ade.model.path_form import MACOS                                        # the system
from tests.e2e.cdp import CTRL, META, SHIFT                                  # modifier bits
from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.resume_page import OPEN_NEW                                   # `+`
from tests.e2e.shell_tab_page import SENT_ARGS                               # each command the page sends, kept
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.update_page import again                                      # a new page life

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # the guide's row
KEYS = default_keys(MACOS)                                                   # a first start's there
SERVED = f"""const parse = JSON.parse; JSON.parse = (text, ...more) => {{ const v = parse(text, ...more);
  if (v && v.type === 'state') Object.assign(v.state, {{ host: {json.dumps(MACOS)}, keys: {json.dumps(KEYS)},
    window_keys: {json.dumps(window_chords(KEYS))} }}); return v; }};"""      # every push, as that backend would send it
SENT = "window.__sentArgs.map(([name]) => name).filter((n) => /^zoom|^shell$|^unfold$/.test(n))"  # the window's own
MENU = "document.querySelector('#keymenu .menu-keys').textContent"           # the keys of the moment
HELP = """[...document.querySelectorAll('.panel-help .help-name')].map((el) => el.textContent)"""  # every chord it lists
LIMITS = """[...document.querySelectorAll('.panel-help .settings-note')].map((el) => el.textContent)"""  # its sentences
ARROWS = """[...document.querySelectorAll('#sessions .row-move')].map((el) => el.title || el.getAttribute('aria-label'))"""
FIELD = "document.querySelector('.other-folder')"                            # the field in the list of `in`
GREY = "document.querySelector('.other-ghost .ghost-rest').textContent"      # the grey rest as drawn
PANEL = "!!document.querySelector('.panel-new')"                             # the start panel is open


async def served(person) -> None:
    """The page reloaded with every push naming the second system, its commands kept."""
    page = person.page                                                       # the page
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": SERVED})  # from the page's first push
    await again(page)                                                        # a new life
    await until(page, "window.__ade.state().host === 'macos'", 10)           # named
    await page.eval(SENT_ARGS)                                               # each command from now on


async def pressed(person, *chords: "tuple[str, int]") -> list:
    """What the window's own commands were, once each chord was pressed and answered."""
    await person.page.eval("(window.__sentArgs.length = 0, 1)")              # from here
    for key, held in chords:                                                 # one after the other
        await person.key(key, held)                                          # pressed and released
        await asyncio.sleep(0.3)                                             # answered
    return await person.page.eval(SENT)                                      # in order


async def keys_checks(person, _app) -> dict:
    """The main key in the terminal and in the list, the chords that stay on Ctrl, a letter held with Meta."""
    page, seen = person.page, {}                                             # the page; what was found
    await served(person)                                                     # the second system's
    await unfolded(person, GUIDE)                                            # a session attached
    zoom = (("=", META), ("+", META | SHIFT), ("-", META), ("0", META))      # as that system's programs zoom
    await click(person, "#term")                                             # the keys are the session's
    seen["menu"] = await page.eval(MENU)                                     # what works there, drawn
    seen["terminal"] = await pressed(person, *zoom, ("s", META | SHIFT), ("s", META | SHIFT))  # and its shell, twice
    seen["ctrl"] = await pressed(person, ("=", CTRL), ("0", CTRL))           # Ctrl's are the session's there
    seen["back"] = await pressed(person, ("q", CTRL))                        # to the list: still Ctrl
    seen["list"] = await pressed(person, *zoom)                              # the keys are the list's
    await person.key("n", META)                                              # no chord of the map
    await asyncio.sleep(0.4)                                                 # it would be open by now
    seen["held n"] = await page.eval(PANEL)                                  # nothing opened
    await person.key("n")                                                    # the map's
    seen["n"] = await until(page, PANEL, 5.0)                                # open
    await person.key("Escape")                                               # closed: the keys are the session's
    await person.key("q", CTRL)                                              # to the list
    await person.key("?")                                                    # the help
    seen["help"] = await until(page, f"{HELP}.length > 10 && {HELP}", 5.0)   # its lines
    seen["limits"] = await page.eval(LIMITS)                                 # what it says of the keys it cannot pass on
    seen["arrows"] = sorted(set(await page.eval(ARROWS)))                    # the edit mode's two, their hints
    return seen                                                              # for the assertions


def test_meta_is_the_main_key_wherever_the_focus_is(tmp_path, request):
    # Catches: a zoom with Meta typed into the session or taken for a letter of the list, the shell's chord dead, the
    # way back to the list moved onto the system's «quit», or a letter held with Meta that runs the letter's command.
    seen = run_pair(tmp_path, request, ("whole",), keys_checks)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    zoom = ["zoom-in", "zoom-in", "zoom-out", "zoom-reset"]                  # one command a press
    assert seen["terminal"] == [*zoom, "shell", "shell"] and seen["list"] == zoom  # in both places
    assert seen["ctrl"] == [] and seen["back"] == ["unfold"]                 # Ctrl keeps the one it has
    assert seen["held n"] is False and seen["n"] is True                     # a letter alone is the list's
    # Catches: a chord read back in the map's own words, which no menu of that system writes.
    assert "⌃Qquickcommands" in seen["menu"].replace(" ", "")                     # the way back, in its signs
    assert {"⇧⌘S", "⌘+", "⌘0", "⌃⇥", "n", "↵"} <= {one for name in seen["help"] for one in name.split(" or ")}  # and the help's lines
    assert not [name for name in seen["help"] if "ctrl" in name or "meta" in name]  # none in words
    # Catches: a sentence or a hint that names a key by hand, in the first system's words; the browser's own keys told
    # as Control's where they are Command's.
    told = " ".join(seen["limits"])                                          # every sentence of the help
    assert "except ⌃Q (then" in told and "⌘0, ⌘= (the scale)" in told, told      # a session's own window, in the same signs
    assert not [word for word in ("ctrl", "shift", "alt", "meta") if word in told.lower()], told  # signs alone
    assert "⌘T, ⌘N and ⌘W are the browser's" in told and "⌃T, ⌃N and ⌃W do." in told, told  # whose each one is
    assert [hint.split(",")[0] for hint in seen["arrows"]] == [
        "Move this session down (⌥↓)", "Move this session up (⌥↑)"], seen["arrows"]  # as the key map has them


async def field_checks(person, _app) -> dict:
    """The grey rest of a folder's name, the cursor sent to the line's start by a key whose release never comes."""
    page, seen = person.page, {}                                             # the page; what was found
    await served(person)                                                     # the second system's
    await page.eval(OPEN_NEW); await until(page, "!!document.querySelector('.panel-new .choice-fold')")  # New session
    await press_line(person, "in"); await person.type("~/wo")                # typed in its list; its answer drawn
    seen["typed"] = await until(page, GREY, 5.0)                             # the rest of the name
    await page.send("Input.dispatchKeyEvent", {                              # pressed, as that system's keyboard says it
        "type": "rawKeyDown", "key": "ArrowLeft", "code": "ArrowLeft", "modifiers": META, "windowsVirtualKeyCode": 37,
        "commands": ["moveToBeginningOfLine"]})                              # what the key does in a field there
    await asyncio.sleep(0.4)                                                 # a few frames; no release is sent
    seen["cursor"], seen["after"] = await page.eval(f"{FIELD}.selectionStart"), await page.eval(GREY)  # both
    return seen                                                              # for the assertion


def test_the_grey_rest_follows_the_cursor_with_no_release(tmp_path, request):
    # Catches: the rest of a folder's name left drawn after Meta and an arrow moved the cursor away from the end, so
    # that it reads as part of the text.
    seen = run_pair(tmp_path, request, ("field",), field_checks)             # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    assert seen["typed"] and (seen["cursor"], seen["after"]) == (0, "")      # drawn at the end, gone from the start
