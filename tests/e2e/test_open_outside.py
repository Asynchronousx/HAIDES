"""A press on a file that the pane cannot show, on the fake app with the scenes `whole`, `file_pane` and `views`, then the
same from a session of another coding CLI, in headless Chrome. Nothing is ever opened: the fake app prints what it would
open.

- One press on a film or a letter in Files opens it outside: the pane stays as it is, the message line says it.
- A program under a film's name, a program, a text too long to be shown: the pane, why in words, and what can be done
  instead, as presses.
- With a window that opens files itself (the third system's way): the path goes to it, once; a window that cannot opens it
  the other way.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_open_outside.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.files_menu_page import unfold                                 # folders of Files opened
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a page's command; a pause
from tests.e2e.test_line_ref import DRAWN                                    # the stand-in's screen
from tests.e2e.test_link_reveal import lines                                 # what the file manager would show
from tests.e2e.test_reader_cli import OPEN, TITLE                            # another CLI's program rests; what opens it
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import press                                   # a real press
from tests.e2e.views_page import GUIDE, SCENES, shown, told                  # a file opened, what would be opened
from tests.fakes.clis.described import KEY as OTHERS                         # the session of another CLI
from tests.fakes.clis.described_page import FILM as ITS_FILM              # a film of its folder
from tests.fakes.scenes.views import FAKED, FILM, LETTER, LONG, TOOL, TREE   # the files

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOME = "/home/user/guide/"                                                   # the guide's folder
OFFERS = "[...document.querySelectorAll('#filepane .file-offers > *')].map((e) => [e.textContent, e.getAttribute('role')])"
NEW = """import('./js/file_offers.js').then((m) => {
  const change = {path: 'new.txt', cut: true, more: null, note: null,
    lines: [{kind: '+', old: null, new: 1, text: 'a', pieces: []}]}, file = {...change, outside: true};
  return [file, change].map((result) => m.offers({path: 'new.txt', mode: 'diff'}, {ok: true, result}))
    .map((el) => el && [...el.children].map((e) => e.textContent)); })"""
FILE = "window.__ade.state().view.file"                                      # the open file
PANE = "document.querySelector('#filepane .file-body').innerText"            # what it says
ITS_SCENES = ("tests.fakes.clis.described", "tests.fakes.clis.described_page")  # the made-up CLI; its folder's files


def row(path: str) -> str:
    """The row of `path` in Files."""
    return f"#files .tree-line[data-path='{path}']"                          # as the tree draws it


async def pressed(person, app, seen: dict) -> None:
    """A film and a letter in Files, each once; the pane untouched."""
    page = person.page                                                       # the page
    await shown(person, TREE, ".dline"); await unfold(person, "media"); await lines(app)  # a file open; nothing of before
    for path in (FILM, LETTER):                                              # two kinds
        await press(person, row(path))                                       # one press
        seen[path] = [await told(app, "OPENED "), await page.eval(SAID), await page.eval(FILE)]  # opened, said, the pane
    await person.shot("outside-01-said")


async def kept(person, app, seen: dict) -> None:
    """What is not opened: a program with a film's name, a program, a long text; then what the pane offers."""
    page = person.page                                                       # the page
    for path in (FAKED, TOOL, LONG):                                         # each in the pane
        await press(person, row(path)) if path != LONG else await shown(person, LONG, ".dline")  # a press
        await until(page, f"{FILE} === '{path}' && !!document.querySelector('#filepane .file-offers')")
        seen[path] = [await told(app, "OPENED ", 0.4), (await page.eval(PANE))[:200], await page.eval(OFFERS)]
        await person.shot(f"outside-02-{path.rsplit('/', 1)[1].replace('.', '-')}")
    await press(person, "#filepane .offer"); seen["offer"] = [await told(app, "OPENED "), await page.eval(SAID)]  # the long text, outside
    await press(person, "#filepane .offer:last-child"); seen["folder"] = await lines(app)  # in its folder
    seen["new"] = await page.eval(NEW)                                       # over a new file's lines; over a change's


