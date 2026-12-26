"""A Markdown file in the file pane, on the fake app with the scenes `whole` and `file_pane` in headless Chrome at
1440×900. No session is started, no address is opened (the fake browser prints it).

- Formatted at a first start: each kind of block, one size of letter, nothing wider than the pane; the edge peek's too.
- Its links: an address goes to the browser, a file opens in the pane, Ctrl+click shows it in its folder, a heading is
  scrolled to; a drag that selects a link's words follows nothing.
- The switch in the head, there for such a file alone: the text, its numbers pressed as any file's, and back; the same
  line stays at the top; the choice holds for the next file and after a reload; a changed file's text is its diff.
- A page written to do harm: nothing of it runs, loads, takes an id of the page's or leaves the folder.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_markdown_pane.py [--shots DIR]
"""
import asyncio                                                               # a late answer would be there by then
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the Ctrl modifier bit
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import move, peeked, record_sent                    # the pointer; the right edge; what is sent
from tests.e2e.sign_sizes import BAR                                         # how large a sign is, by its place
from tests.e2e.test_line_ref import DRAWN, Read, pasted, press               # the stand-in's screen; a number pressed
from tests.e2e.test_link_reveal import lines                                 # what the fake app prints
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.diff import GUIDE as FOLDER                          # the guide's folder
from tests.fakes.scenes.file_pane import CODE, DOC, LONG, PASTED             # the files

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "file_pane")                                              # the guide, then its files and its input
GUIDE, STYLE = "0000000d", "docs/style.md"                                   # the guide's row; a changed Markdown file
LEAD_OUT = "docs/shared/secret.txt"                                          # through a link that leaves the checkout
BODY = "document.querySelector('#filepane .file-body')"                      # what the wheel scrolls
FILE = "window.__ade.state().view.file"                                      # the open file
OLD = f"[...{BODY}.children].forEach((e) => {{ e.wasThere = true; }})"        # what stands in the pane now, marked
KINDS = """[...document.querySelectorAll('#filepane .md > *')].map((e) => [e.className || e.tagName.toLowerCase(),
  e.dataset.line])"""                                                        # each block, and its line of the file
HEADINGS = """[...document.querySelectorAll('#filepane .md-heading')].map((e) => [e.textContent, e.getAttribute('role'),
  e.getAttribute('aria-level')])"""                                          # as a reader of the screen is told them
LINKS = """[...document.querySelectorAll('#filepane .md-link')].map((e) => [e.querySelector('img') ? e.querySelector('img').alt
  : e.textContent, e.title, e.getAttribute('role')])"""                      # each link: its words, or its picture's; its hint
INSIDE = """(() => { const text = (sel) => [...document.querySelectorAll('#filepane ' + sel)].map((e) => e.textContent);
  const body = document.querySelector('#filepane .file-body'), sizes = [...body.querySelectorAll('*')].map((e) => getComputedStyle(e).fontSize);
  return {tasks: [...document.querySelectorAll('#filepane .md-box')].map((e) => [e.getAttribute('aria-label'), !!e.firstChild]),
    cells: text('.md-table th').concat(text('.md-table td')), right: text('.md-table .md-right'), raw: text('.md-raw'),
    coloured: text('.md-block .syn-keyword'), struck: text('.md-struck'), code: text('.md-code'), strong: text('.md-strong'),
    sizes: [...new Set(sizes)].length, wide: body.scrollWidth - body.clientWidth}; })()"""  # what the blocks hold
SWITCH = """(() => { const e = document.querySelector('#filepane .file-view'), i = ([...e.querySelectorAll('svg > g')].find((g) => g.getClientRects().length) || e).getBoundingClientRect();
  return [getComputedStyle(e).display !== 'none', e.title, e.getAttribute('aria-label') === e.title, e.querySelector('svg').dataset.icon, Math.round(i.width * 10) / 10]; })()"""
AT = """((sel, words) => { const e = [...document.querySelectorAll('#filepane ' + sel)].find((e) => !words || e.textContent === words);
  if (!e) return null; const b = document.querySelector('#filepane .file-body').getBoundingClientRect(); let r = e.getClientRects()[0];
  if (r.bottom > b.bottom || r.top < b.top && !e.matches('.file-head *')) { e.scrollIntoView({block: 'center'}); r = e.getClientRects()[0]; }
  return [r.left + r.width / 2, r.top + r.height / 2, r.left, r.right]; })"""  # where to press it, in view
TOP = """(() => { const b = document.querySelector('#filepane .file-body'), t = b.getBoundingClientRect().top + parseFloat(getComputedStyle(b).paddingTop);
  const e = [...b.querySelectorAll('.gutter[data-line], .md li, .md > [data-line]:not(ol, ul)')].find((e) => e.getBoundingClientRect().bottom > t + 1);
  return e && (e.matches('li') ? Number(e.parentNode.dataset.line) + [...e.parentNode.children].indexOf(e) : Number(e.dataset.line)); })()"""
                                                                             # the line at the top (the list: one line an item)
