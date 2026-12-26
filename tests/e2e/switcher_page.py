"""What the session switcher's browser checks share: the box as drawn (its entries' keys in order, the marked one, the
one where the person is, whether it holds the keys, its place), where the keys are, the commands the page sent since
the last read, the start card's lines, an answer to `select` held back so that an open stays unanswered, and the
switch's chord pressed. Headless Chrome keeps Ctrl+Tab and Ctrl+Shift+Tab for its own tabs (a press sent by the
protocol never reaches the page, and the second one puts the page behind another tab), so the chord is dispatched
on the focused element as the page's listeners receive a key: the page's path is checked, not the browser's; the app's
window, which has no tabs, hands the key to the page (the person's check after the install). The release goes where
the focus is after the press, as a real key's does (on the terminal's own field a release takes the focus back).
"""
from __future__ import annotations

from tests.e2e.pane_page import settle                                       # a pause for a push
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition

__all__ = ["SENT"]                                                           # the recorder, installed by the checks
BOX = """(() => { const b = document.querySelector('#app > .switcher'); if (!b || b.hidden) return null;
  const r = b.getBoundingClientRect(), key = (e) => e ? e.dataset.key : null;
  return {keys: [...b.querySelectorAll('.switch-entry')].map(key), mark: key(b.querySelector('.switch-entry.marked')),
    here: key(b.querySelector('.switch-entry.here')), holds: b.contains(document.activeElement),
    box: [r.left, r.top, r.width, r.height].map(Math.round), window: [innerWidth, innerHeight]}; })()"""  # as drawn
SHUT = "(b => !!b && b.hidden)(document.querySelector('#app > .switcher'))"   # built, and closed
PANE_CARD = """(c => c && [getComputedStyle(c).visibility, ...(r => [r.left, r.top, r.width, r.height])
  (c.getBoundingClientRect()).map(Math.round)])(document.querySelector('.pane-card'))"""  # painted or not; where
FOCUS = """(a => !a || a === document.body ? 'page' : a.closest('#term') ? 'term' : a.closest('.switcher') ? 'box'
  : a.closest('#sessions') ? 'list' : a.closest('#panel') ? 'panel' : a.tagName)(document.activeElement)"""  # the keys
BLUR = "(document.activeElement && document.activeElement.blur(), 1)"        # the keys on the page, nowhere else
ROWS = "window.__ade.state().rows.map((r) => r.key)"                         # the pushed rows, in the list's order
SELECTED = "window.__ade.state().view.selected"                              # the selection as pushed
ACTS = """[...document.querySelectorAll('.start-acts .start-act')].filter((a) => a.offsetParent).map((a) =>
  [a.dataset.act, a.querySelector('.start-key').textContent, a.querySelector('.start-act-word').textContent])"""
TAB = """((shift) => { for (const type of ['keydown', 'keyup']) (document.activeElement || document.body)
  .dispatchEvent(new KeyboardEvent(type, {key: 'Tab', code: 'Tab', ctrlKey: true, shiftKey: shift, bubbles: true,
    cancelable: true, composed: true})); return 1; })"""  # Ctrl+Tab: each on the element focused then, as a key's
SLOW = """(() => { const f = window.fetch; window.fetch = (url, opts) => { let b = null;
  try { b = JSON.parse((opts && opts.body) || 'null'); } catch (e) {} const p = f(url, opts);
  return b && b.name === 'select' ? p.then((r) => new Promise((ok) => setTimeout(() => {
    window.__answered = true; ok(r); }, 3000))) : p; }; return 1; })()"""    # `select` answered 3 s late, and said


async def chord(page, shift: bool = False) -> None:
    """Ctrl+Tab (Ctrl+Shift+Tab with `shift`) on the focused element, as the page receives a key (see above)."""
    await page.eval(f"{TAB}({'true' if shift else 'false'})")                 # down and up


async def sent(page, wait: float = 0.6) -> list:
    """The commands sent since the last read, after a pause for any on its way."""
    await settle(wait)                                                       # anything on its way
    return await page.eval(TAKE)                                             # name and arguments


async def opened(page) -> dict:
    """The box once it is drawn open."""
    return await until(page, BOX)                                            # as drawn


async def stays_shut(page) -> bool:
    """True when, after a pause, no box is open."""
    await settle(0.6)                                                        # time for a wrong opening
    return not await page.eval(BOX)                                          # none drawn


async def blurred(page) -> str:
    """The keys put on the page (no element focused); where they are then."""
    await page.eval(BLUR)                                                    # out of any field or widget
    return await page.eval(FOCUS)                                            # `page`
