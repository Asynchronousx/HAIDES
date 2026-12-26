"""The filter field's caret (the person: «when selecting a folder in the search bar, the horizontal slash still blink»),
in headless Chrome at 1440×900 on the fake app, in the palettes `haides` and `haides-light`. No session is started.
The field keeps the keys in every state below; its computed `caret-color` is read in the line just opened first, and
every other state reads either that same colour (drawn) or the transparent one (not drawn):

1. Scene `folders_many` (eight folders: six lines and the line of the rest; `folders_offer` has no line of the rest):
   the line opened (drawn); ↓ onto the first folder line (not); ↓ onto the line of the rest (not); ↓ past the offer
   onto the first row (drawn); ↑ ↑ ↵ on the sixth folder, read in the same evaluation as the ↵, before any push can
   land (not), then chosen, the field empty (not); a character typed (drawn, read before any push); deleted again
   (not); ⌫ lets the folder go (drawn); a press on the first folder line, read in the same evaluation (not), then
   chosen (not). Before all these, the pointer: resting on a folder line (not), on the line of the rest (not), a
   character typed with it there, which takes the offer away (drawn), the character deleted and the offer back under it
   (not), the pointer on a session's row (drawn).
2. Scene `hidden`: the line opened and a text that hidden entries match (drawn); from the last row (its first row
   selected by the command, then ↓) ↓ onto the first hidden entry (not); ↑ back to the last row, the highlight ended
   (drawn).

Two pictures for a person (`--shots`): the line with a folder chosen and the field empty, then with a folder line
highlighted, at the size the app starts with.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_caret.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_window import frames, until                              # two frames; a page condition
from tests.fakes.scenes.hidden import LISTED, OTHER                          # the scene's two rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PALETTES = ("haides", "haides-light")                                        # both palettes
CARET = """(f => [getComputedStyle(f).caretColor, document.activeElement === f])(
  document.querySelector('#sessions .filter-field'))"""                       # the caret's colour; the keys there
NONE = "rgba(0, 0, 0, 0)"                                                    # the transparent colour, as computed
OPEN = "!!document.querySelector('#sessions .filter-folder')"                # the offer drawn
CLOSED = "document.querySelector('#sessions .filter-line').hidden"           # the line closed
FIRST_ROW = "(s => s.view.selected === s.search.keys[0])(window.__ade.state())"  # the first row selected
CHOSEN = "!!window.__ade.state().search.folder"                              # a folder chosen
HIDDEN_DRAWN = "!!document.querySelector('#sessions .filter-hidden')"        # hidden entries drawn
SELECTED = "window.__ade.state().view.selected === %r"                       # a row selected, as pushed
NOW = """(f => { %s; return [getComputedStyle(f).caretColor, document.activeElement === f]; })(
  document.querySelector('#sessions .filter-field'))"""                       # an act, and the caret in its evaluation
ENTER = "f.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true}))"  # ↵ there
PRESS = "document.querySelector('#sessions .filter-folder').click()"         # a press on the first folder line


async def read(page, seen: list, name: str) -> None:
    """The caret's colour and whether the field has the keys, named, read now (no pause)."""
    seen.append([name, *await page.eval(CARET)])                             # one read


async def keys(person, key: str, times: int) -> None:
    """`key` pressed `times` times."""
    for _ in range(times):                                                   # one at a time
        await person.key(key)                                                # through the page


async def palette(page, name: str) -> None:
    """The palette `name`, pushed and drawn."""
    assert (await command(page, "palette", {"name": name}))["ok"]           # the page's own command
    await until(page, f"window.__ade.state().settings.values.palette === {name!r}"); await frames(page)  # drawn


async def rest(person, selector: str) -> None:
    """The pointer moved onto the first element of `selector` and left there, the hover drawn."""
    x, y = await person.page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector("
                                  f"{json.dumps(selector)}).getBoundingClientRect())")  # its middle
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y}); await frames(person.page)


async def pointer_states(person, seen: list) -> None:
    """K2.1 with the pointer over the offer: two lines, the offer gone and back under it, a row."""
    page, line = person.page, "#sessions .filter-folder"                     # the page; the offer's first line
    await rest(person, "#sessions .filter-folders-more"); await read(page, seen, "pointer on the line of the rest")
    await rest(person, line); await read(page, seen, "pointer on a folder line")
    await person.type("m"); await until(page, f"!({OPEN})", 5.0)             # words typed: no offer
    await until(page, f"!document.querySelector('{line}:hover')"); await frames(page); await read(page, seen, "typed under it")
    await person.key("Backspace"); await until(page, f"!!document.querySelector('{line}:hover')", 5.0)  # back under it
    await frames(page); await read(page, seen, "the offer back under it")
    await rest(person, "#sessions .row"); await read(page, seen, "pointer on a row")  # and it stays there


