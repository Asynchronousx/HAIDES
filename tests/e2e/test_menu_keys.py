"""The key at the right of a menu's line (`js/popup_menu`), in headless Chrome at 1440×900 on the fake app. No coding CLI
is run.

K1. (`five_accounts`) The menu of a session of Claude Code and of one of Codex: Pin `p`, Hide `d`, History `h`, each dim at
    one right edge; no other line has one. The list's ground has New session `n` too. A reader hears the words as the
    entry's name, then the key. Hide pressed once keeps its key and the box keeps its size.
K2. The bound of the box made narrow: the key gives way, and no line's words are cut before it is gone.
K3. (`files_menu`) A file's Open has `o`; the open file's other view `ctrl+shift+v`; a copy has none.
K4. (`menu_keys`: the pin on `x`, nothing on the history) The menu says `x`, and no key beside History.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_keys.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e import files_menu_page as files                               # a file's row, its menu
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.sessions_menu_page import choose, esc, press, press_ground, right_press, row  # a row's menu
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FIVE = ("whole", "tests.fakes.clis.five_accounts")                           # sessions of five CLIs
LINES = """(() => { const b = document.querySelector('.popup-menu'), edge = b.getBoundingClientRect();
  const dim = document.createElement('i'); dim.style.color = 'var(--dim)'; document.body.append(dim);
  const quiet = getComputedStyle(dim).color; dim.remove();
  const all = [...b.querySelectorAll('.popup-line')].map((e) => { const w = e.querySelector('.popup-words') || e;
    const k = e.querySelector('.popup-key'), r = k && k.getBoundingClientRect();
    return { words: w.textContent, whole: w.scrollWidth <= w.clientWidth, key: k ? k.textContent : '',
      room: r ? r.width : null, right: r ? Math.round(edge.right - r.right) : null, high: e.offsetHeight,
      dim: k ? getComputedStyle(k).color === quiet : null, name: e.ariaLabel, then: e.ariaDescription }; });
  return { lines: all, size: [edge.width, edge.height] }; })()"""            # each line as drawn


def keys(seen: dict) -> dict:
    """The words of the lines that have a key, with it."""
    return {one["words"]: one["key"] for one in seen["lines"] if one["key"]}


async def of_sessions(person, _app) -> dict:
    """K1 and K2: the rows' menus, the ground's, a pending press, a narrow box."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager
    first = "window.__ade.state().rows.find((r) => (r.source || '') === %s).key"  # an account's first session
    mine, other = [await page.eval(first % json.dumps(source)) for source in ("", "codex")]
    for name, key in (("mine", mine), ("other", other)):
        assert await press(person, row(key)) is not None                     # its menu
        seen[name] = await page.eval(LINES)
        await person.shot(f"menu-keys-{name}")
        await choose(person, "Hide")                                       # pressed once
        seen[f"{name} pending"] = await page.eval(LINES)
        await page.eval("(document.querySelector('.popup-menu').style.maxWidth = '215px', 1)")  # hardly its words
        seen[f"{name} narrow"] = await page.eval(LINES)
        await page.eval("(document.querySelector('.popup-menu').style.maxWidth = '', 1)")
        await esc(person)
    return seen


async def of_the_ground(person, _app) -> dict:
    """K1 and K4: the menu of the list's ground, then a row's."""
    await unfolded(person)                                                   # the manager
    assert await press_ground(person) is not None                            # under the last row
    ground = await person.page.eval(LINES)
    await esc(person)
    first = await person.page.eval("window.__ade.state().rows.find((r) => r.session_id).key")
    assert await press(person, row(first)) is not None
    return {"ground": ground, "row": await person.page.eval(LINES)}


async def of_files(person, _app) -> dict:
    """K3: a file's menu, the open file's."""
    page = person.page                                                       # the page
    await files.ready(person)                                                # its session, its files
    await files.press(person, "README.md")                                   # a file with two views
    seen = {"file": await page.eval(LINES)}
    await files.choose(person, "Open")                                       # in the pane
    x, y = await until(page, "(e => { if (!e || !e.offsetParent) return null; const r = e.getBoundingClientRect();"
                             " return [r.left + 200, r.top + 60]; })(document.querySelector('.file-body'))", 10)
    await right_press(person, x, y)                                          # on its text
    await until(page, "(b => b && !b.hidden)(document.querySelector('.popup-menu'))", 5)
    return {**seen, "open": await page.eval(LINES)}


def test_the_rows_menu_shows_its_keys_for_any_cli(tmp_path, request):
    """K1 and K2, one run."""
    seen = run_pair(tmp_path, request, FIVE, of_sessions)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name in ("mine", "other"):
        box, pending, narrow = seen[name], seen[f"{name} pending"], seen[f"{name} narrow"]  # the three drawings
        words = {one["words"]: one for one in box["lines"]}                  # by its words
        # Catches: a line without its key, one with a key that does something else, another CLI's row treated apart.
        assert set(keys(box).values()) == {"p", "d", "h"} and (keys(box)["Hide"], keys(box)["History"]) == ("d", "h"), box
        # Catches: keys in the text's colour or at several edges, a higher line, a name read as one word with its key.
        keyed = [one for one in box["lines"] if one["key"]]
        assert all(one["dim"] for one in keyed) and len({one["right"] for one in keyed}) == 1, box
        assert len({one["high"] for one in box["lines"]}) == 1 and words["Hide"]["name"] == "Hide", box
        assert words["Hide"]["then"] == "d", words["Hide"]
        # Catches: a pending press that drops the key, says the old words to a reader or changes the size of the box.
        armed = next(one for one in pending["lines"] if one["words"].startswith("again"))
        assert (armed["key"], armed["name"]) == ("d", armed["words"]) and pending["size"] == box["size"], pending
        # Catches: words cut while the key has room left.
        assert narrow["size"][0] < box["size"][0] and all(one["whole"] or not one["room"] for one in narrow["lines"] if one["key"]), narrow


def test_the_list_s_ground_shows_its_keys(tmp_path, request):
    """K1, the ground, one run."""
    seen = run_pair(tmp_path, request, ("files_menu",), of_the_ground)       # few sessions: some ground is left
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    assert keys(seen["ground"]) == {"New session": "n", "History": "h"}, seen["ground"]


def test_a_changed_key_is_the_one_shown(tmp_path, request):
    """K4, one run."""
    seen = run_pair(tmp_path, request, ("files_menu", "menu_keys"), of_the_ground)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: a key written in the page, or an empty box where the map has none.
    assert keys(seen["ground"]) == {"New session": "n"} and "x" in keys(seen["row"]).values(), seen


def test_the_files_menus_show_their_keys(tmp_path, request):
    """K3, one run."""
    seen = files.run(tmp_path, request, of_files)                            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    assert keys(seen["file"]) == {"Open": "o"} and list(keys(seen["open"]).values()) == ["ctrl+shift+v"], seen
