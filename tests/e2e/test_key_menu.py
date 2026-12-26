"""The key menu as chosen on pictures, in headless Chrome on the fake
app: fewer entries, plainer words, each key bright and its word dim. From the list `n new session ↵ open f session alone ? help`, with
`e file alone` after `↵ open` while a file is open and `w waiting` before `? help` while a session needs you; from the
terminal `ctrl+q quick commands help`. The entries stand apart by space alone, 28 px; every one in the menu's own `dim`, each key in
the text colour; no sign, no bar. `↵ open` and `e file
alone` run what their keys run, a press on them leaving the focus where it was. `d`, `tab`, `o` and `ctrl+q` left the
list's menu: each still works from the list, and the help panel lists them. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_key_menu.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, command                                 # every command sent; a page's command
from tests.e2e.test_menu_clicks import CLEAR, TO_LIST, WHERE, click_entry    # the menu clicked, the focus read
from tests.e2e.test_pair_keys_open import rest_on                            # the pointer resting on a file (`o`)
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.waits import BUSY, LONG, NEW, SHORT                  # a running row, the two that wait

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MENU = r"""(() => { const box = document.querySelector('#keymenu .menu-keys');
  const d = document.createElement('div'); d.style.color = 'var(--dim)'; document.body.append(d);
  const dim = getComputedStyle(d).color; d.remove();
  return {words: box.innerText.replace(/\s+/g, ' ').trim(), dim,
    parts: [...box.children].map((e) => [e.textContent, e.className, getComputedStyle(e).color === dim]),
    apart: [...box.children].slice(1).map((e, i) => Math.round(e.getBoundingClientRect().left
      - box.children[i].getBoundingClientRect().right)),
    bars: [...box.querySelectorAll('*')].filter((e) => e.textContent.includes('│')).length,
    help: (e => e && e.getAttribute('aria-label'))([...box.children].find((e) => e.textContent === '? help'))}; })()"""
ATTACHED = """(k => (t => t.kind === 'attach' && t.session === k && t.alive && !t.card)(window.__ade.state().terminal))"""
IN_LIST = f"(w => w === 'list' && w)({WHERE})"                               # the focus in the list
IN_TERMINAL = f"(w => w === 'terminal' && w)({WHERE})"                       # the focus in the terminal
FIRST_SENT = "window.__sent.length > 0 && window.__sent.slice()"             # the first record, once there
HELP_KEYS = """[...document.querySelectorAll('.help-keys .help-row')].map((r) =>
  [r.querySelector('.help-name').textContent, r.querySelector('.help-what').textContent])"""  # the help's key list
LIST_WAITS = "n new session ↵ open f session alone w waiting ? help"   # a session needs you
LIST_CALM = "n new session ↵ open f session alone ? help"                # nobody waits
LIST_FILE = "n new session ↵ open e file alone f session alone w waiting ? help"  # a file open, someone waits
TERMINAL = "ctrl+q quick commands help"                                          # the focus in the terminal
ROOT_FILE = """(f => f && f.listings[''] && (f.listings[''].nodes.find((n) => n.kind === 'file') || {}).path)(
  window.__ade.state().panels.files)"""                                      # a file at the checkout's root, listed


async def to_list(page) -> None:
    """The focus in the list, as the reserved chord gives it; nothing recorded yet."""
    await page.eval(TO_LIST)                                                 # `ade:focus` list
    await until(page, IN_LIST, 5.0)                                          # there
    await page.eval(CLEAR)                                                   # the record emptied


async def enter_both_ways(person, row: str) -> dict:
    """↵ and a click on `↵ open`, each after the row is selected with `now` and attached alive with no card: what
    each sent, where the focus was at the press, where it went."""
    page, out = person.page, {}                                              # the page; per way
    for how in ("key", "click"):                                             # the key, then the click
        await command(page, "select", {"session": row, "now": True})         # a click's command
        await until(page, f"{ATTACHED}({json.dumps(row)})", 15.0)            # attached, the loader gone
        await to_list(page)                                                  # the list holds the keys
        held = "list" if how == "key" else await click_entry(person, "↵ open")  # the click; the focus at its press
        if how == "key":
            await person.key("Enter")                                        # the key, in the list
        out[how] = {"held": held, "focus": await until(page, IN_TERMINAL, 5.0),  # the terminal takes the keys
                    "sent": await page.eval("window.__sent.slice()")}        # nothing: the row is live
    return out


async def keys_that_left(person) -> dict:
    """`tab`, `ctrl+q` and `d` pressed in the list: what each did; `d` once («d always hides», pressed twice)
    asks no dialog of the browser (a recorder stands in for `window.confirm`), sends nothing and says what to press;
    Esc then cancels it."""
    page, out = person.page, {}                                              # the page; per key
    await to_list(page); await person.key("Tab")                             # Session or Diff
    out["tab"] = {"sent": await until(page, FIRST_SENT, 5.0), "tab": await until(
        page, "(t => t === 'diff' && t)(window.__ade.state().view.tab)", 5.0)}  # the Diff tab shown
    await command(page, "tab", {"tab": "session"})                           # back
    await to_list(page); await person.key("q", CTRL)                         # the reserved chord, in the list
    out["ctrl+q"] = {"sent": await until(page, FIRST_SENT, 5.0), "focus": await until(page, IN_LIST, 5.0)}
    await page.eval("(window.confirm = (m) => (window.__asked = m, false), 1)")  # a dialog would be recorded
    await to_list(page); await person.key("d")                               # hide, a first press
    line = await until(page, "(e => e && e.innerText.includes('again') && e.innerText.replace(/\\s+/g, ' ').trim())"
                             "(document.querySelector('#sessions .row.selected .pending'))", 5.0)  # what to press
    out["d"] = {"asked": await page.eval("window.__asked || null"), "line": line,  # no dialog; the list says it
                "sent": await page.eval("window.__sent.slice()")}            # nothing sent yet
    await person.key("Escape")                                               # cancelled, nothing sent
    return out


async def help_lists(person) -> dict:
    """The help panel opened from the list: the lines of `d`, `tab`, `o` and `ctrl+q` in its key list."""
    page = person.page                                                       # page 1
    await to_list(page); await person.key("?")                               # help
    await until(page, "document.querySelectorAll('.help-commands .help-row').length > 0", 10.0)  # its table read
    rows = await page.eval(HELP_KEYS)                                        # chord, what it does
    await person.key("Escape"); await until(page, IN_LIST, 5.0)              # closed, the list again
    return {name: what for name, what in rows if name in ("d", "tab", "o", "ctrl+q")}  # the four


async def list_checks(person, _app) -> dict:
    """The list's menu with someone waiting, ↵ both ways, the keys that left it, help; nobody waiting; the terminal."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command from now on
    await command(page, "select", {"session": NEW, "now": True})             # a calm row
    await until(page, f"{ATTACHED}({json.dumps(NEW)})", 15.0)                # attached
    await to_list(page)                                                      # the list's keys
    await until(page, "window.__ade.state().need_you > 0", 10.0)             # two rows wait
    seen["waits"] = await page.eval(MENU)                                    # the menu now
    await person.shot("key-menu-01-waits")
    seen["enter"] = await enter_both_ways(person, NEW)                       # ↵ open
    seen["left"] = await keys_that_left(person)                              # d, tab, ctrl+q
    seen["help"] = await help_lists(person)                                  # and help lists them
    for key in (LONG, SHORT):                                                # nobody waits any more
        await command(page, "stop", {"session": key})                        # the scene's stop: calm
    await until(page, "window.__ade.state().need_you === 0", 10.0)           # read again
    await to_list(page)                                                      # the list's keys
    seen["calm"] = await page.eval(MENU)                                     # the menu now
    await click_row(person, BUSY)                                            # a click: its terminal
    await until(page, IN_TERMINAL, 10.0)                                     # the session's keys
    seen["terminal"] = await page.eval(MENU)                                 # the menu there
    await person.shot("key-menu-02-terminal")
    return seen                                                              # for the assertions


