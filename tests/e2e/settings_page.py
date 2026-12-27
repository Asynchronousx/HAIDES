"""What the browser checks of the settings panel share: a real click in the middle of a shown element; since its
rows are grouped, a real press on a folding row (`Theme`, `Font`, `More`) that opens what it holds, unless it is open
already, and a row brought into the panel's view before a real press on it (the panel scrolls once its rows are
open)."""
from __future__ import annotations

import json                                                                  # values into a page expression

from tests.e2e.test_window import until                                      # a page condition

FOLD = ".panel-settings .settings-fold"                                      # the folding rows
OPENED = """(w => { const r = [...document.querySelectorAll('.panel-settings .settings-fold')].find((f) =>
  f.querySelector('.settings-word').textContent === w); return !!r && r.getAttribute('aria-expanded') === 'true'; })"""
INTO_VIEW = """((sel, text) => { const e = [...document.querySelectorAll(sel)].find((x) => x.offsetParent && (text === null
  || x.innerText.trim().startsWith(text))); if (!e) return false; e.scrollIntoView({block: 'center'});
  const at = () => e.getBoundingClientRect().top, stood = at();
  const frame = () => Promise.race([new Promise(requestAnimationFrame), new Promise((ok) => setTimeout(ok, 100))]);
  return frame().then(frame).then(() => e.isConnected && Math.abs(at() - stood) < 1); })"""  # true: it stands there two
#                                                                              frames later: the session list hears of a
#                                                                              script's scroll a frame late, and a change in
#                                                                              the bar before that puts it back where it was


async def click(person, selector: str, text: "str | None" = None, page=None) -> None:
    """A real click in the middle of the first shown element matching `selector` (and holding `text`)."""
    page = page or person.page                                               # page 1 by default
    box = await until(page, f"(() => {{ const e = [...document.querySelectorAll({json.dumps(selector)})].find((e) => "
                            f"e.offsetParent && ({json.dumps(text)} === null || e.innerText.trim().startsWith({json.dumps(text)}))); "
                            "if (!e) return null; const r = e.getBoundingClientRect(); "
                            "const at = [r.left + r.width / 2, r.top + r.height / 2], k = at.join(); "
                            f"const s = (window.__still ||= {{}}), was = s[{json.dumps(selector + '|' + str(text))}]; "
                            f"s[{json.dumps(selector + '|' + str(text))}] = k; "
                            "return was === k ? at : null; })()")                # where it is drawn, and stays: a list
    # filling above it (the palettes, the fonts) moves it between a look and a press on a slow machine
    await (await person.front(page)).mouse(box[0], box[1])                   # pressed and released


async def unfold(person, *words: str) -> None:
    """Each folding row named (`Theme`, `Font`, `More`) opened by a real press, unless it is open already."""
    for word in words:                                                       # in the order given
        opened = f"{OPENED}({json.dumps(word)})"                             # its own state
        if not await person.page.eval(opened):                               # closed, as at every opening
            await into_view(person.page, FOLD, word)                         # in the panel's view
            await click(person, FOLD, word)                                  # a press opens it
            await until(person.page, opened)                                 # what it holds shown


async def into_view(page, selector: str, text: "str | None" = None) -> None:
    """The first shown element matching `selector` (and starting with `text`) scrolled to the panel's middle, to stay."""
    await until(page, f"{INTO_VIEW}({json.dumps(selector)}, {json.dumps(text)})")  # once it is drawn
