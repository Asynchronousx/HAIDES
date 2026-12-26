"""New session's box as a screen reader is given them (the browser's own tree: `tests/e2e/reader_page.py`), and the
signs' line of Help's legend; in headless Chrome on the fake app with several CLIs, one of them signed out. The panel
with one account: `test_panels_read.py`.

R1. A value is a button by its word and what it holds («in, ~/shop»), told open or closed; an account's box is one choice
    of a group, by its CLI and its account, with «signed out» where it is so. No sign is read.
R2. The prompt, where the keys are, says the folder and the account a start is for, and that nobody is signed in where it
    is so. With the keys in the boxes, the one they are on is named; in the folder's field, the row.
R3. Help's legend ends with the signs of the CLIs there are, each once, and says where the rows have them; no such
    line while the rows have none. The key of the CLIs and their accounts is in the list of the keys, with one too.
R4. What the line under the box says is heard as it comes.
No session is started and no screen reader runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_read.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import holds, press_box, press_line          # the panel as drawn; a press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.reader_page import heard, pointed                             # the page as a reader is given it
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.unready_accounts", "tests.fakes.clis.in_repositories")  # Antigravity: signed out
SHOP, PROMPT, GROUP = "0000000a", "#panel .first-prompt", "#panel .choice-inner[data-row=account]"  # a row; two parts
LINE = "#panel .help-legend .help-row:last-child"                            # the signs' line
SIGNS = "[...document.querySelectorAll('#panel .cli-sign')].map((e) => e.ariaHidden === 'true')"  # each left out
TOLD = "document.getElementById('told').textContent"                   # what a reader hears last
HELP = f"""((line) => [line.offsetParent !== null, line.querySelectorAll('.cli-sign').length, line.lastChild.textContent,
  [...document.querySelectorAll('.help-keys .help-row')].filter((r) => r.textContent.includes('the CLIs and their accounts')).length])(
  document.querySelector('{LINE}'))"""                                       # drawn, its signs, its words; the key's line


async def checks(person, _app) -> dict:
    """R1 to R4."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await to_list(page); await person.key("n")
    await holds(page, "p.open === 'with' && p.lines.length === 4"); await settle()  # answered
    seen["lines"] = await heard(page, "#panel .choice-fold")
    seen["group"] = [(await heard(page, GROUP))[0], await heard(page, f"{GROUP} .choice-btn")]
    seen["signs"] = await page.eval(SIGNS)                                   # in the line and in its boxes
    seen["prompt"] = [(await heard(page, PROMPT))[0]["more"]]
    await press_box(person, "account", "=claude@work"); await holds(page, "p.lines[1] === 'with: work'"); await settle(0.6)
    seen["prompt"].append((await heard(page, PROMPT))[0]["more"])            # another account of the same CLI
    await press_line(person, "with"); await press_box(person, "account", "=agy")
    await holds(page, "p.go === '↵ sign in'"); await settle()
    seen["prompt"].append((await heard(page, PROMPT))[0]["more"]); seen["go"] = (await heard(page, "#panel .act.start"))[0]
    seen["told"] = await page.eval(TOLD)                                     # the line under the box, as it came
    await press_line(person, "with"); await person.key("ArrowLeft"); await settle()
    seen["on"] = await pointed(page, GROUP)                                  # the one before it, by a key
    await press_line(person, "in"); await settle(0.4); await person.key("ArrowDown"); await settle()
    seen["row"] = [await pointed(page, "#panel .other-folder"), (await heard(page, "#panel .other-folder"))[0]]
    await person.key("Escape")                                               # its list
    await person.key("Escape"); await to_list(page); await person.key("?")   # Help
    await until(page, "document.querySelectorAll('.help-keys .help-row').length > 1"); await settle(); seen["help"] = {}
    for place in ("several", "off"):                                   # told by a push, while it is open
        await command(page, "setting", {"name": "cli_icon", "value": place}); await settle(0.5)
        seen["help"][place] = await page.eval(HELP)
        seen["signs"] += await page.eval(SIGNS)                              # one of them is a letter
    return seen                                                              # for the assertions


def test_what_a_reader_is_given_of_the_accounts(tmp_path, request):
    """R1 to R3, one run."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a value that says nothing of what a start runs with, or not whether it is open.
    assert [(one["role"], one["name"], one["expanded"]) for one in seen["lines"]] == [
        ("button", "in, ~/shop", False), ("button", "with, Claude Code, personal", True), ("button", "model, Auto", False),
        ("button", "edits, this folder", False)], seen["lines"]
    group, boxes = seen["group"]
    # Catches: boxes that are no choice, an account whose lack only the eye sees, a sign read as a letter.
    assert (group["role"], group["name"]) == ("radiogroup", "Account") and {one["role"] for one in boxes} == {"radio"}
    assert [one["name"] for one in boxes if one["checked"]] == ["Claude Code, personal"], boxes
    assert [one["name"] for one in boxes][-2:] == ["Antigravity, signed out", "add a CLI or an account…"], boxes
    assert seen["signs"] and all(seen["signs"]), seen["signs"]
    # Catches: a start on another account that nobody hears of; a login that opens unannounced.
    assert seen["prompt"] == ["starts in ~/shop, with Claude Code, personal", "starts in ~/shop, with Claude Code, work",
                              "starts in ~/shop, with Antigravity, not signed in"], seen["prompt"]
    assert (seen["go"]["name"], seen["go"]["more"]) == ("sign in", seen["prompt"][2]), seen["go"]
    assert "its own login opens first, then the session starts" in seen["told"], seen["told"]
    # Catches: keys that move a light nobody hears of.
    assert seen["on"] == "OpenCode" and seen["row"][0] == "~/shop" and seen["row"][1]["name"] == "Folder", seen["row"]
    # Catches: signs in the list that Help explains at another place, or explains while there are none.
    assert seen["help"]["several"][0] is True and seen["help"]["several"][2] == "at the left of a session: the CLI it runs on", seen["help"]
    assert seen["help"]["off"][0] is False and seen["help"]["several"][3] == 1, seen["help"]
    assert seen["help"]["several"][1] == 5, seen["help"]                         # one of them only has its sessions left


async def alone(person, _app) -> dict:
    """Help with one CLI."""
    page = person.page                                                       # page 1
    await unfolded(person, SHOP); await to_list(page); await person.key("?")
    await until(page, "document.querySelectorAll('.help-keys .help-row').length > 1"); await settle()
    return {"help": await page.eval(HELP)}                                   # as drawn


def test_one_cli_has_its_sign_explained_and_its_key(tmp_path, request):
    """R3 with one account."""
    seen = run_pair(tmp_path, request, ("whole",), alone)                    # one run
    # Catches: a sign on every row that Help does not name; a key that works here and is not listed.
    assert (seen["help"][0], seen["help"][3]) == (True, 1), seen["help"]
