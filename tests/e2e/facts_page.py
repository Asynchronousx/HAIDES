"""What the box at a rest of the pointer says of the rows, asked of the page's own module (`js/row_facts`) for all of them
at once: for a check of the words that needs no pointer. The box itself is `test_row_box`'s."""
from __future__ import annotations

ALL = """(async () => { const { facts } = await import('./js/row_facts.js'), state = window.__ade.state();
  return Object.fromEntries(state.rows.map((row) => { const { name, lines } = facts(state, row);
    return [row.key, Object.fromEntries([['name', name], ...lines.map(({ word, value }) => [word, value])])]; })); })()"""


async def row_facts(page) -> dict:
    """By a row's key: its name, then each fact by its word."""
    return await page.eval(ALL)                                              # from the last push
