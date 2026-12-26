"""A press that brings a session's terminal in front again gives it the keys, from a subagent (`main`) and from another
tab (the Session tab), as one on its row does, also when that session is open already: what is typed next is meant for
what stands there, and `s` in the list stops the session. A double press on that tab's name still renames it: its field
keeps what is typed."""
import json                                                                  # what was seen, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # two real presses
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import click_listed, settle                         # a row's click; a pause
from tests.e2e.test_closing_page import FOCUS                                # who has the keys
from tests.e2e.test_edit_mode import SENT, TAKE                              # the commands the page sent
from tests.e2e.test_files import click                                       # a real click on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.strip import ONE                                     # a session with one subagent

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOWN, TAB = "window.__ade.state().view.subagent", "window.__ade.state().view.tab"  # what stands under the tabs
AGENT, MAIN = "#strip .entry:not([data-agent=''])", "#strip .entry[data-agent='']"
FIELD = "(document.activeElement.className === 'name-field' ? document.activeElement.value : null)"  # as typed


async def typed(person) -> dict:
    """Who has the keys, and what one letter does."""
    await settle(0.5)
    had = await person.page.eval(FOCUS)
    await person.page.eval(TAKE); await person.type("s"); await settle(0.4)  # the first letter of a message
    return {"has": had, "sent": [name for name, *_ in await person.page.eval(TAKE)]}


async def body(person, _app) -> dict:
    """The keys in the session; its row pressed again; its subagent looked at, then `main`; its Diff, then its tab; its
    name pressed twice."""
    page, seen = person.page, {}
    await unfolded(person); await click_listed(person, ONE)                  # its live terminal
    await until(page, f"{FOCUS} === 'term'", 10); await page.eval(SENT)
    await click_listed(person, ONE); seen["row"] = await typed(person)       # open already: nothing is drawn anew
    await click(person, AGENT); await until(page, f"{SHOWN} !== null", 5)
    await click(person, MAIN); await until(page, f"{SHOWN} === null", 5)
    seen["main"] = await typed(person)
    await click(person, "#tab-row .tab-diff"); await until(page, f"{TAB} === 'diff'", 5)
    await click(person, "#tab-row .tab-session"); await until(page, f"{TAB} === 'session'", 5)
    seen["tab"] = await typed(person)
    await double_press_on(person, "#tab-row .tab-session .tab-text"); await settle(0.6)  # both answers are there
    await person.type("s"); seen["renamed"] = await page.eval(FIELD)         # over the whole name
    return seen


def test_what_a_press_brings_in_front_has_the_keys(tmp_path, request):
    # Catches: «so it is» typed under a visible terminal, its `s` stopping the session at work, as after a second press
    # on its row (3 of 3 on 26 December); the field of a rename that loses the keys to the terminal behind it.
    seen = run_pair(tmp_path, request, ("strip",), body)                     # one run
    print(json.dumps(seen))
    assert seen["row"] == {"has": "term", "sent": []} == seen["main"] == seen["tab"] and seen["renamed"] == "s", seen