def one_tone(menu: dict) -> bool:
    """Every entry a control and nothing beside them, all in the menu's `dim`, 28 px between two; no bar."""
    kinds = {cls for _, cls, _ in menu["parts"]}                             # the classes drawn
    apart = set(menu["apart"]) <= {28}                                       # each two alike
    return kinds == {"ctl key"} and apart and all(dim for *_, dim in menu["parts"]) and menu["bars"] == 0


def test_the_list_s_menu_one_tone_and_the_keys_that_left_it(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), list_checks)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: other words, groups or bars; an entry beyond these; `w` missing while someone waits.
    assert (seen["waits"]["words"], seen["calm"]["words"], seen["terminal"]["words"]) == (LIST_WAITS, LIST_CALM, TERMINAL)
    # Catches: a colour per group or kind (the middle group's purple), a bar, a greyed entry, a plain label.
    assert one_tone(seen["waits"]) and one_tone(seen["calm"]) and one_tone(seen["terminal"])
    assert seen["waits"]["help"] == "Help: every key and what it does"       # its hint, also its name
    # Catches: `↵ open` running something else than ↵, or its press taking the focus from the list.
    assert seen["enter"] == {"key": {"held": "list", "focus": "terminal", "sent": []},
                             "click": {"held": "list", "focus": "terminal", "sent": []}}
    # Catches: a key that stopped working when its entry left the menu.
    assert seen["left"]["tab"] == {"sent": ["tab"], "tab": "diff"}
    assert seen["left"]["ctrl+q"] == {"sent": ["unfold"], "focus": "list"}
    assert seen["left"]["d"] == {"asked": None, "line": "d again to hide · esc cancel", "sent": []}  # pressed twice
    # Catches: a key that left the menu and can no longer be found anywhere on the page.
    assert seen["help"] == {"tab": "show the Session, the Diff or the Shell tab", "o": "open the highlighted file",
                            "d": "take a session out of the list, stopping it when the app runs it; the history "
                                 "brings it back",                           # `d` hides
                            "ctrl+q": "the quick commands: the keys go to the list, what they do stands at the foot; "
                                      "esc goes back"}


