"""The pair top line × the settings and help panels: while either
panel takes the centre, the line over the session names it at its left, in the tabs' place (no top line
region; the Session tab's word is the session's name), as it names `New session`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pair_topline_panels.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
TITLE = ("(document.getElementById('pane').classList.contains('panel-open') ? document.getElementById('pane-title') "
         ": document.querySelector('#tabs .tab-session .tab-text')).innerText")  # what the line names


async def title_checks(person, app) -> dict:
    """The settings panel opened from the key menu, then the help panel with `?`."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, "00000002")                                       # a session selected
    seen["session"] = await page.eval(TITLE)                                 # the session's name
    await click(person, ".tb-settings")                                    # the settings panel
    seen["settings"] = await until(page, f"document.getElementById('pane').dataset.panel === 'settings' && {TITLE}")
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('panel').hidden")             # gone
    await page.eval("document.activeElement && document.activeElement.blur()")  # the keys go to the page
    await person.key("?")                                                    # the help panel
    seen["help"] = await until(page, f"document.getElementById('pane').dataset.panel === 'help' && {TITLE}")
    return seen                                                              # for the assertions


def test_the_line_names_the_settings_and_help_panels(tmp_path, request):
    """`Settings` and `Help` at the line's left while their panel is open; the session's name otherwise."""
    seen = run_pair(tmp_path, request, ("files",), title_checks)
    assert seen["session"] == "made-up text 2"                               # the session's name first
    assert seen["settings"] == "Settings" and seen["help"] == "Help"         # then each panel's title
