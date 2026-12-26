"""The formatted views of the file pane, on the fake app with the scenes `whole`, `file_pane` and `views` in headless
Chrome at 1440×900. No session is started, no file is written or opened.

- An SVG is drawn, a CSV is a table whose head stays, its rows made as they come into sight, a JSON file folds by branch,
  an HTML file is a page without its programs, a notebook is its cells; the switch in the head goes to the text and back,
  at the same line, by the pointer and by the key.
- What is left out is said; a change elsewhere in the checkout folds nothing and moves nothing.
- The way out of a page is a press on «Open in the browser».
- The same from a session of another coding CLI is in `test_open_outside.py`, by one press.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_views.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a page's command; a pause
from tests.e2e.test_line_ref import DRAWN                                    # the stand-in's screen
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import SWITCH, chord, middle, press            # the switch, the key, a press
from tests.e2e.views_page import GUIDE, SCENES, formatted, in_frame, shown, told  # a view opened, a frame read
from tests.fakes.scenes.views import BOOK, INK, MANY, PAGE, PLAN, TABLE, TREE  # the files

pytestmark = pytest.mark.browser                                             # collected only with --e2e
BODY = "document.querySelector('#filepane .file-body')"                      # what scrolls
SHEET = """(() => { const t = document.querySelector('#filepane .sheet'), b = t.closest('.file-body'), r = (e) => e.getBoundingClientRect();
  const cells = (row) => [...row.children].map((c) => c.textContent), rows = t.tBodies[0].rows, th = t.tHead.rows[0];
  return {head: cells(th), first: cells(rows[0]), third: cells(rows[1]), rows: rows.length, top: Math.round(r(th.cells[0]).top - r(b).top),
    side: getComputedStyle(rows[0].cells[2]).textAlign, plain: getComputedStyle(rows[0].cells[0]).textAlign, left: b.querySelector('.diff-page')?.textContent,
    high: r(rows[1]).height === r(rows[0]).height, line: rows[2].dataset.line, over: getComputedStyle(th.cells[0]).backgroundColor}; })()"""
AT_TOP = """(() => { const b = document.querySelector('#filepane .file-body').getBoundingClientRect(); return Number([...document
  .querySelectorAll('#filepane .sheet tbody tr')].find((e) => e.getBoundingClientRect().top > b.top + 30).dataset.line); })()"""
LINES = "[...document.querySelectorAll('#filepane .branch-line')].map((e) => e.textContent)"  # the lines drawn
HERE = "document.activeElement.textContent"                                  # what has the keys
SCREENS = [("dark", "haides", 100), ("dark", "haides", 140), ("light", "haides-light", 100), ("light", "haides-light", 140)]


async def table(person, seen: dict) -> None:
    """A CSV file: its head, its cells, its rows as they come, the switch at the same line."""
    page = person.page                                                       # the page
    await shown(person, TABLE); seen["sheet"] = await page.eval(SHEET)       # at its top
    seen["switch"] = await page.eval(SWITCH)                                 # the head's
    await page.eval(f"{BODY}.scrollTop = 3000"); await settle(0.4)           # some way down
    seen["scrolled"] = await page.eval(SHEET)                                # its head still there, more rows made
    seen["row at"] = await page.eval(AT_TOP)                                 # the line of the first row in sight
    await press(person, "#filepane .file-view"); await until(page, "!!document.querySelector('#filepane .gutter')")
    seen["text at"] = await page.eval(f"""(() => {{ const b = {BODY}.getBoundingClientRect(); return Number([...document
      .querySelectorAll('#filepane .gutter')].find((e) => e.getBoundingClientRect().bottom > b.top + 14).dataset.line); }})()""")
    await page.eval(f"{BODY}.scrollTop = {BODY}.scrollHeight / 2"); await settle(0.3)  # line 1,200 of the text
    await press(person, "#filepane .file-view"); await until(page, "!!document.querySelector('#filepane .sheet')")
    seen["back"] = await page.eval(AT_TOP)                                   # the same place
    await until(page, f"({BODY}.scrollTop = 1e7, document.querySelectorAll('#filepane .sheet tbody tr').length === 2000)", 20)  # its end
    seen["end"] = await page.eval(SHEET)                                     # every row there is, and what is left out


async def branches(person, seen: dict) -> None:
    """A JSON file: its lines, folded by a press and by keys, a long one as it comes into sight."""
    page = person.page                                                       # the page
    await shown(person, TREE); seen["tree"] = await page.eval(LINES)         # open
    await press(person, "#filepane .branch-line:nth-child(4)"); await settle(0.2)  # `pages`, pressed
    seen["folded"] = await page.eval(LINES)                                  # one line
    seen["keys"] = []                                                        # by keys, from a branch
    await page.eval("document.querySelector('#filepane .branch-line[data-branch]').focus()")
    for key in ("ArrowDown", "Enter", "ArrowDown", "ArrowLeft", "ArrowUp", "ArrowLeft", "ArrowRight"):  # to it, open; its first; …
        await person.key(key); await settle(0.1)                             # one key
        seen["keys"].append([await page.eval(HERE), len(await page.eval(LINES))])  # who has the keys; how many lines
    seen["tree said"] = await page.eval("""[...document.querySelectorAll('#filepane .branch-line')].slice(0, 2).map((e) => [e.role
      || e.getAttribute('role'), e.getAttribute('aria-level'), e.getAttribute('aria-expanded')])""")
    await page.eval(f"{BODY}.focus(); window.__was = document.querySelector('#filepane .branches')")
    await press(person, "#filepane .branch-line:nth-child(4)")               # folded again
    before = await page.eval(LINES)                                          # as it stands
    await page.eval("window.__ade.widget().input('\\x05', true)"); await settle(0.8)  # another file written on the disk
    seen["kept"] = [await page.eval("window.__was === document.querySelector('#filepane .branches')"), before == await page.eval(LINES)]
    await shown(person, MANY); seen["many"] = await page.eval(f"[{LINES}.length, {LINES}.slice(0, 3)]")  # folded from its second level
    await page.eval(f"{BODY}.scrollTop = 1e7"); await settle(0.6)            # down
    seen["many down"] = await page.eval(f"{LINES}.length")                   # more of them made


async def page_of(person, app, seen: dict) -> None:
    """An HTML file: as its author made it, without its program; the way out."""
    page = person.page                                                       # the page
    await shown(person, PAGE); await settle(0.5)                             # its frames read
    seen["page"] = await in_frame(person, """({title: document.querySelector('h1').textContent, colour: getComputedStyle(document
      .querySelector('h1')).color, picture: document.querySelector('img').naturalWidth, links: [...document.links].map((a) => a.getAttribute('href')),
      out: document.querySelector('a[title]').title, ran: document.body.textContent.includes('a program ran'), scripts: document.scripts.length,
      top: document.scrollingElement.scrollTop, origin: self.origin})""")
    x, y = await until(page, "(() => { const r = document.querySelector('.page-frame').getBoundingClientRect(); return [r.left, r.top]; })()")
    at = await in_frame(person, "(() => { const r = document.links[0].getBoundingClientRect(); return [r.left + 5, r.top + r.height / 2]; })()")
    await (await person.front()).mouse(x + 1 + at[0], y + 1 + at[1]); await settle(0.5)  # «the end», pressed
    seen["place"] = await in_frame(person, "document.scrollingElement.scrollTop > 0")  # the page went there
    seen["keys after"] = await page.eval("document.activeElement.className")  # the pane's still
    await told(app, "OPENED ", 0.5); await press(person, "#filepane .page-out")  # nothing of before; the way out
    seen["out"] = [await told(app, "OPENED "), await page.eval("document.querySelector('.message, #message, .menu-message')?.textContent || document.getElementById('keymenu').innerText")]
    await chord(person); await until(page, "!!document.querySelector('#filepane .gutter')")  # its text, by the key
    await shown(person, BOOK); seen["book"] = await page.eval("document.querySelector('#filepane .md').innerText")


async def drawings(person, seen: dict) -> None:
    """The two drawings: as large as they say, on a ground that shows black lines."""
    for path in (PLAN, INK):                                                 # in colour, in ink
        await shown(person, path)                                            # its first view
        seen[path] = await person.page.eval("""(() => { const i = document.querySelector('#filepane .drawing'), r = i.getBoundingClientRect();
          return [Math.round(r.width), Math.round(r.height), document.querySelector('#filepane .file-size').textContent, i.src.slice(0, 18),
            getComputedStyle(i).backgroundColor !== getComputedStyle(i.closest('.file-body')).backgroundColor]; })()""")


async def looks(person) -> None:
    """Each view in both palettes at two sizes, for a person's eye."""
    page = person.page                                                       # the page
    for name, palette, zoom in SCREENS:                                      # four screens
        await command(page, "palette", {"name": palette}), await command(page, "zoom", {"percent": zoom})
        for path in (PLAN, INK, TABLE, TREE, PAGE, BOOK):                    # each view
            await shown(person, path); await settle(0.4)                     # drawn, its frame too
            await person.shot(f"view-{path.rsplit('/', 1)[1].replace('.', '-')}-{name}-{zoom}")
    await command(page, "palette", {"name": "haides"}), await command(page, "zoom", {"percent": 100})


