"""The notices of a session that is in a window of its own, on the fake app with the scenes `notice_stack` and
`apart` in headless Chrome: they come from the main window's page alone, none while its own window has the keyboard, and
a press on one brings that window to the front. No desktop notification is made; no session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_apart_notice.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import own_page, raised                            # its page; what the parent was asked
from tests.e2e.notice_page import LINES, lines_until, moved, ready           # a row moved on; the lines as drawn
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_notify_page import restart                               # a row's next state
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notice_stack import FIRST, SECOND                    # two rows that come to need you

pytestmark = pytest.mark.browser                                             # collected only with --e2e
KEYBOARD = """((has) => { document.hasFocus = () => has;
  Object.defineProperty(document, 'hidden', {get: () => false, configurable: true});
  window.dispatchEvent(new Event(has ? 'focus' : 'blur')); return has; })""" # the desktop's word, played
FRONT = "(window.__ade.state().apart || []).some((one) => one.front)"        # as the main window was told


async def noticed(person, tmp) -> dict:
    """One out: its event with its window in front, another's, its own again, its window behind; that one pressed."""
    main, seen = person.page, {}                                             # the main window
    await ready(person)                                                      # the calm row in the pane
    own = await own_page(person, FIRST)                                      # out
    await person.front(main)                                                 # a page behind draws nothing
    await own.eval(f"{KEYBOARD}(true)")                                      # its person types there
    await until(main, FRONT)
    await moved(main, FIRST, "needs")                                        # seen where it happens
    await main.eval("new Promise((done) => setTimeout(done, 400))")          # a line would be drawn by now
    seen["none"] = await main.eval(LINES)
    seen["events"] = await own.eval("window.__ade.state().events.length")    # none enters its page
    await moved(main, SECOND, "needs")                                       # another one
    seen["front"] = [line["key"] for line in await lines_until(main, [SECOND])]  # that one alone
    await own.eval(f"{KEYBOARD}(false)")                                     # its window is behind now
    await until(main, f"!{FRONT}")
    await restart(main, FIRST)                                               # it works again
    await moved(main, FIRST, "needs")                                        # and needs you once more
    seen["behind"] = [line["key"] for line in await lines_until(main, [FIRST])]
    seen["own"] = await own.eval(LINES)                                      # no line there
    await main.eval(f"document.querySelector('#notice .notice-line[data-key=\"{FIRST}\"]').click()")  # pressed
    seen["raised"] = await raised(tmp, FIRST)                                # its own window
    seen["selected"] = await main.eval("window.__ade.state().view.selected") # the main window's stays
    return seen


def test_a_session_in_its_own_window_is_noticed_once_and_only_when_it_is_behind(tmp_path, request):
    # Catches: a notice of what its person is looking at, one in each window, or a press that selects the session in the
    # main window, where its terminal is not.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, ("notice_stack", "apart"), lambda person, app: noticed(person, tmp), tmp=tmp)
    assert seen["none"] == []                                                # its person sees it there
    assert (seen["events"], seen["front"], seen["behind"], seen["own"]) == (0, [SECOND], [FIRST], [])
    assert seen["raised"] == [FIRST] and seen["selected"] != FIRST
