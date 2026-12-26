"""New session where something is missing before anything can start, in headless Chrome at 1440×900 on the fake app.

B1. (`no_login`) Claude Code alone, on one account, with nobody signed in: `with Claude Code`, no model and nothing of
    where it edits, `↵ sign in`, and under the box one dim sentence. ↵ opens its login, and starts nothing.
B2. (`no_claude`) No CLI at all and no folder known: the list of `in` stands open with the keys in its field, the home's
    folders in it; `~/` stands over them for a press alone. ↵ on the empty field says why nothing happens. A folder
    taken: the list of `with` stands open, on the one line that adds a CLI, and the start starts nothing.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_first.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import holds, press_folder, record, sent     # the panel as drawn, what it sent
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """[...document.querySelectorAll('#panel .folder-name')].filter((e) => e.offsetParent)
  .map((e) => e.dataset.name)"""                                             # the list of `in`
ASKED = ("start", "account-login")                                           # what may go out here


async def out(person, _app) -> dict:
    """B1."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person); await record(page); await to_list(page); await person.key("n")
    seen["panel"] = await holds(page, "p.go === '↵ sign in'"); await person.shot("new-session-alone-signed-out")
    await person.key("Enter"); await until(page, "window.__ade.state().terminal.kind === 'login'", 10.0)
    seen["sent"] = await sent(page, *ASKED)
    return seen                                                              # for the assertions


def test_one_account_alone_with_nobody_signed_in(tmp_path, request):
    """B1."""
    seen = run_pair(tmp_path, request, ("whole", "no_login"), out)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    panel = seen["panel"]
    # Catches: a start offered that can only fail, since with one account nobody looks whether it is signed in.
    assert panel["lines"] == ["in: ~/shop", "with: Claude Code"] and panel["open"] is None, panel
    assert panel["said"] == "Claude Code is not signed in: its own login opens first, then the session starts", panel
    # Catches: a session started beside the login; a login of another account.
    assert seen["sent"] == [["account-login", {}]], seen["sent"]


async def none(person, _app) -> dict:
    """B2."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person); await record(page); await to_list(page); await person.key("n")
    seen["opens"] = await holds(page, "p.open === 'in'"); await until(page, f"({ROWS}).length > 1", 5.0)
    seen["rows"] = await page.eval(ROWS); await person.shot("new-session-no-cli-no-folder")
    await person.key("Enter"); await settle(0.4); seen["enter"] = await holds(page, "p.open === 'in'")
    await press_folder(person, seen["rows"][1]); seen["taken"] = await holds(page, "p.open === 'with'")
    await person.shot("new-session-no-cli"); await click(person, "#panel .act.start")
    seen["start"] = [await holds(page, "p.open === 'with'"), await sent(page, *ASKED)]
    return seen                                                              # for the assertions


def test_with_no_cli_and_no_folder_the_panel_asks_one_then_the_other(tmp_path, request):
    """B2."""
    seen = run_pair(tmp_path, request, ("whole", "no_claude"), none)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    opens = seen["opens"]
    # Catches: a first start whose keys are in a prompt that can go nowhere; the home itself one ↵ away.
    assert opens["lines"] == ["in: which folder?", "with: no CLI yet"] and opens["focus"] == "other-folder", opens
    assert len(seen["rows"]) > 1 and seen["enter"]["dim"] == "choose a folder first", seen
    # Catches: the second thing that is missing left for the person to find.
    taken = seen["taken"]
    assert taken["boxes"] == [["account", ["add a CLI or an account…"]]] and taken["focus"] == "account", taken
    # Catches: a start sent for no CLI; an agent view offered of a CLI that is not on this computer.
    assert seen["start"][1] == [], seen["start"]
    assert "agent view" not in (taken["resume"] or ""), taken                # nothing of it under the box
