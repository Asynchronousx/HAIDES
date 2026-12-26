"""The panels follow a selection, on the page: after a click on a row, Files, the Diff tab's summary
and the pages' word never show the previous session's content under the new title. On the fake app with the scene
`whole` in headless Chrome at 1440×900: a click on row 6 («split the config reader», its folder `~/books` is gone),
then on row 3 («write the api guide», `~/guide`: a tree, nine changed files, seven pages), the page sampled every
50 ms for two seconds after each. Measured, not gating: the time from a click to the three panels filled. The
gate itself is `tests/usecases/test_select_follows.py` (every push, not samples). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_select_follows.py [--shots DIR]
"""
import asyncio                                                               # two seconds of samples
import json                                                                  # the samples, read back

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import click_row                                  # a real click on a row

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE, BOOKS = "0000000d", "0000000c"                                        # row 3, row 6 of the scene
TITLES = {GUIDE: "write the api guide", BOOKS: "split the config reader"}    # what the line says of each (the
                                                                             # Session tab's word is the name)
SAMPLER = """(() => { const text = (sel) => { const e = document.querySelector(sel);
    return e && !e.closest('[hidden]') ? e.textContent : ''; };     // what is drawn: a hidden region shows nothing
  const tab = (sel) => { const e = document.querySelector(sel); return e ? e.textContent : ''; };  // the tab's own
  window.__samples = []; window.__clicked = 0;
  document.addEventListener('mousedown', () => { window.__clicked = performance.now(); }, true);
  window.__sampler = setInterval(() => window.__samples.push({ t: performance.now() - window.__clicked,
    title: text('#tabs .tab-session .tab-text'), files: text('#files'), diff: tab('.diff-summary'),
    art: text('#tabs .tab-pages') }), 50);
  return 1; })()"""                                                          # every 50 ms: what the page shows


def wrong(samples: list, title: str, others: tuple) -> list:
    """The samples drawn under `title` that show any of `others` (each (region, words)): another row's content."""
    return [(round(s["t"]), region, words) for s in samples if s["title"] == title
            for region, words in others if words in s[region]]


def filled(samples: list) -> "float | None":
    """Milliseconds from the click to the first sample with the guide's three panels drawn (50 ms grain)."""
    for s in samples:                                                        # in order
        if s["title"] == TITLES[GUIDE] and "refactor/made-up-api" in s["files"] and "9 files" in s["diff"] \
                and "Artifacts7" in s["art"]:                                # Files, the Diff tab, the pages
            return round(s["t"])                                             # since the mousedown
    return None                                                              # never within the two seconds


def each(samples: list) -> dict:
    """Milliseconds from the click to the first sample with each of the guide's panels drawn, and to the first with
    a panel's sign (`Loading…`, which never counts as drawn), each None when never seen (50 ms grain)."""
    words = {"Files": ("files", "refactor/made-up-api"), "Diff": ("diff", "9 files"),
             "Artifacts": ("art", "Artifacts7"), "a sign": ("files", "Loading…")}  # what tells each
    guide = [s for s in samples if s["title"] == TITLES[GUIDE]]              # under the guide's title
    return {name: next((round(s["t"]) for s in guide if text in s[region]), None)
            for name, (region, text) in words.items()}                       # the first sample of each


async def sampled_click(person, key: str) -> list:
    """Click the row `key` and return what the page showed every 50 ms for two seconds after it."""
    page = person.page                                                       # the page
    await page.eval("(window.__samples = [], 1)")                            # a fresh series
    await click_row(person, key)                                             # a real click
    await asyncio.sleep(2.0)                                                 # two seconds
    return json.loads(await page.eval("JSON.stringify(window.__samples)"))   # every sample since the click


async def follow_checks(person, app) -> dict:
    """Row 3 selected and settled, then row 6, then row 3, each sampled."""
    seen = {}                                                                # what was found
    await unfolded(person, GUIDE)                                            # the wings, the guide selected
    await person.front()                                                     # visible: the page reports it, fast poll
    await asyncio.sleep(2.5)                                                 # the guide's panels drawn
    await person.page.eval(SAMPLER)                                          # the sampler
    seen["to-books"] = await sampled_click(person, BOOKS)                    # row 6: its folder is gone
    await person.shot("select-follows-books")
    seen["to-guide"] = await sampled_click(person, GUIDE)                    # row 3: a tree, a diff, pages
    await person.shot("select-follows-guide")
    return seen                                                              # for the assertions


def test_the_panels_follow_a_click_at_once(tmp_path, request):
    """The panels follow a click at once, on the page, both ways."""
    seen = run_pair(tmp_path, request, ("whole",), follow_checks)            # one run
    books, guide = seen["to-books"], seen["to-guide"]                        # the two series
    assert any(s["title"] == TITLES[BOOKS] for s in books) and any(s["title"] == TITLES[GUIDE] for s in guide)
    # Catches: row 3's tree, its nine files and its seven pages still drawn under row 6's title after the click.
    assert wrong(books, TITLES[BOOKS], (("files", "refactor/made-up-api"), ("files", "~/guide"), ("diff", "9 files"),
                                        ("art", "Artifacts7"))) == []
    # Catches: «the session's folder is gone» (row 6's note), row 6's folder or its «not a git repository» drawn
    # under row 3's title.
    assert wrong(guide, TITLES[GUIDE], (("files", "is gone"), ("files", "~/books"),
                                        ("diff", "not a git repository"))) == []
    took = filled(guide)                                                     # measured, not gating
    print(f"MEASURED click → Files, Diff, Artifacts filled: {took} ms (50 ms samples)")  # for the report
    print(f"MEASURED click → each panel: {each(guide)} (ms, 50 ms samples)")  # per panel, and a sign if any
    assert took is not None                                                  # filled within the two seconds
