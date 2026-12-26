"""The Shell tab's shell ending by itself (as a person's shell does at `exit`), on the fake app with the scenes
`shell` and `shell_ends` (the stand-in ends once four bytes were typed into it) in headless Chrome at 1440×900: the
tab says so beside its words, once, and ↵ on them starts another. No session and no shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_tab_end.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import attached                                    # a row attached
from tests.e2e.shell_tab_page import IN_TAB, IN_TAB_SHELL, SHELL_TAB, TAB_RUNNING, TAB_WORDS, click  # the tab's
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE = "00000002"                                                             # a running row of the default fixture
ENDED = "shell: made-up-shell ended (exit code 0)\nno shell here: ↵ or a click starts one"  # its two lines, as the page has them


async def end_checks(person, _app) -> dict:
    """«Shell» clicked, four bytes typed (the stand-in ends), its words read; ↵ on them, another shell."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the session, its terminal live
    await click(person, SHELL_TAB)                                           # its Shell tab, its shell started
    await until(page, f"{TAB_RUNNING} && {IN_TAB_SHELL}", 15)                # drawn, the keys in it
    await person.type("abcd")                                                # four bytes: the stand-in ends
    seen["words"] = await until(page, f"!{TAB_RUNNING} && {TAB_WORDS}", 10)  # said in the tab
    seen["said"] = await until(page, "document.querySelector('#keymenu .said') && "
                                     "document.querySelector('#keymenu .said').innerText", 5)  # and once in the line
    seen["focus"] = await until(page, IN_TAB, 5)                             # the keys on the words
    await person.shot("shell-tab-end-01-said")
    await person.key("Enter")                                                # ↵ on them
    seen["again"] = await until(page, f"{TAB_RUNNING} && {IN_TAB_SHELL}", 15)  # another shell, the keys in it
    seen["note"] = await page.eval("window.__ade.state().shell_tab.note")    # cleared by the start
    return seen                                                              # for the assertions


def test_its_own_end_is_said_and_enter_starts_another(tmp_path, request):
    """E7 in one run."""
    seen = run_pair(tmp_path, request, ("shell", "shell_ends"), end_checks)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: an end not said, said without the tab's words, or the keys lost where ↵ cannot start another.
    assert seen["words"] == ENDED and seen["said"] == "shell: made-up-shell ended (exit code 0)"
    assert seen["focus"] is True and seen["again"] is True and seen["note"] is None