OF_THE_FILE = """(() => { const own = ['class', 'role', 'aria-label', 'aria-level', 'title', 'data-line', 'data-level', 'data-anchor', 'start'];
  const all = [...document.querySelectorAll('#filepane .file-body *')].filter((e) => !e.closest('svg'));
  return {tags: [...new Set(all.map((e) => e.tagName.toLowerCase()))].sort(),
    attributes: [...new Set(all.flatMap((e) => e.getAttributeNames()))].filter((n) => !own.includes(n)),
    ran: window.__ran === undefined ? null : window.__ran, apps: document.querySelectorAll('[id="app"]').length,
    shown: getComputedStyle(document.body).display,
    outside: performance.getEntriesByType('resource').map((e) => e.name).filter((n) => !n.startsWith(location.origin))}; })()"""


async def opened(person, path: str, view: str) -> None:
    """`path`, another file than the one shown, open in the pane and drawn, formatted (`.md`) or as lines (`.dline`)."""
    await person.page.eval(OLD)                                              # the head changes before the lines do
    await command(person.page, "open-file", {"path": path})                  # as a click in Files opens it
    await drawn(person, path, view)                                          # the answer drawn


async def drawn(person, path: str, view: str) -> None:
    """Wait for `path` in the pane, drawn since the last press or opening, in the view that `view` marks."""
    await until(person.page, f"document.querySelector('#filepane .path').textContent === {json.dumps(path)}"
                             f" && [...{BODY}.children].some((e) => !e.wasThere && e.querySelector('{view}'))")


async def click(person, selector: str, words: str = "", modifiers: int = 0) -> None:
    """A real press and release on what `selector` and `words` name in the pane."""
    x, y, *_ = await until(person.page, f"{AT}({json.dumps(selector)}, {json.dumps(words)})")  # its place now
    await person.page.eval(OLD)                                              # what the press may change
    await (await person.front()).mouse(x, y, modifiers=modifiers)            # pressed where it stands


async def formatted(person, seen: dict) -> None:
    """The page as drawn at a first start."""
    page = person.page                                                       # the page
    await opened(person, DOC, ".md")                                         # nothing was chosen
    await until(page, "!!document.querySelector('#filepane .md img')")       # its picture in its place
    seen["kinds"], seen["headings"] = await page.eval(KINDS), await page.eval(HEADINGS)  # the blocks
    seen["links"], seen["inside"] = await page.eval(LINKS), await page.eval(INSIDE)  # what they hold
    seen["switch"] = await page.eval(SWITCH)                                 # the head's control
    await person.shot("markdown-01-formatted")


async def follows(person, app, seen: dict) -> None:
    """Each kind of link pressed; a drag over one."""
    page = person.page                                                       # the page
    await record_sent(page)                                                  # every command from now on
    await click(person, ".md-link", "the public guide")                      # an address
    seen["web"] = [await lines(app), await page.eval(FILE)]                  # the browser asked for it; the file stays
    await click(person, ".md-link", "the style page", CTRL)                  # a file, in its folder
    seen["folder"] = [await lines(app), await page.eval(FILE)]               # the file manager asked for it
    await page.eval("window.__sent.length = 0")                              # counted from here
    _x, y, left, right = await until(page, f"{AT}('.md-link', 'the style page')")  # its two ends
    for kind, x in (("mousePressed", left + 2), ("mouseMoved", right - 2), ("mouseReleased", right - 2)):  # selected
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1})
    await asyncio.sleep(0.5)                                                 # an answer would be here
    seen["drag"] = [await page.eval("getSelection().toString().length > 5"), await page.eval("window.__sent.slice()")]
    await page.eval("getSelection().removeAllRanges()")                      # nothing selected
    await page.eval(f"({BODY}.scrollTop = 1e6)")                             # the page's end
    seen["scrolled"] = await page.eval(f"{BODY}.scrollTop")                  # away from the top
    await click(person, ".md-link", "guide/pages.py")                        # a file of the folder
    await drawn(person, CODE, ".dline")                                      # its lines
    seen["file"] = [await page.eval(f"{BODY}.scrollTop"), (await page.eval(SWITCH))[0]]  # from its first line; no switch


