"""About's notice shown whole, in headless Chrome on the fake app with the scene `whole` at 1280×800 (the size of
`docs/images/about.png`). No session is started.

W1. The notice's row holds both sentences, whole (its words no wider than their box, no `…`), and is taller than a
    plain row; the panel's other rows keep their 24 px.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_about_notice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SENTENCES = ("HAIDES is an independent open-source project.",
             "the names of the other CLIs belong to their makers.")          # the notice's first and last words
ROWS = """(() => { const rows = [...document.querySelectorAll('#panel .about-rows .help-row')]; if (rows.length < 5) return null;
  return rows.map((r) => { const w = r.querySelector('.help-what'), b = r.getBoundingClientRect();
    return {text: w.innerText, scroll: w.scrollWidth, client: w.clientWidth, height: b.height,
      ellipsis: getComputedStyle(w).textOverflow}; }); })()"""               # every row, as drawn


async def about(person, _app) -> list:
    """About at 1280×800: its rows."""
    page = person.page                                                       # page 1
    await page.viewport(1280, 800)                                           # the picture's size
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'about'})), 1)")  # as the mark opens it
    rows = await until(page, f"(r => r && r[r.length - 1].text && r)({ROWS})", 8.0)  # drawn
    await person.shot("about-notice-1280")
    return rows                                                              # for the assertions


def test_the_notice_shows_both_sentences_whole(tmp_path, request):
    """W1."""
    rows = run_pair(tmp_path, request, ("whole",), about)                    # one run
    print(f"rows: {json.dumps(rows, ensure_ascii=False)}")                   # every value
    *plain, notice = rows                                                    # the fields, then the notice
    # Catches: a notice cut at one line with `…` (its second sentence unread), or a row that grew no taller.
    assert notice["text"].startswith(SENTENCES[0]) and notice["text"].endswith(SENTENCES[1]), notice
    assert notice["scroll"] <= notice["client"] and notice["ellipsis"] == "clip" and notice["height"] > 24, notice
    # Catches: the wrap leaking to the other rows (help's rows are one 24 px line).
    assert [r["height"] for r in plain] == [24] * len(plain), plain
