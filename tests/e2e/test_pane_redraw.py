"""A session attached somewhere else too, in headless Chrome on the
fake app with the scene `pane`, whose fake process list shows a second `claude attach` of the attached row: the pane's
note says so beside the terminal, and a click on the note sends `redraw` (it only resizes). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_redraw.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, attach_full, facts                     # the attached row; the pane's facts
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NOTE = "also attached in another terminal, drawn for whichever changed size last: click to redraw it here"


async def checks(person, app) -> dict:
    """The attached row: its note; a click on it."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager
    await attach_full(person)                                                # the attached row's full screen
    await until(page, f"window.__ade.state().terminal.note === {NOTE!r}")   # the first ask said it
    seen["pane"] = await facts(page)                                         # beside the pty, no card
    seen["opens"] = await page.eval("document.querySelector('.term-note').classList.contains('opens')")
    await person.shot("pane-redraw-01-note")
    await page.eval(SENT)                                                    # every command sent, from here
    await click(person, ".term-note")                                        # a click on the note
    seen["sent"] = await until(page, "window.__sent.length && window.__sent")  # what it sent
    seen["said"] = await page.eval("document.querySelector('#keymenu .said').textContent")  # no refusal
    return seen                                                              # for the assertions


def test_a_second_client_is_said_and_a_click_on_the_note_redraws(tmp_path, request):
    """The note beside the attached pty; its click is `redraw`."""
    seen = run_pair(tmp_path, request, ("pane",), checks)                    # one run
    # Catches: a pane drawn for another terminal's size, the person never told why nor how to fix it.
    pane = seen["pane"]                                                      # as drawn
    assert (pane["kind"], pane["card"], pane["note_shown"], seen["opens"]) == ("attach", None, NOTE, True), pane
    # Catches: a click on the note that opens, types, or does nothing; `redraw` refused with an attach live.
    assert seen["sent"] == ["redraw"] and seen["said"] == "", seen