async def switched(person, read: Read, seen: dict) -> None:
    """To the text and back with a line at the top, a number pressed, a reload, a changed file."""
    page = person.page                                                       # the page
    await opened(person, PASTED, ".md")                                      # eighty lines of a list
    await page.eval("[...document.querySelectorAll('.md li')][40].scrollIntoView({block: 'start'})")  # near its middle
    seen["top"] = [await page.eval(TOP)]                                     # the line of the file at the top
    await click(person, ".file-view")                                        # the text
    await drawn(person, PASTED, ".dline")                                    # its lines
    seen["top"].append(await page.eval(TOP))                                 # the same one
    seen["text"] = [await page.eval(SWITCH), await page.eval("window.__ade.state().settings.values.markdown")]
    read.new()                                                               # nothing of before
    await press(person, seen["top"][0])                                      # its number
    seen["number"] = await read.until(b" \x1b[201~")                         # typed, as any file's
    await click(person, ".file-view")                                        # and back
    await drawn(person, PASTED, ".md")                                       # formatted
    seen["top"].append(await page.eval(TOP))                                 # the same one
    await click(person, ".file-view")                                        # the text again
    await drawn(person, PASTED, ".dline")                                    # as chosen
    await page.send("Page.reload")                                           # a new start of the page
    assert await person.wait_ready()                                         # drawn again
    await drawn(person, PASTED, ".dline")                                    # still the text
    await opened(person, STYLE, ".dline.add")                                # a changed file: its text is its diff
    seen["diff"] = await page.eval("document.querySelectorAll('#filepane .dline.del').length")  # a line taken out
    await click(person, ".file-view")                                        # formatted
    await drawn(person, STYLE, ".md")                                        # the file as it is now
    seen["changed"] = await page.eval("document.querySelector('#filepane .md').textContent")
    await opened(person, LONG, ".md")                                        # more headings than are drawn
    seen["long"] = await page.eval("[document.querySelectorAll('#filepane .md-heading').length, "
                                   "document.querySelector('#filepane .diff-page').textContent]")
    await click(person, ".diff-page")                                        # what is left out
    await drawn(person, LONG, ".dline")                                      # the text has it all
    seen["whole"] = await page.eval("document.querySelectorAll('#filepane .dline').length")
    await page.eval(OLD)                                                     # these lines
    await command(page, "markdown", {"value": "formatted"})                  # as at the start
    await drawn(person, LONG, ".md")                                         # and drawn so
    seen["away"] = await page.eval(f"({BODY}.scrollTop = 500, {BODY}.scrollTop)")  # some way down it


async def harmless(person, app, seen: dict) -> None:
    """The page written to do harm, then its links."""
    page = person.page                                                       # the page
    await opened(person, PASTED, ".md")                                      # drawn formatted
    seen["from-top"] = await page.eval(f"{BODY}.scrollTop")                  # another file: not where that one was
    await asyncio.sleep(1.0)                                                 # what loads or runs late
    seen["harm"], seen["harm-links"] = await page.eval(OF_THE_FILE), await page.eval(LINKS)  # what it became
    seen["harm-raw"] = await page.eval("document.querySelector('#filepane .md-raw').textContent")  # as written
    await person.shot("markdown-02-written-to-do-harm")
    await click(person, ".md-link", "Down")                                  # a heading named as the page's own part
    seen["down"] = await page.eval(f"(b => [b.scrollTop > 0, b.scrollHeight - b.clientHeight - b.scrollTop < 2])({BODY})")
    await click(person, ".md-link", "nowhere")                               # a heading that is not there
    seen["nowhere"] = await until(page, SAID)                                # said
    await click(person, ".md-link", "through a link")                        # a link of the disk that leads out
    seen["out"] = await until(page, f"document.querySelector('#filepane .path').textContent === {json.dumps(LEAD_OUT)}"
                                    f" && [...{BODY}.children].every((e) => !e.wasThere) && {BODY}.textContent")  # its read
    seen["printed"] = await lines(app)                                       # nothing was opened


async def looked_at(person, seen: dict) -> None:
    """The file put away, then the pointer at the right edge: a look, formatted, with no switch."""
    page = person.page                                                       # the page
    await opened(person, DOC, ".md")                                         # a formatted page
    await command(page, "fold")                                              # put away
    await until(page, f"{FILE} === null && document.getElementById('filepane').hidden")
    await page.eval(f"{BODY}.replaceChildren()")                             # nothing left of the open one
    await move(page, 720, 450), await move(page, 1439, 450)                  # rest at the right edge
    await peeked(page, "right")                                              # the look
    await until(page, "!!document.querySelector('#filepane .file-body .md')")  # drawn
    seen["look"] = (await page.eval(SWITCH))[0]                              # no control on a look


