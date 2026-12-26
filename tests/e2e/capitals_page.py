"""How far each icon of a panel or a menu stands from the words beside it: the panels and the menus opened one after the
other on one page, and in each the middle of every icon and CLI's sign measured from the middle of the capitals of the
nearest words on its line, as they are drawn (the baseline on a whole pixel, as `js/head_caps` takes it)."""
from __future__ import annotations

import json                                                                  # values into a page expression

from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

OFF = """((root) => { const pen = document.createElement('canvas').getContext('2d'), out = [];
  const shown = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const wordsIn = (el) => { const all = [], walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) { const n = walk.currentNode, e = n.parentElement;
      if (!n.textContent.trim() || !shown(e) || e.closest('svg, .cli-sign')) continue;
      const r = document.createRange(); r.selectNodeContents(n); const b = r.getClientRects()[0], st = getComputedStyle(e);
      if (!b || b.width < 1) continue;
      pen.font = `${st.fontWeight} ${st.fontSize} ${st.fontFamily}`; const m = pen.measureText('H');
      all.push({ text: n.textContent.trim().slice(0, 24), left: b.left, right: b.right,
        mid: Math.round(b.top + m.fontBoundingBoxAscent) - m.actualBoundingBoxAscent / 2 }); }
    return all; };
  for (const box of document.querySelectorAll(root)) if (shown(box)) {
    for (const i of box.querySelectorAll('svg.icon, .cli-sign:not(.letter)')) { const b = i.getBoundingClientRect();
      if (!b.width || !shown(i) || i.closest('.settings-picture')) continue;  // no words there: a picture of bars
      const y = b.top + b.height / 2; let line = i.parentElement, words = [];
      while (line !== box.parentElement && !words.length) {
        words = wordsIn(line).filter((w) => Math.abs(w.mid - y) < b.height * 0.55); line = line.parentElement; }
      const away = (w) => Math.max(w.left - b.right, b.left - w.right, 0);
      const near = words.sort((p, q) => away(p) - away(q))[0];
      out.push([i.dataset.icon || 'sign', i.parentElement.className || i.parentElement.tagName, near ? near.text : null,
        near ? +(y - near.mid).toFixed(2) : null]); } }
  return out; })"""                                                          # per icon: what, where, beside, px too low
PANEL = "(document.dispatchEvent(new CustomEvent('ade:panel', {{detail: '{}'}})), 1)"  # as each control asks for it
HIDDEN = ("claude@work/00000006", "codex/00000007", "your-cli/00000005")  # sessions for the history


async def off(page, root: str) -> list:
    """Every icon under `root`, as `OFF` measures it."""
    await settle(0.35)                                                       # drawn
    return await page.eval(f"{OFF}({json.dumps(root)})")


async def pressed(page, selector: str) -> None:
    """A press on the first element `selector`, once it is there."""
    await until(page, f"(e => e && (e.click(), true))(document.querySelector({json.dumps(selector)}))", 8.0)


async def panels(person, shot=None) -> dict:
    """The panels: New session with each of its lines open, Settings with an account open, the history, Help."""
    page, seen = person.page, {}
    for name, root in (("new", "#panel"), ("settings", "#panel"), ("history", "#panel"), ("help", "#panel")):
        await page.eval(PANEL.format(name)); await until(page, "!document.getElementById('panel').hidden")
        await settle(0.8); seen[name] = await off(page, root)
        if shot:
            await shot(name)
        if name == "new":                                                    # the boxes of each line that opens
            for row in await page.eval("[...document.querySelectorAll('#panel .choice-fold')].map((e) => e.dataset.row)"):
                await pressed(page, f"#panel .choice-fold[data-row={json.dumps(row)}]")
                seen[f"new {row}"] = await off(page, root)
                if shot:
                    await shot(f"new-{row}")
            await person.key("Escape")                                       # the first closes the open list only
            await until(page, "!document.querySelector('#panel .choice-fold[aria-expanded=true]')")
            assert not await page.eval("document.getElementById('panel').hidden")  # Catches: the panel gone with its list
        if name == "settings":                                               # an account's own lines
            await pressed(page, "#panel .settings-account"); seen["settings account"] = await off(page, root)
        await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    return seen


async def menus(person, shot=None) -> dict:
    """The menus: the accounts, an account's own view and the form, the pages, the lens, what the three dots hold."""
    page, seen = person.page, {}

    async def take(name: str, root: str) -> None:
        seen[name] = await off(page, root)
        if shot:
            await shot(name)
    await pressed(page, ".tb-account"); await until(page, "!!document.querySelector('#tb-menu .tb-menu-row')")
    await take("accounts", "#tb-menu")
    await pressed(page, "#tb-menu .tb-menu-part:has(.icon)"); await take("account", "#tb-menu")
    await person.key("Escape"); await settle(0.2)
    await page.eval("([...document.querySelectorAll('#tb-menu .tb-menu-row .tb-menu-main')].pop().click(), 1)")
    await until(page, "document.getElementById('tb-menu').role === 'dialog'"); await take("account form", "#tb-menu")
    for _ in range(2):                                                       # back, then closed
        await person.key("Escape"); await settle(0.2)
    await pressed(page, ".tab-pages"); await take("pages", ".popup-menu"); await person.key("Escape")
    await pressed(page, "#sessions .filter-ctl"); await settle(0.5); await take("lens", "#sessions :is(.filter-line, .filter-folder, .filter-folders-more)")
    await person.key("Escape"); await settle(0.3)
    return seen


async def dots(person, shot=None) -> dict:
    """The menu of the three dots, in the bar at its narrowest."""
    page = person.page
    await command(page, "widths", {"bar": 240}); await settle(0.6)
    if not await page.eval("(e => !!e && e.getClientRects().length > 0)(document.querySelector('#sessions .dots-ctl'))"):
        return {}                                                            # every icon fits: no dots
    await pressed(page, "#sessions .dots-ctl"); seen = {"dots": await off(page, ".popup-menu")}
    if shot:
        await shot("dots")
    await person.key("Escape"); await settle(0.2)
    return seen