async def checks(person, app) -> dict:
    """Every step in one window."""
    seen: dict = {}                                                          # what was found
    await unfolded(person, GUIDE); await until(person.page, DRAWN)           # the guide selected, attached
    seen["first"] = await person.page.eval("Object.fromEntries(['svg', 'csv', 'json', 'html', 'notebook'].map((k) => [k, window.__ade.state().settings.values[k]]))")
    await formatted(person.page, "json", "html")                             # the two whose text comes first
    await table(person, seen); await branches(person, seen)                  # one after the other
    await page_of(person, app, seen); await drawings(person, seen)
    await formatted(person.page, "html"); await looks(person)                # pictures
    return seen                                                              # for the assertions


def test_each_kind_is_drawn_folded_and_scrolled(tmp_path, request):
    """Every value read once, then judged."""
    tmp = tmp_path / "app-tmp"; tmp.mkdir()                                  # the app's own folder goes there
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["first"] == {"svg": "formatted", "csv": "formatted", "json": "text", "html": "text", "notebook": "formatted"}
    # Catches: a head that scrolls away or shows the rows through it, a number on the left, a row twice as high, every row
    # made at once, a view that loses the place, rows left out and not said.
    sheet = seen["sheet"]                                                    # at its top
    assert sheet["head"] == ["item", "pieces", "price", "note"] and sheet["first"] == ["made-up part 1", "7", "3.50", ""]
    assert sheet["third"][0] == "made-up part 2 (two of them)" and sheet["high"] and sheet["line"] == "5"  # one line each
    assert (sheet["side"], sheet["plain"], sheet["rows"] <= 300) == ("right", "left", True)
    assert seen["switch"] == ["code", "Show the text", False, "1"]
    assert seen["scrolled"]["top"] == 0 and seen["scrolled"]["rows"] > sheet["rows"] and seen["scrolled"]["over"] != "rgba(0, 0, 0, 0)"
    assert abs(seen["text at"] - seen["row at"]) <= 4 and seen["row at"] > 40 and abs(seen["back"] - 1_201) <= 6  # the same lines
    assert seen["end"]["rows"] == 2_000 and seen["end"]["left"] == "… 400 more rows: show the text"
    # Catches: a branch that does not fold, one whose end is lost, keys that lose the line, a file that folds itself back
    # when another one is written, 9,000 lines made at once.
    tree = seen["tree"]                                                      # as written
    assert tree[0] == "{" and '"limit": 12345678901234567890,' in tree and '"hooks": {}' in tree and len(tree) == 31
    assert seen["folded"][3] == '"pages": [ … ],  3' and len(seen["folded"]) == 12
    names = [words.split(" ")[0] for words, _count in seen["keys"]]          # who has the keys, one key after the other
    assert names == ['"pages":', '"pages":', "{", "{", '"pages":', '"pages":', '"pages":']
    assert [count for _words, count in seen["keys"]] == [12, 31, 31, 26, 26, 12, 26]
    assert seen["tree said"] == [["treeitem", "1", "true"], ["treeitem", "2", None]] and seen["kept"] == [True, True]
    assert seen["many"][1][1].startswith('"page 0": {') and seen["many"][0] < 400 <= seen["many down"]
    # Catches: a program that runs, a page without its styles or its folder's picture, a place that is not followed, the
    # keys left in the frame, a way out that opens nothing.
    page = seen["page"]                                                      # in its frame
    assert (page["title"], page["colour"], page["ran"], page["scripts"], page["origin"]) == ("Start here", "rgb(15, 107, 107)", False, 0, "null")
    assert page["picture"] == 96 and page["links"] == ["#end"] and page["out"] == "https://example.com/guide"
    assert seen["place"] is True and seen["keys after"] == "file-body"
    assert seen["out"][0] == [f"/home/user/guide/{PAGE}"] and "start.html: opened outside HAIDES" in seen["out"][1]
    assert "How many words" in seen["book"] and "sum(words)" in seen["book"] and "1241" in seen["book"]
    # Catches: a drawing stretched, one given to the page itself, black lines on a black ground.
    assert seen[PLAN] == [320, 200, "320 by 200 pixels", "data:image/svg+xml", True] and seen[INK][:3] == [240, 240, "240 by 240 pixels"]
