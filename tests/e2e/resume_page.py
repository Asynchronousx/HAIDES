"""What the browser checks of New session's last line share, «or resume one»: pressed open, reached by the keys, and the
stop that has them among what it folds (the past conversations, the sessions elsewhere, the agent view)."""
from __future__ import annotations

import json                                                                  # values into a page expression

from tests.e2e.new_session_page import NEW, holds                            # New session, as it is drawn
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.test_settings import click                                    # a real click in an element's middle

OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
FOLDED = "document.querySelector('#panel .resume-fold').hidden"              # nothing of it in sight
WHERE = """(() => { const a = document.activeElement, at = (s) => [...document.querySelectorAll(s)].findIndex(
  (r) => r.classList.contains('chosen'));
  return [a ? a.className.split(' ')[0] : null, at('#panel .panel-resume .history-row'), at('#panel .elsewhere-row'),
    !!document.querySelector('#panel .agents-row.chosen')]; })()"""          # the stop that has the keys, its lit row


GAP = """(() => { const f = document.querySelector('#panel .resume-fold'), first = f.firstElementChild;
  return first && first.offsetHeight ? parseFloat(getComputedStyle(first).paddingTop) : null; })()"""  # over its head


async def said(page, words: str) -> str:
    """The line once it says `words`, folded as at every opening or open; those it says."""
    return (await holds(page, f"p.resume.includes({json.dumps(words)})", 10.0))["resume"]


async def unfold_resume(person) -> None:
    """A real press on the line: what it folds is in sight."""
    if await person.page.eval(FOLDED):
        await click(person, "#panel .resume-line"); await settle(0.3)
    assert not await person.page.eval(FOLDED)                                # Catches: a press that opens nothing
    assert await person.page.eval(GAP) in (None, 8)                          # Catches: a head that touches the lit line


async def to_line(person) -> list:
    """Tab from where the keys are to the line; the stops passed on the way, the line the last."""
    passed = []
    while "resume-line" not in passed:
        assert len(passed) < 12, passed                                      # Catches: a line that Tab never reaches
        await person.key("Tab"); await settle(0.1)
        passed.append((await person.page.eval(NEW))["focus"].split(" ")[0])
    return passed


async def walk(person, keys: "list[str]") -> list:
    """Each key pressed in turn; after each, the stop that has the keys."""
    got = []                                                                 # step by step
    for key in keys:                                                         # in order
        await person.key(key); await settle(0.25)                            # pressed, drawn
        got.append(await person.page.eval(WHERE))                            # where the keys are
    return got                                                               # every stop
