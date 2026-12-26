"""The pages a session published, as the browser checks read them on the line over it (`ade/web/js/artifacts.js`): the
word with its number, and the menu that a press on it opens."""
from __future__ import annotations

import json                                                                  # the word's selector, in a page expression

from tests.e2e.pane_page import settle                                       # a pause for a frame
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

WORD, MENU = "#tabs .tab-pages", ".popup-menu.pages"                         # the word; its menu
LINE = f"{MENU} .popup-line"                                                 # a page in it
SAID = (f"((e) => e && e.getClientRects().length ? e.innerText.replace(/\\s+/g, ' ').trim() : null)"
        f"(document.querySelector('{WORD}'))")                               # `Artifacts 7`; `7` in the short form; null
TITLES = f"[...document.querySelectorAll('{LINE}')].map((e) => e.querySelector('.popup-words').textContent)"  # in order
URLS = f"[...document.querySelectorAll('{LINE}')].map((e) => e.title.split(': ').slice(1).join(': '))"  # each hint's
WORD_STILL = ("(() => { const e = document.querySelector(" + json.dumps(WORD) + "); if (!e) return null; "
              "const r = e.getBoundingClientRect(), k = [r.left, r.top, r.width, r.height].join(), "
              "s = (window.__wordStill ||= {k: '', since: 0}), now = performance.now(); "
              "if (s.k !== k) { s.k = k; s.since = now; } return now - s.since >= 1000; })()")  # the word still a second


async def pages_drawn(page, count: int, limit: float = 15.0) -> None:
    """Wait for the word with that many pages."""
    await until(page, f"{SAID} === 'Artifacts {count}'", limit)              # drawn, whole


async def open_pages(person) -> None:
    """A real press on the word once it has stood still a second, and its menu open. The bar's tabs move once, 0.7 to
    1.1 s after the pages are drawn (at 5fc19111 too); a press taken before that move misses the word."""
    await until(person.page, WORD_STILL, 10.0)                               # the word stood still a second
    await click(person, WORD)                                                # the word
    await until(person.page, f"!!document.querySelector('{LINE}')")          # its lines
    await settle()                                                           # and drawn


async def press_page(person, at: int = 0) -> None:
    """A real press on a line of the open menu, by its place."""
    await click(person, f"{LINE}:nth-child({at + 1})")                       # that page
