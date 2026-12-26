"""A folder Claude Code does not trust, from New session's line «or resume one», in headless Chrome at 1440×900 on the fake app with
the scenes `agents_row` and `trust_folder`: a press on a past conversation of `GARDEN` is refused in Claude Code's own
words and the act «trust this folder and open it» is drawn under the rows; a press on it closes the panel once the
pane runs the resume's line and shows Claude Code's question (the stand-in's), the keys then in the terminal and the
question still asked (the page typed nothing); a «no» (the key `2`) leaves the stand-in's words in the pane and
selects nothing new (the garden's session, selected before, stays); the act again and ↵ lists the conversation, selected and attached. No `claude` runs.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_trust_folder.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_account_menu import IN_TERM                              # the keys go to the terminal
from tests.e2e.test_agents_row import HIDDEN, OPEN_NEW                       # the panel closed; `+`
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import WORKS                              # the garden's running session
from tests.fakes.scenes.trust_folder import QUESTION, REFUSED_WORDS, RESUMED  # the dialog's stand-in; the row

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = "#panel .panel-resume .history-row"                                   # the past conversations
OFFER = "#panel .resume-trust"                                               # the act under them
SAID = "(e => e ? e.textContent : null)(document.querySelector('#panel .new-words'))"  # the line under the box
SHOWN = f"(e => !!e && !e.hidden)(document.querySelector({json.dumps(OFFER)}))"  # the act drawn
IN_SIGHT = f"""(() => {{ const o = document.querySelector({json.dumps(OFFER)}).getBoundingClientRect();
  const p = document.getElementById('panel').getBoundingClientRect();
  return o.top >= p.top - 0.5 && o.bottom <= Math.min(p.bottom, innerHeight) + 0.5; }})()"""  # the act in sight
PANE = "(t => [t.kind, t.alive, t.session])(window.__ade.state().terminal)"  # what the pane runs


async def refused(person, nth: int) -> dict:
    """The panel opened, the `nth` past conversation pressed: the panel's words and the act."""
    page = person.page                                                       # page 1
    await page.eval(OPEN_NEW)                                                # `+`
    await until(page, f"document.querySelectorAll({json.dumps(ROWS)}).length === 2", 15.0)  # both conversations
    await click(person, "#panel .resume-line"); await settle(0.3)            # in sight
    box = await page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelectorAll("
                          f"{json.dumps(ROWS)})[{nth - 1}].getBoundingClientRect())")  # where it is drawn
    await (await person.front(page)).mouse(box[0], box[1])                   # a real press on it
    await until(page, SHOWN, 15.0)                                           # refused: the act drawn
    await settle(0.5)                                                        # scrolled into sight
    return {"said": await page.eval(SAID), "shown": await page.eval(SHOWN), "in_sight": await page.eval(IN_SIGHT)}


async def asked(person) -> dict:
    """A press on the act: the panel closed, the question in the pane, the keys there."""
    page = person.page                                                       # page 1
    await click(person, OFFER)                                               # a real press on the act
    try:
        await until(page, HIDDEN, 15.0)                                      # the panel closed
    except AssertionError as error:                                          # said with what the page shows
        raise AssertionError(f"{error}; the panel's line: {await page.eval(SAID)!r}; the pane: "
                             f"{await page.eval(PANE)}") from error
    screen = await person.wait_screen(lambda text: QUESTION in text, 15.0)   # Claude Code's question (stand-in)
    await settle(0.5)                                                        # nothing more comes
    return {"question": screen is not None, "pane": await page.eval(PANE), "keys": await page.eval(IN_TERM)}


async def trusted(person, _app) -> dict:
    """A «no», then a «yes»."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, WORKS)                                            # the garden's session selected: the
                                                                             # panel opens on `GARDEN`
    seen["refused"] = await refused(person, 2)                               # the older conversation
    seen["asked"] = await asked(person)                                      # the question, unanswered
    await person.shot("trust-folder-01-the-question")
    await person.type("2")                                                   # «no»
    await until(page, "!window.__ade.state().terminal.alive", 15.0)          # the line ended
    await settle(1.5)                                                        # the resume's own end
    seen["no"] = {"pane": await page.eval(PANE), "selected": await page.eval("window.__ade.state().view.selected"),
                  "words": await person.wait_screen(lambda text: REFUSED_WORDS in text, 5.0) is not None}
    seen["again"] = await refused(person, 2)                                 # still not trusted: refused again
    seen["asked_again"] = await asked(person)                                # the question again
    await person.key("Enter")                                                # «yes»
    seen["yes"] = await until(page, f"(t => t.kind === 'attach' && t.alive && t.session === {json.dumps(RESUMED)})"
                                    f"(window.__ade.state().terminal) && window.__ade.state().view.selected", 20.0)
    await person.shot("trust-folder-02-resumed")
    return seen                                                              # for the assertions


def test_a_folder_claude_code_does_not_trust_is_trusted_from_the_panel_by_the_person(tmp_path, request):
    """One run: a «no», then a «yes»."""
    seen = run_pair(tmp_path, request, ("agents_row", "trust_folder"), trusted)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: the person's «it said that the folder is not trusted»: a refusal with nothing to press, or the act
    # written into the words.
    assert "Workspace not trusted" in seen["refused"]["said"] and seen["refused"]["shown"] is True
    assert seen["refused"]["in_sight"] is True                               # where a person sees it
    assert "trust this folder" not in seen["refused"]["said"]                # apart from the words
    # Catches: the dialog answered by the app (the line already ended), a line run without a pty (no question), or
    # the keys left in the panel.
    assert seen["asked"] == {"question": True, "pane": ["launch", True, None], "keys": True}
    # Catches: a «no» followed by a select (the selection is the person's, as before the press), or Claude Code's
    # words replaced by a card.
    assert seen["no"] == {"pane": ["launch", False, None], "selected": WORKS, "words": True}
    assert seen["again"]["shown"] is True and seen["asked_again"]["question"] is True
    # Catches: a «yes» whose session is left unlisted, unselected or unattached.
    assert seen["yes"] == RESUMED
