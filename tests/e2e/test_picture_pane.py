"""Pictures in the file pane, on the fake app with the scenes `whole` and `file_pane` in headless Chrome at 1440×900. No
session is started, no address is opened (the fake browser prints it).

- A PNG, a JPEG, a GIF and a WebP are drawn, a wide or a tall one scaled down until it fits whole, a small one as large
  as it is, their size in words under them; a changed one too, whose diff has no line; the edge peek's too.
- An SVG is text, programs in it included; what is neither text nor picture is named; a picture that is too large, broken
  or not what it says is refused in words.
- In a Markdown file a picture of the folder stands in the place of its words, any other stays words; drawn again, the
  same image stays; a press on it goes where its link does.
- Nothing is asked of any address but the app's own.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_picture_pane.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from ade.model.picture import size_in_words                                  # the words of a file's size
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import move, peeked                                 # the pointer; the right edge
from tests.e2e.test_line_ref import DRAWN                                    # the stand-in's screen
from tests.e2e.test_link_reveal import lines                                 # what the fake app prints
from tests.e2e.test_markdown_pane import BODY, FILE, GUIDE, OLD, SCENES, click, drawn, opened  # the pane, driven
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.file_pane import (ALBUM, ARCHIVE, BOMB, CODE, CUT, DRAWING, INK, LOGO, PICTURE,  # the files
                                          PLAN, REPO, SKETCH, STEPS, TALL)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOWN = """(() => { const box = document.querySelector('#filepane .file-picture'), img = box.querySelector('img');
  const body = document.querySelector('#filepane .file-body'), r = img.getBoundingClientRect(), p = body.getBoundingClientRect();
  const sides = [img.naturalWidth, img.naturalHeight], scale = Math.min(r.width / sides[0], r.height / sides[1]);
  return {sides, scale, ratio: Math.abs(r.width / r.height - sides[0] / sides[1]) < 0.02, alt: img.alt, src: img.src.split(';')[0],
    whole: r.left >= p.left && r.right <= p.right && r.top >= p.top && box.lastChild.getBoundingClientRect().bottom <= p.bottom,
    over: [body.scrollWidth - body.clientWidth, body.scrollHeight - body.clientHeight], words: box.querySelector('.file-size').textContent,
    numbers: body.querySelectorAll('.gutter').length, view: getComputedStyle(document.querySelector('#filepane .file-view')).display}; })()"""
SAYS = "document.querySelector('#filepane .file-body').textContent"          # a file named, not drawn
PAGE = """(() => { const body = document.querySelector('#filepane .file-body'), images = [...body.querySelectorAll('.md img')];
  return {drawn: images.map((i) => [i.alt, i.naturalWidth, Math.round(i.getBoundingClientRect().width)]),
    words: [...body.querySelectorAll('.md-link')].map((e) => e.textContent), room: body.querySelector('.md').clientWidth,
    wide: body.scrollWidth - body.clientWidth, kept: images.filter((i) => i.kept).length}; })()"""  # a page of pictures
HARM = """({ran: window.__ran === undefined ? null : window.__ran, drawn: document.querySelectorAll('#filepane .file-body :is(svg, img)').length,
  outside: performance.getEntriesByType('resource').map((e) => e.name).filter((n) => !n.startsWith(location.origin))})"""
LIE = """(() => { const f = window.fetch; window.fetch = async (url, options) => { const answer = await f(url, options);
  if (!options || !String(options.body).includes('"file-picture"')) return answer; const said = await answer.json();
  return Response.json({ok: true, result: {...said.result, width: said.result.width * 2}}); }; window.__honest = f; })()"""
WATCH = """(() => { const f = window.fetch; window.__asked = []; window.fetch = (url, options) => {
  const sent = options && options.body ? JSON.parse(options.body) : {}; if (sent.name === 'file-picture') window.__asked.push(sent.args.path);
  return f(url, options); }; })()"""                                         # from now on, each picture asked for


async def kinds(person, seen: dict) -> None:
    """Each kind of picture, then what is not shown as one."""
    page = person.page                                                       # the page
    seen["shown"] = {}                                                       # by file
    for path in (PICTURE, PLAN, STEPS, SKETCH, INK, TALL, LOGO):             # a wide one, three small ones; no ground; tall; changed
        await opened(person, path, "img")                                    # as a click in Files opens it
        seen["shown"][path] = await page.eval(SHOWN)                         # as it stands
        await person.shot(f"picture-{path.rsplit('/', 1)[1]}")
    await opened(person, DRAWING, "img.drawing")                             # an image, which runs and loads nothing
    seen["drawing"] = [await page.eval(HARM)]                                # nothing ran
    await click(person, ".file-view")                                        # the head's switch
    await until(page, "!!document.querySelector('#filepane .dline')")        # its text
    seen["drawing"] += [await page.eval("document.querySelectorAll('#filepane .dline').length"), await page.eval(HARM)]
    seen["said"] = {}                                                        # by file
    for path in (ARCHIVE, BOMB, CUT):                                        # none is drawn
        await opened(person, path, ".diff-note")                             # its note
        seen["said"][path] = await page.eval(SAYS)                           # in words
    await page.eval(LIE)                                                     # an answer whose sides are not the picture's
    await opened(person, PLAN, ".diff-note")                                 # the one drawn above
    seen["said"][PLAN] = await page.eval(SAYS)                               # not drawn
    await page.eval("(() => { window.fetch = window.__honest; })()")         # as it was


async def album(person, app, seen: dict) -> None:
    """The Markdown page of pictures: drawn, drawn again, pressed."""
    page = person.page                                                       # the page
    await page.eval(WATCH)                                                   # each picture asked for from now on
    await opened(person, ALBUM, ".md")                                       # its words first
    await until(page, "window.__asked.length === 7 && document.querySelectorAll('#filepane .md img').length === 3")
    seen["asked"], seen["album"] = await page.eval("window.__asked.slice()"), await page.eval(PAGE)  # in order; what stands
    await person.shot("picture-page")
    await page.eval("document.querySelectorAll('#filepane .md img').forEach((i) => { i.kept = true; })")  # these images
    await page.eval(OLD)                                                     # this drawing
    await page.eval("window.__ade.widget().input('\\x05', true)")            # a file written: the pane is drawn again
    await drawn(person, ALBUM, ".md")                                        # another drawing
    seen["again"] = await page.eval(PAGE)                                    # at once
    await until(page, "window.__asked.length === 14")                        # each asked for again
    seen["later"] = await page.eval(PAGE)                                    # the same files: the same images
    await lines(app)                                                         # nothing of before
    await click(person, ".md-link:has(img[alt='the steps'])")                # the one in a link
    seen["linked"] = [await lines(app), await page.eval(FILE)]               # where the link leads
    await click(person, ".md-link:has(img[alt='the sketch'])")               # one of its own
    await drawn(person, SKETCH, "img")                                       # the picture, in the pane
    seen["own"] = (await page.eval(SHOWN))["words"]                          # its size under it


async def looked_at(person, seen: dict) -> None:
    """A picture put away, then the pointer at the right edge: a look at it."""
    page = person.page                                                       # the page
    await opened(person, CODE, ".dline"), await opened(person, PICTURE, "img")  # the large one
    await command(page, "fold")                                              # put away
    await until(page, f"{FILE} === null && document.getElementById('filepane').hidden")
    await page.eval(f"{BODY}.replaceChildren()")                             # nothing left of the open one
    await move(page, 720, 450), await move(page, 1439, 450)                  # rest at the right edge
    await peeked(page, "right")                                              # the look
    await until(page, "!!document.querySelector('#filepane .file-body .file-picture img')")  # drawn
    seen["look"] = await page.eval(SHOWN)                                    # as it stands
    seen["harm"] = await page.eval(HARM)                                     # over the whole visit


async def checks_of(person, app) -> dict:
    """Every step in one window."""
    seen: dict = {}                                                          # what was found
    await unfolded(person, GUIDE)                                            # the guide selected, attached
    await until(person.page, DRAWN)                                          # its screen
    await kinds(person, seen)                                                # one file after the other
    await album(person, app, seen)                                           # a page of them
    await looked_at(person, seen)                                            # the edge peek
    return seen                                                              # for the assertions


def test_a_picture_is_drawn_in_the_pane_and_in_a_markdown_file(tmp_path, request):
    # Catches: a picture named as «not text»; one cut by the pane, stretched, or made larger than it is; an SVG
    # whose programs ran, or whose text cannot be reached; a size read from a header and never compared with what is drawn; a picture from
    # elsewhere loaded, one outside the folder shown; a page of pictures that blinks each time a file is written.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()                                                              # made first
    seen = run_pair(tmp_path, request, SCENES, checks_of, tmp=tmp)
    print(f"seen: {json.dumps(seen, ensure_ascii=False, default=repr)}")     # every value, before any is judged
    size = size_in_words((REPO / "docs" / "images" / "window.png").stat().st_size)  # of the real picture
    sides = {PICTURE: [1280, 800], PLAN: [96, 60], STEPS: [96, 60], SKETCH: [96, 60], INK: [480, 240], TALL: [40, 1600],
             LOGO: [64, 40]}                                                 # as they are
    drawn_as = {PLAN: "jpeg", STEPS: "gif", SKETCH: "webp"}                  # as a browser names them; the others PNG
    for path, shown in seen["shown"].items():                                # each kind
        assert shown["sides"] == sides[path] and shown["alt"] == path        # the picture itself
        assert shown["src"] == f"data:image/{drawn_as.get(path, 'png')}"     # from the answer, of the kind it is
        assert shown["ratio"] and shown["whole"] and shown["over"] == [0, 0]  # all of it, nothing to scroll
        assert shown["words"].startswith(" × ".join(map(str, sides[path])) + ", ")  # its sides, then its size
        assert shown["numbers"] == 0 and shown["view"] == "none"             # no line to press, no other view
        small = path not in (PICTURE, INK, TALL)                             # it fits as it is
        assert shown["scale"] == pytest.approx(1) if small else 0.2 < shown["scale"] < 0.99  # only made smaller
    assert seen["shown"][PICTURE]["words"] == f"1280 × 800, {size}"         # in full
    safe = {"ran": None, "outside": []}                                      # nothing ran, nothing was asked outside
    assert seen["drawing"] == [{**safe, "drawn": 1}, 5, {**safe, "drawn": 0}]  # one image; five lines of text
    assert seen["said"] == {ARCHIVE: f"{ARCHIVE}: not textShow in the file manager", BOMB: f"{BOMB}: a picture over 50 million pixels, not shown",
                            CUT: f"{CUT}: a picture that cannot be drawn", PLAN: f"{PLAN}: a picture that cannot be drawn"}
    # a Markdown page of pictures
    folder = "docs/images"                                                   # of all but one
    assert seen["asked"] == [PICTURE, SKETCH, STEPS, BOMB, DRAWING, f"{folder}/none.png", "docs/shared/secret.png"]  # once
    page = seen["album"]                                                     # as drawn
    assert [name for name, *_ in page["drawn"]] == ["the window", "the sketch", "the steps"]  # in their places
    assert page["drawn"][0][1] == 1280 and page["drawn"][0][2] <= page["room"] and page["wide"] <= 0  # no wider than the page
    assert [row[1:] for row in page["drawn"][1:]] == [[96, 96], [96, 96]]    # as large as they are
    assert page["words"] == ["", "", "", "too many pixels", "a drawing", "no such file", "out", "a pixel"]  # links still
    for later in (seen["again"], seen["later"]):                             # drawn again
        assert later == {**page, "kept": 3}                                  # the same images, no words between
    assert seen["linked"] == [["ADDRESS https://example.com/steps"], ALBUM]  # the link around it
    assert seen["own"] == "96 × 60, 80 bytes"                               # its own file, in the pane
    # a look
    assert seen["look"]["whole"] and seen["look"]["numbers"] == 0            # as in the pane
    assert seen["harm"]["ran"] is None and seen["harm"]["outside"] == []     # nothing ran, nothing was asked outside
