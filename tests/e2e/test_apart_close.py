"""A session's own window that its person closes, its page's part (`ade/web/js/apart_close.js`), in headless Chrome on the
fake app: a stand-in `adeHost` asks as the app's window does and keeps each answer. What comes of the answers is the
shell's (`shell/test/unit/apart.test.js`, `shell/test/e2e/apart.js`) and the backend's (`test_apart_closed.py`).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_apart_close.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.apart_page import ATTACHED, loaded_with, own_page             # its page
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_closing_page import ASK, HOST, SAID                      # a window that asks; its answers
from tests.e2e.test_line_ref import DRAWN, GUIDE, Read                       # the guide's row; what a stand-in read
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "file_pane", "apart")                                     # the rows, their input, a parent
LINE = "document.querySelector('.own-words').textContent"                    # what the bar says of the session
FITS = """(() => { const [n, w, b] = ['.own-name', '.own-words', '.own-back'].map((q) =>
  document.querySelector(q).getBoundingClientRect()); return w.right <= b.left && n.right <= w.left; })()"""
TONES = "Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, [r.tone, r.actions.includes('stop')]]))"
WORDS = "again: stops it, hides it"                                          # Hide's own, of a session at work


async def checks(person, read: Read) -> dict:
    """At work: asked, Esc, the five seconds, asked again; the same one at rest: closed at once."""
    seen = {}                                                                # what was found
    await unfolded(person, GUIDE)                                            # selected, attached
    own = await own_page(person, GUIDE)                                      # out
    await loaded_with(own, HOST)
    await until(own, f"{ATTACHED} && {DRAWN}", 20)
    seen["tone"], seen["before"] = (await own.eval(TONES))[GUIDE], await own.eval(LINE)
    read.new()                                                               # nothing of before
    await own.eval(ASK)                                                      # its person closes it
    seen["asked"] = [await until(own, SAID + ".join()"), await own.eval(LINE), await own.eval(FITS)]
    await person.shot("apart-close-01-asked", page=own)
    await own.viewport(480, 320)                                             # as small as it gets
    seen["small"] = await own.eval(FITS)
    await own.viewport(1000, 640)
    await person.key("Escape", page=own)                                     # kept
    seen["esc"] = [await until(own, SAID + ".join()"), await own.eval(LINE)]
    await own.eval(ASK)
    await until(own, f"{LINE} === {json.dumps(WORDS)}")
    await person.type("k", page=own)                                         # a word for the session meanwhile
    seen["typed"], seen["still"] = await read.until(b"k"), await own.eval(LINE)
    await own.eval(SAID)
    seen["left"] = [await until(own, SAID + ".join()", 8), await own.eval(LINE)]  # five seconds later
    await own.eval("""(async () => { const { getState, setState } = await import('./js/store.js'), state = getState();
      setState({ ...state, rows: state.rows.map((r) => (r.key === %s ? { ...r, tone: 'dim', state: 'done', status: 'idle' }
        : r)) });
      window.__ask(); return 1; })()""" % json.dumps(GUIDE))                 # at rest, and closed
    seen["rest"] = [await own.eval(SAID), await own.eval(LINE)]
    await person.chrome.close_page(own)
    return seen


def test_closing_the_window_asks_only_for_a_session_at_work_and_esc_keeps_it(tmp_path, request):
    # Catches: a session at work ended by one press; a question nobody can take back; Esc that interrupts the session;
    # a session at rest that needs two; words cut, or over the way back.
    tmp = tmp_path / "app-tmp"                                               # the app's own folder goes there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, SCENES, lambda person, app: checks(person, Read(tmp)), tmp=tmp)
    print(f"seen: {seen}")                                                   # every value, before any is judged
    assert seen["tone"] == ["alive", True]                                   # at work, and Hide stops it
    assert seen["asked"] == ["shown", WORDS, True] and seen["small"] is True
    assert seen["esc"] == ["stay", seen["before"]]
    assert seen["typed"] == b"k" and seen["still"] == WORDS                  # Esc never came there, a letter did
    assert seen["left"] == ["stay", seen["before"]]
    assert seen["rest"] == [["go"], seen["before"]]