async def checks_of(person, app, read: Read) -> dict:
    """Every step in one window, in the order a person might meet them."""
    seen: dict = {}                                                          # what was found
    await unfolded(person, GUIDE)                                            # the guide selected, attached
    await until(person.page, DRAWN)                                          # its screen
    await formatted(person, seen)                                            # what is drawn
    await follows(person, app, seen)                                         # its links
    await switched(person, read, seen)                                       # its other view
    await harmless(person, app, seen)                                        # nothing of it runs
    await looked_at(person, seen)                                            # the edge peek
    return seen                                                              # for the assertions


def test_a_markdown_file_is_shown_formatted_and_its_text_is_one_press_away(tmp_path, request):
    # Catches: a page drawn as text at a first start; a heading in a larger letter; a table or code that widens the
    # words; a link that says its words and not where it leads, one followed by a selection; a switch on a file that has
    # one view; the place lost from one view to the other; numbers dead in the text view; a choice forgotten at a
    # reload; a changed file whose diff is out of reach; a look with a control; HTML, an address or an id of the file's
    # made the page's; a link that leaves the folder.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()                                                              # made first
    read = Read(tmp)                                                         # what its stand-ins read
    seen = run_pair(tmp_path, request, SCENES, lambda person, app: checks_of(person, app, read), tmp=tmp)
    print(f"seen: {json.dumps(seen, ensure_ascii=False, default=repr)}")     # every value, before any is judged
    # what is drawn
    assert [kind for kind, _line in seen["kinds"]] == [
        "md-heading", "md-text", "md-heading", "ol", "ul", "md-quote", "md-heading", "md-block", "md-table", "md-text",
        "md-rule", "md-text"] and [int(line) for _kind, line in seen["kinds"]] == [1, 3, 6, 8, 14, 18, 21, 23, 29, 35, 37, 39]
    assert seen["headings"] == [["Writing a page", "heading", "1"], ["Before you start", "heading", "2"],
                                ["The example", "heading", "2"]]
    assert seen["links"] == [["guide/pages.py", "guide/pages.py", "link"], ["the style page", "docs/style.md", "link"],
                             ["The window with a page open", "docs/images/window.png", "link"],
                             ["the public guide", "https://example.com/guide", "link"]]
    inside = seen["inside"]                                                  # what the blocks hold
    assert inside["tasks"] == [["done", True], ["to do", False], ["to do", False]] and inside["struck"] == ["a glossary"]
    assert inside["cells"][:3] == ["part", "what it holds", "length"] and inside["right"] == ["length", "1", "20", "3"]
    assert inside["coloured"] == ["def", "return"] and inside["code"] == ["guide/pages.py"] and inside["raw"] == []
    assert inside["strong"] == ["one question"] and inside["sizes"] == 1 and inside["wide"] <= 0  # one size of letter
    assert seen["switch"] == [True, "Show the text", True, "code", BAR]      # what a press shows
    # its links
    assert seen["web"] == [["ADDRESS https://example.com/guide"], DOC]       # the browser's, once
    assert seen["folder"] == [[f"REVEALED {FOLDER}/docs/style.md"], DOC]     # the file manager's
    assert seen["drag"] == [True, []]                                        # words selected, nothing followed
    assert seen["scrolled"] > 0 and seen["file"] == [0, False]               # a short file, with no switch
    assert seen["away"] == 500 and seen["from-top"] == 0                     # a long one starts at its top
    # its other view
    first, text, again = seen["top"]                                         # the line at the top, in each view
    assert first == 57 and abs(text - first) <= 1 and abs(again - first) <= 1  # the 41st item: the same place
    assert seen["text"] == [[True, "Show it formatted", True, "book-open", int(BAR * 1.25)], "text"]  # the way back, under the pointer; the choice
    assert seen["number"] == pasted(f"{PASTED}:{first} ")                    # its numbers are any file's
    assert seen["diff"] == 1 and seen["changed"] == "made-up"                # the diff, then the file on disk
    assert seen["long"] == [4_000, "… more: show the text"] and seen["whole"] == 4_100  # all of it is one press away
    # a page written to do harm
    harm = seen["harm"]                                                      # what it became
    assert harm["tags"] == ["div", "li", "ol", "span"] and harm["attributes"] == []  # the page's own elements
    assert harm["ran"] is None and harm["apps"] == 1 and harm["shown"] != "none" and harm["outside"] == []
    assert seen["harm-raw"] == '<script>window.__ran = "script"</script>'    # shown as it was written
    assert seen["harm-links"] == [["through a link", LEAD_OUT, "link"],
                                  ["a pixel", "a picture elsewhere, not loaded: https://example.com/pixel.png", "link"],
                                  ["Down", "#app", "link"], ["nowhere", "#nowhere", "link"]]
    assert seen["down"] == [True, True] and seen["nowhere"] == "no heading of this file is #nowhere"
    assert seen["out"] == "outside the checkout" and seen["printed"] == []   # its read refused; nothing opened
    assert seen["look"] is False                                             # a look has no control
