"""What the browser checks of New session share: the panel read as it is drawn (its values, the boxes of the open list,
the line under the box, the start, `or resume one`), a real press on a value or a box, a folder chosen as a person does,
and what the page sent."""
from __future__ import annotations

import json                                                                  # values into a page expression

from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition

NEW = """(() => { const p = document.querySelector('#panel .panel-new'); if (!p) return null;
  const all = (what) => [...p.querySelectorAll(what)].filter((e) => e.offsetParent !== null);
  const at = document.activeElement, words = (b) => (b.classList.contains('chosen') ? '*' : '') + b.textContent;
  const of = (what) => (all(what)[0] || { textContent: '' }).textContent;
  return { lines: all('.choice-fold').map((f) => `${f.querySelector('.choice-word').textContent}: ${
      f.querySelector('.choice-value').dataset.whole}`),
    open: (p.querySelector('.choice-fold[aria-expanded=true]') || { dataset: {} }).dataset.row || null,
    boxes: all('.choice-inner').map((r) => [r.dataset.row, all('.choice-btn').filter((b) => r.contains(b)).map(words)]),
    go: of('.act.start'), said: of('.new-words'), anyway: all('.act.anyway').length === 1,
    heard: p.querySelector('.first-prompt').getAttribute('aria-description') || '', resume: of('.resume-line'),
    folder: p.querySelector('.choice-fold[data-row=in] .choice-value').dataset.whole, dim: of('.folder-said'),
    view: all('.agents-row').length === 1, focus: at.dataset.row || at.id || at.className }; })()"""  # as a person sees it


async def record(page) -> None:
    """Every command recorded from here, the record emptied."""
    await page.eval(SENT)                                                    # the recorder, once
    await page.eval(TAKE)                                                    # nothing before


async def sent(page, *names: str, wait: float = 0.5) -> list:
    """The arguments of the commands of these names sent since the last read, in their order, after a pause."""
    await settle(wait)                                                       # anything on its way
    return [one[1] if len(names) == 1 else one for one in await page.eval(TAKE) if one[0] in names]


async def holds(page, what: str, seconds: float = 5.0):
    """The panel as drawn, once `what`, an expression over it as `p`, is true; else what it is instead."""
    try:
        return await until(page, f"(p => p && ({what}) && p)({NEW})", seconds)
    except AssertionError:                                                   # it never was
        raise AssertionError(f"not {what}: {json.dumps(await page.eval(NEW), ensure_ascii=False)}") from None


async def press_line(person, name: str) -> None:
    """A real press on a value: its list opens, or closes."""
    await click(person, f"#panel .choice-fold[data-row={name}]")


async def press_box(person, row: str, value: str) -> None:
    """A real press on one box of a row that is shown."""
    await click(person, f"#panel .choice-inner[data-row={row}] .choice-btn[data-value={json.dumps(value)}]")


async def press_folder(person, name: str) -> None:
    """A folder chosen as a person does: the list of `in` opened, its row pressed (`name` as the row says it)."""
    if await person.page.eval(f"({NEW}).open") != "in":
        await press_line(person, "in")
    await until(person.page, f"!!document.querySelector('#panel .folder-name[data-name={json.dumps(name)}]')", 5.0)
    await click(person, f"#panel .folder-name[data-name={json.dumps(name)}]")
    await until(person.page, f"({NEW}).open !== 'in'", 5.0)                  # taken: the list closed