async def file_checks(person, _app) -> dict:
    """`o` on a file the pointer rests on; the menu with the file open; `e` and a click on `e file alone`."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command from now on
    key = await page.eval("window.__ade.state().rows[2].key")                # the guide's row (its checkout)
    await command(page, "select", {"session": key, "now": True})             # a click's command
    await until(page, f"{ATTACHED}({json.dumps(key)})", 15.0)                # attached
    seen["root_file"] = await until(page, ROOT_FILE, 20.0)                   # the scene's first file at the root
    line = f"#files .tree-line[data-path={json.dumps(seen['root_file'])}]"   # its line in the tree
    await until(page, f"!!document.querySelector({json.dumps(line)})", 10.0)  # drawn
    await rest_on(person, line)                                              # the pointer on it, the keys to the page
    await person.key("o")                                                    # open it
    seen["o"] = await until(page, "window.__ade.state().view.file", 10.0)    # its path in the checkout
    await to_list(page)                                                      # the list's keys
    await until(page, "window.__ade.state().need_you > 0", 10.0)             # someone waits
    seen["file"] = await page.eval(MENU)                                     # the menu now
    await person.shot("key-menu-03-file")
    for how in ("key", "click"):                                             # the key, then the click
        await to_list(page)                                                  # the list's keys
        held = "list" if how == "key" else await click_entry(person, "e file alone")  # the focus at the press
        if how == "key":
            await person.key("e")                                            # the key, in the list
        seen[how] = {"held": held, "sent": await until(page, FIRST_SENT, 5.0), "alone": await until(
            page, "window.__ade.state().view.centre === false", 5.0), "focus": await page.eval(WHERE)}
        await command(page, "centre", {"shown": True})                       # the session back
        await until(page, "window.__ade.state().view.centre === true", 5.0)  # beside the file
    return seen                                                              # for the assertions


def test_o_opens_and_e_file_alone_runs_what_e_runs(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), file_checks)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: `o` lost with its entry (it opens the file the pointer rests on, from the page's keys).
    assert seen["o"] == seen["root_file"] and seen["o"]                      # the file under the pointer
    # Catches: `e file alone` missing, misplaced (after `↵ open`) or coloured apart.
    assert seen["file"]["words"] == LIST_FILE and one_tone(seen["file"])
    # Catches: the entry running something else than `e`, or its press taking the focus from the list.
    for how in ("key", "click"):                                             # both ways the same
        assert seen[how] == {"held": "list", "sent": ["centre"], "alone": True, "focus": "list"}, how