async def offer_states(person, shots: bool) -> list:
    """K2.1 over the offer: opened, the pointer, two highlights, a row, a folder chosen, typed, deleted, let go."""
    page, seen = person.page, []                                             # the page; each state
    await person.key("/"); await until(page, OPEN, 5.0); await frames(page)  # the line, the offer
    await read(page, seen, "opened"); await pointer_states(person, seen)
    await person.key("ArrowDown"); await read(page, seen, "first folder line")
    if shots:                                                                # a person's picture
        await person.shot("caret-folder-line-highlighted")
    await keys(person, "ArrowDown", 6); await read(page, seen, "line of the rest")
    await person.key("ArrowDown"); await read(page, seen, "first row")       # past the offer
    await until(page, FIRST_ROW, 5.0)                                        # pushed: ↑ from it reaches the offer
    await keys(person, "ArrowUp", 2)                                         # the sixth folder line highlighted
    seen.append(["enter, same evaluation", *await page.eval(NOW % ENTER)])   # chosen by ↵, no push landed yet
    await until(page, CHOSEN, 5.0); await frames(page); await read(page, seen, "folder chosen, field empty")
    if shots:                                                                # a person's picture
        await person.shot("caret-folder-chosen-field-empty")
    await person.type("m"); await read(page, seen, "typed")                  # before the push
    await person.key("Backspace"); await read(page, seen, "deleted again")   # the field empty again
    await person.key("Backspace"); await until(page, f"!{CHOSEN}", 5.0); await frames(page)  # let go
    await read(page, seen, "let go")
    await until(page, OPEN, 5.0)                                             # the offer back
    seen.append(["press, same evaluation", *await page.eval(NOW % PRESS)])   # chosen by a press, no push landed yet
    await until(page, CHOSEN, 5.0); await frames(page); await read(page, seen, "chosen by a press")
    await person.key("Escape"); await until(page, CLOSED, 5.0)               # closed for the next palette
    return seen


async def offer(person, _app) -> dict:
    """Both palettes over the offer; the pictures in the first."""
    await unfolded(person)                                                   # the manager, the focus in the list
    seen = {}                                                                # per palette
    for name in PALETTES:                                                    # each palette
        await palette(person.page, name)
        seen[name] = await offer_states(person, name == PALETTES[0])         # the pictures once
    return seen


async def hidden_states(person) -> list:
    """K2.1 over the hidden entries: a text drawn with them, ↓ onto one, ↑ back to the rows."""
    page, seen = person.page, []                                             # the page; each state
    await person.key("/"); await until(page, "document.activeElement.className === 'filter-field'", 5.0)  # the line
    await person.type("garden"); await until(page, HIDDEN_DRAWN, 5.0); await frames(page)  # rows, then entries
    await read(page, seen, "text with hidden entries")
    assert (await command(page, "select", {"session": LISTED}))["ok"]         # the first row, by the command
    await until(page, SELECTED % LISTED, 5.0)                                # pushed
    await person.key("ArrowDown"); await until(page, SELECTED % OTHER, 5.0)  # the last row, pushed
    await person.key("ArrowDown"); await read(page, seen, "hidden entry")    # past the last row: the history
    await person.key("ArrowUp"); await read(page, seen, "back to the rows")  # the highlight ended
    await person.key("Escape"); await until(page, CLOSED, 5.0)               # closed for the next palette
    return seen


async def hidden(person, _app) -> dict:
    """Both palettes over the hidden entries."""
    await unfolded(person)                                                   # the manager, the focus in the list
    seen = {}                                                                # per palette
    for name in PALETTES:                                                    # each palette
        await palette(person.page, name)
        seen[name] = await hidden_states(person)
    return seen


def judged(states: list, off: set) -> list:
    """Each state as [name, the caret drawn, the field has the keys], against the colour read first (drawn)."""
    drawn = states[0][1]                                                     # the line just opened: drawn
    assert drawn != NONE, states                                             # a colour, not the transparent one
    return [[name, colour == drawn if name not in off else colour != NONE, focused] for name, colour, focused in states]


def test_the_caret_is_drawn_only_where_the_keys_act(tmp_path, request):
    """Every value read once, then judged."""
    seen = {"offer": run_pair(tmp_path / "offer", request, ("folders_many",), offer),
            "hidden": run_pair(tmp_path / "hidden", request, ("hidden",), hidden)}  # two runs
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    off = {"first folder line", "line of the rest", "enter, same evaluation", "folder chosen, field empty",
           "deleted again", "press, same evaluation", "chosen by a press", "hidden entry",
           "pointer on the line of the rest", "pointer on a folder line", "the offer back under it"}
    for name in PALETTES:                                                    # each palette
        # Catches: a caret blinking beside a highlight elsewhere or after a chosen folder with nothing typed, or for the
        # round trip between ↵ or a press on a folder line and the push that draws the folder; a caret gone where
        # typing goes (opened, a row, typed, let go, the highlight ended), or the keys taken from the field; a caret
        # beside a line lit under the pointer, or still away once that line is gone or the pointer has left it.
        assert judged(seen["offer"][name], off) == [
            ["opened", True, True], ["pointer on the line of the rest", False, True],
            ["pointer on a folder line", False, True], ["typed under it", True, True],
            ["the offer back under it", False, True], ["pointer on a row", True, True],
            ["first folder line", False, True], ["line of the rest", False, True],
            ["first row", True, True], ["enter, same evaluation", False, True],
            ["folder chosen, field empty", False, True], ["typed", True, True], ["deleted again", False, True],
            ["let go", True, True], ["press, same evaluation", False, True], ["chosen by a press", False, True]], name
        assert judged(seen["hidden"][name], off) == [
            ["text with hidden entries", True, True], ["hidden entry", False, True],
            ["back to the rows", True, True]], name