async def by_the_window(person, app, seen: dict) -> None:
    """A shell whose window opens files: it is asked with `window`, and falls back when it cannot."""
    page = person.page                                                       # the page
    await page.eval("window.__places = []; window.__can = true; window.adeHost = {openItem: async (p) => { window.__places.push(p); return window.__can; }}")
    await press(person, row(FILM)); await settle(0.4)                        # here a program comes forward by itself: the backend's
    seen["window"] = [await told(app, "OPENED "), await page.eval("window.__places")]
    await page.eval("""(() => { const f = window.fetch; window.__asked = []; window.fetch = async (url, o) => { const sent = o && o.body ? JSON.parse(o.body) : {};
      if (sent.name !== 'open-file') return f(url, o); window.__asked.push(sent.args.window === true); if (!sent.args.window) return f(url, o);
      return Response.json({ok: true, result: {opened: 'window', said: 'talk.mp4: opened outside HAIDES', path: 'C:/made up/talk.mp4'}}); }; })()""")
    await press(person, row(FILM)); await settle(0.4)                        # as the third system's backend answers
    seen["window opens"] = [await told(app, "OPENED ", 0.4), await page.eval("window.__places.splice(0)"), await page.eval("window.__asked.splice(0)"), await page.eval(SAID)]
    await page.eval("window.__can = false"); await press(person, row(FILM)); await settle(0.4)  # a window that cannot
    seen["window cannot"] = [await told(app, "OPENED "), await page.eval("window.__places"), await page.eval("window.__asked")]


async def checks(person, app) -> dict:
    """Every step in one window."""
    seen: dict = {}                                                          # what was found
    await unfolded(person, GUIDE); await until(person.page, DRAWN)           # the guide selected, attached
    await pressed(person, app, seen); await kept(person, app, seen); await by_the_window(person, app, seen)
    await unfold(person, "docs"); await press(person, row("docs/shared"))    # a link to a folder elsewhere
    seen["leads out"] = await person.page.eval("document.querySelector('#files .problem').textContent")
    return seen                                                              # for the assertions


def test_a_press_opens_a_film_outside_and_never_a_program(tmp_path, request):
    """Every value read once, then judged."""
    tmp = tmp_path / "app-tmp"; tmp.mkdir()                                  # the app's own folder goes there
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a pane that says it cannot show a film, two programs for one press, a press that says nothing, a pane that
    # loses the file it had.
    assert seen[FILM] == [[HOME + FILM], "talk.mp4: opened outside HAIDES", TREE]
    assert seen[LETTER] == [[HOME + LETTER], "letter.odt: opened outside HAIDES", TREE]
    # Catches: a program started by a press, one kept with no word of why, an offer to open a program, a long text with no
    # way to the whole of it.
    folder = ["Show in the file manager", "button"]                          # for any file
    assert seen[FAKED][0] == [] and "what it holds is not what its name says" in seen[FAKED][1]
    assert seen[TOOL][0] == [] and "not text" in seen[TOOL][1] and seen[TOOL][2] == [folder]
    assert seen[LONG][0] == [] and seen[LONG][2] == [["too long to show whole", None], ["open outside", "button"], folder]
    assert seen["offer"] == [[HOME + LONG], "long.txt: opened outside HAIDES"] and seen["folder"] == [f"REVEALED {HOME}{LONG}"]
    # Catches: «… more lines» as the end of a new file, with no way to the rest; a press that does nothing, unsaid.
    assert seen["new"] == [["too long to show whole", "open outside", "Show in the file manager"], None]
    assert seen["leads out"] == "shared: a link that leads out of the checkout: listed, not followed"
    # Catches: a window handed a path on a system whose programs come forward by themselves; two openings for one press; a
    # press lost when the window cannot open it.
    assert seen["window"] == [[HOME + FILM], []]                             # the backend's own way
    assert seen["window opens"] == [[], ["C:/made up/talk.mp4"], [True], "talk.mp4: opened outside HAIDES"]
    assert seen["window cannot"] == [[HOME + FILM], ["C:/made up/talk.mp4"], [True, False]]


def test_the_same_from_a_session_of_another_cli(tmp_path, request):
    """Would catch: a press that only works beside Claude Code."""
    async def body(person, app) -> list:
        """Its session opened, one press on its folder's film."""
        await unfolded(person, GUIDE)                                        # the list, the panels
        await command(person.page, "select", {"session": OTHERS}); await press(person, TITLE)  # its card: its program starts
        await until(person.page, OPEN, 20)                                   # it rests, in a real terminal
        await until(person.page, f"!!document.querySelector(\"{row(ITS_FILM)}\")"); await lines(app)
        await press(person, row(ITS_FILM))                                   # one press
        return [await told(app, "OPENED "), await person.page.eval(SAID)]    # opened, said
    opened, said = run_pair(tmp_path, request, (*SCENES, *ITS_SCENES), body)             # one run
    assert len(opened) == 1 and opened[0].endswith(f"/photos/{ITS_FILM}") and said == "clip.mp4: opened outside HAIDES"
