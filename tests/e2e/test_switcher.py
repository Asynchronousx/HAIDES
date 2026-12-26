"""The session switcher's box and the arrows, in headless Chrome at 1440×900 on the fake app: scene `switcher` (the
five rows of `alive`, a start on the session alone with nothing selected; a delete takes a row out of the list, a
restart of `TURN` lists one more), scene `dots` with the same start (an interactive row, whose choice gives a card),
and scene `empty` with the same start (no session at all). No session is started: a choice attaches the fake `cat`.

W1. The session alone start, nothing selected, the keys on the page: ↓ opens the box with the mark on the first entry,
    ↑ on the last, the entries the pushed rows in the list's order; no command sent, nothing selected or attached.
W2. ↑ ↓ move the mark and go round at the ends, sending nothing; ↵ sends what a press on that row sends (`select` with
    `now`), the box closes and the keys go to the terminal once it is live. A choice that gives a card (an interactive
    row): the keys on the page, never in the terminal.
W3. Esc: closed, nothing sent, the keys where they were. A press outside the box: closed and swallowed (the start
    card's «Settings» below it opens no panel and selects nothing). While the box is open the pane's card keeps its
    place and is not painted; after Esc it is painted again where it was. The same over an interactive row's card.
W4. A click on an entry's words chooses it, wherever the mark stands.
W5. The session alone with a session attached, the keys on the page: ↓ marks the entry after it, ↑ the one before;
    the attached one is the entry where the person is (`here`), never the marked one.
W6. The keys in the terminal: ↑ and ↓ reach the session as bytes; no box.
W7. The list shown: ↑ ↓ select as before; no box. A window too narrow for the bar: the box opens.
W8. A push while open: a row added (the mark stays on its entry), the marked row removed (the mark on the nearest),
    every row removed (the box closes, the keys back on the page).
W9. An open not answered yet: ↓ and the chord open nothing. No entry at all: ↓ and the chord open nothing, and the
    start card draws no fourth line.
W10. While open, `d`, `s`, `r`, `n`, `f` and Ctrl+C send nothing and leave it as it was; Ctrl+Q
    closes it and brings the manager back with the keys in the list, as without the box.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_switcher.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.settings_page import click                                    # a real press in a shown element
from tests.e2e.switcher_page import (ACTS, BOX, FOCUS, PANE_CARD, ROWS, SELECTED, SENT, SHUT, SLOW, blurred, chord,
                                     opened, sent, stays_shut)               # the box as drawn; the commands
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.dots import DONE, ELSEWHERE                          # a row that attaches; the interactive
from tests.fakes.scenes.switcher import ARRIVED, TURN                        # the restart's row, the device's row

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LIVE = ("(t => t.kind === 'attach' && t.alive && !t.card && t.session)(window.__ade.state().terminal)")  # attached
CARD = "(t => t.card && t.card.kind)(window.__ade.state().terminal)"         # the pane's card, or none
AT = ("(r => [r.left + r.width / 2, r.top + r.height / 2])([...document.querySelectorAll('.start-act-word')]"
      ".find((e) => e.textContent === 'Settings').getBoundingClientRect())")  # the card's «Settings», as drawn
BYTES = "(s => [/\\^\\[[\\[O]A/.test(s), /\\^\\[[\\[O]B/.test(s)])(window.__ade.screen())"  # ↑ ↓ echoed by `cat -v`


async def ready(person, rows: int) -> None:
    """1440×900, `rows` rows pushed, the card drawn, every command recorded from here, the keys on the page."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, f"{ROWS}.length === {rows} && !!document.querySelector('.start-act')", 15.0)
    await page.eval(SENT)                                                    # the recorder
    await blurred(page)                                                      # the keys on the page


async def from_the_start(person) -> dict:
    """W1 and W3."""
    page, seen = person.page, {}                                             # page 1; per step
    seen["start"] = [await page.eval(SELECTED), await page.eval("window.__ade.state().view.wings"),
                     await page.eval(FOCUS), await page.eval(ROWS)]          # nothing selected, no wing
    seen["card_before"] = await page.eval(PANE_CARD)                         # the start card, painted
    await person.key("ArrowDown"); seen["down"] = await opened(page)         # W1
    seen["card_open"] = await page.eval(PANE_CARD)                           # under the box: kept, not painted
    await person.shot("switcher-01-down-at-the-start")
    seen["down_sent"] = [await sent(page), await page.eval(SELECTED), await page.eval(CARD)]
    await person.key("Escape")                                               # W3
    seen["esc"] = [await stays_shut(page), await page.eval(FOCUS), await sent(page)]
    seen["card_back"] = await page.eval(PANE_CARD)                           # painted again, where it was
    await person.key("ArrowUp"); seen["up"] = await opened(page)
    await person.key("Escape"); await until(page, SHUT)
    at = await page.eval(AT)                                                 # a line of the card, painted
    await person.key("ArrowDown"); await opened(page)                        # a press outside
    await (await person.front()).mouse(*at)                                  # where that line was: a panel
    seen["outside"] = [await stays_shut(page), await page.eval("document.getElementById('panel').hidden"),
                       await page.eval(FOCUS), await sent(page), await page.eval(SELECTED)]  # swallowed
    return seen


async def moved_and_chosen(person) -> dict:
    """W2: the ends, then ↵."""
    page, seen = person.page, {}                                             # page 1; per step
    await person.key("ArrowDown"); await opened(page)                        # the first marked
    for _ in range(4):                                                       # to the last of five
        await person.key("ArrowDown")                                        # down
    seen["bottom"] = (await page.eval(BOX))["mark"]                          # the last
    await person.key("ArrowDown"); seen["top"] = (await page.eval(BOX))["mark"]  # past it: the first
    await person.key("ArrowDown"); await person.key("ArrowDown")             # the third
    seen["marked"] = (await page.eval(BOX))["mark"]                          # by key
    seen["moved_sent"] = await sent(page)                                    # nothing
    await person.key("Enter")                                                # chosen
    seen["chosen_sent"] = await sent(page)                                   # a press's `select`
    seen["chosen"] = [await page.eval(SHUT), await until(page, LIVE, 15.0),
                      await until(page, f"{FOCUS} === 'term' && {FOCUS}", 10.0)]  # live, the keys in it
    return seen


async def around_the_attached(person) -> dict:
    """W5, W6."""
    page, seen = person.page, {}                                             # page 1; per step
    seen["alone"] = await page.eval("document.getElementById('app').hasAttribute('data-alone')")
    await person.key("ArrowDown"); await person.key("ArrowUp")               # W6: the keys in the terminal
    seen["bytes"] = [await until(page, f"{BYTES}.every(Boolean) && {BYTES}", 10.0), await stays_shut(page)]
    await blurred(page)                                                      # W5: the keys on the page
    await person.key("ArrowDown"); seen["after"] = await opened(page)
    await person.shot("switcher-02-down-over-the-attached")
    await person.key("Escape"); await until(page, SHUT)
    await person.key("ArrowUp"); seen["before"] = await opened(page)
    seen["sent"] = await sent(page)                                          # nothing
    return seen


async def keys_while_open(person) -> dict:
    """W10, then W7."""
    page, seen = person.page, {}                                             # page 1; per step
    was = await page.eval(BOX)                                               # open, from W5
    for key in "dsrnf":                                                      # the list's letters
        await person.key(key)                                                # each pressed
    await person.key("c", CTRL)                                              # a chord that is no window's
    seen["held"] = [await page.eval(BOX) == was, await sent(page)]           # unchanged, nothing sent
    await person.key("q", CTRL)                                              # the reserved chord
    seen["ctrl_q"] = [await stays_shut(page), await until(page, "!document.getElementById('bar').hidden"),
                      await until(page, f"{FOCUS} === 'list' && {FOCUS}", 10.0)]  # the manager, the list's keys
    await sent(page)                                                         # `unfold`: dropped
    await person.key("ArrowDown"); await person.key("ArrowUp")               # W7: the list shown
    seen["list"] = [[n for n, _a in await sent(page)], await stays_shut(page)]  # two selects, no box
    await page.viewport(640, 900)                                            # too narrow for the bar
    await until(page, "document.getElementById('bar').hidden")               # hidden here
    await blurred(page); await person.key("ArrowDown")                       # the keys on the page
    seen["narrow"] = [await opened(page), await sent(page)]                  # the box, nothing sent
    await person.key("Escape"); await page.viewport(1440, 900)               # as it was
    return seen


async def alone_checks(person, _app) -> dict:
    """W1, W3, W2, W5, W6, W10, W7 on one page."""
    await ready(person, 5)                                                   # the five rows, the keys on the page
    seen = await from_the_start(person)                                      # W1, W3
    seen.update(await moved_and_chosen(person))                              # W2
    seen.update(await around_the_attached(person))                           # W5, W6
    seen.update(await keys_while_open(person))                               # W10, W7
    return seen


async def card_checks(person, _app) -> dict:
    """W4, and W2's choice that gives a card (scene `dots`)."""
    page, seen = person.page, {}                                             # page 1; per step
    await ready(person, 6)                                                   # the six rows
    seen["rows"] = await page.eval(ROWS)                                     # in the list's order
    await person.key("ArrowDown"); seen["opened"] = await opened(page)       # the first marked
    await click(person, ".switcher .switch-entry .name", "made-up done")     # W4: the fourth's words
    seen["clicked"] = [await sent(page), await page.eval(SHUT), await until(page, LIVE, 15.0),
                       await until(page, f"{FOCUS} === 'term' && {FOCUS}", 10.0)]
    await blurred(page); await person.key("ArrowDown"); await opened(page)   # after the attached one
    here = seen["rows"].index((await page.eval(BOX))["mark"])                # the box goes round: from where it is
    for _step in range((seen["rows"].index(ELSEWHERE) - here) % len(seen["rows"])):  # to the interactive row
        await person.key("ArrowDown")                                        # one step
    seen["marked"] = (await page.eval(BOX))["mark"]                          # by key
    await person.key("Enter")                                                # chosen
    seen["card"] = [await sent(page), await until(page, f"{CARD} === 'elsewhere' && {CARD}", 15.0)]
    await person.shot("switcher-03-a-card-chosen")
    seen["card_focus"] = await page.eval(FOCUS)                              # the page, never the terminal
    seen["quiet"] = [await page.eval(PANE_CARD)]                             # the card, painted
    await blurred(page); await person.key("ArrowDown"); await opened(page)   # the box over it
    seen["quiet"].append(await page.eval(PANE_CARD))                         # kept, not painted
    await person.key("Escape"); await until(page, SHUT)                      # closed
    seen["quiet"].append(await page.eval(PANE_CARD))                         # painted again
    return seen


async def push_checks(person, _app) -> dict:
    """W9's open not answered, then W8."""
    page, seen = person.page, {}                                             # page 1; per step
    await ready(person, 5)                                                   # the five rows
    rows = await page.eval(ROWS)                                             # in the list's order
    await page.eval(SLOW)                                                    # `select` answered 3 s late
    await person.key("ArrowDown"); await opened(page); await person.key("Enter")  # the first chosen
    await person.key("ArrowDown"); await chord(page)                         # while unanswered
    seen["unanswered"] = [await stays_shut(page), [n for n, _a in await sent(page)]]
    await until(page, f"window.__answered && {SELECTED} === {rows[0]!r} && {FOCUS} === 'term'", 15.0)  # the keys in it
    await blurred(page); await person.key("ArrowDown")                       # the second marked
    seen["open"] = await opened(page)
    await command(page, "restart", {"session": TURN})                        # one more row listed
    seen["added"] = await until(page, f"(b => b && b.keys.includes({ARRIVED!r}) && b)({BOX})", 15.0)
    await command(page, "delete", {"session": rows[1]})                      # the marked row
    seen["removed"] = await until(page, f"(b => b && !b.keys.includes({rows[1]!r}) && b)({BOX})", 15.0)
    for key in [*rows[2:], *rows[:1], ARRIVED]:                              # every other row
        await command(page, "delete", {"session": key})                      # out of the list
    seen["none"] = [await until(page, SHUT, 20.0), await page.eval(FOCUS)]   # closed, the keys back
    return seen


async def empty_checks(person, _app) -> dict:
    """W9: no entry at all."""
    page = person.page                                                       # page 1
    await ready(person, 0)                                                   # no row
    await person.key("ArrowDown"); down = await stays_shut(page)             # nothing
    await chord(page); by_chord = await stays_shut(page)                     # nothing
    return {"shut": [down, by_chord], "acts": await page.eval(ACTS), "sent": await sent(page)}


def test_the_switcher_opens_on_the_arrows_where_the_list_is_not_shown(tmp_path, request):
    """W1-W10."""
    seen = run_pair(tmp_path, request, ("switcher",), alone_checks)          # the session alone start
    seen["dots"] = run_pair(tmp_path / "dots", request, ("dots", "start_alone"), card_checks)  # an interactive row
    seen["push"] = run_pair(tmp_path / "push", request, ("switcher",), push_checks)  # the list changes
    seen["empty"] = run_pair(tmp_path / "empty", request, ("empty", "start_alone"), empty_checks)  # no session
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    judge_alone(seen)                                                        # W1-W3, W5-W7, W10
    judge_others(seen["dots"], seen["push"], seen["empty"])                  # W2's card, W4, W8, W9


def judge_alone(seen: dict) -> None:
    """W1-W3, W5-W7, W10 on the first page."""
    selected, wings, focus, rows = seen["start"]                             # as the start left it
    assert (selected, wings, focus, len(rows)) == (None, [], "page", 5)
    # Catches: an arrow that selects unseen, a box that lists other rows, a mark not on the first or the last.
    assert (seen["down"]["keys"], seen["down"]["mark"], seen["down"]["here"], seen["down"]["holds"]) == (rows, rows[0],
                                                                                                         None, True)
    assert seen["down_sent"] == [[], None, "none"] and seen["up"]["mark"] == rows[-1]
    # Catches: Esc that sends `page:back` or leaves the box; a press outside that reaches what is under it.
    assert seen["esc"] == [True, "page", []] and seen["outside"] == [True, True, "page", [], None]
    # Catches: the card painted under the open box (a line cut by its edge), moved by it, or not painted again.
    card = seen["card_before"]                                               # visibility, then the rectangle
    assert card[0] == "visible" and seen["card_open"] == ["hidden", *card[1:]] and seen["card_back"] == card
    # Catches: a mark that stops at an end or leaves the list, a move that selects, ↵ that does not press the row.
    assert (seen["bottom"], seen["top"], seen["marked"], seen["moved_sent"]) == (rows[-1], rows[0], rows[2], [])
    assert seen["chosen_sent"] == [["select", {"session": rows[2], "now": True}]]
    assert seen["chosen"] == [True, rows[2], "term"]
    # Catches: the arrows taken from the terminal; a box that opens over the session's own keys.
    assert seen["alone"] is True and seen["bytes"] == [[True, True], True]
    # Catches: a mark that starts on the attached row, or «where I am» drawn as the mark.
    assert (seen["after"]["mark"], seen["after"]["here"]) == (rows[3], rows[2])
    assert (seen["before"]["mark"], seen["before"]["here"], seen["sent"]) == (rows[1], rows[2], [])
    # Catches: a letter or a chord that acts under the box; Ctrl+Q that is swallowed or does more than before.
    assert seen["held"] == [True, []] and seen["ctrl_q"][0] is True and seen["ctrl_q"][2] == "list"
    # Catches: the arrows changed while the list is shown, or a narrow window that selects unseen.
    assert seen["list"] == [["select", "select"], True] and seen["narrow"][1] == []
    assert seen["narrow"][0]["keys"] == rows and seen["narrow"][0]["box"][2] <= 640 - 2 * 12


def judge_others(dots: dict, push: dict, empty: dict) -> None:
    """W2's card, W4, W8, W9."""
    rows = dots["rows"]                                                      # the six, in the list's order
    # Catches: a click that only moves the mark, or chooses the marked entry instead of the one clicked.
    assert dots["opened"]["mark"] == rows[0] != DONE and dots["clicked"][1:] == [True, DONE, "term"]
    assert dots["clicked"][0] == [["select", {"session": DONE, "now": True}]]
    # Catches: the keys left in a terminal whose pty is gone after a choice that gives a card.
    assert dots["marked"] == ELSEWHERE and dots["card"][0] == [["select", {"session": ELSEWHERE, "now": True}]]
    assert dots["card_focus"] == "page"
    quiet = dots["quiet"][0]                                                 # the interactive row's card
    assert quiet[0] == "visible" and dots["quiet"][1:] == [["hidden", *quiet[1:]], quiet]
    # Catches: a box that opens while an open is unanswered (the keys meant for the session).
    assert push["unanswered"] == [True, ["select"]]
    # Catches: a mark that follows the index instead of its entry, a box left open with nothing in it.
    assert push["open"]["mark"] == push["added"]["mark"] and ARRIVED in push["added"]["keys"]
    at = push["added"]["keys"].index(push["open"]["mark"])                   # the marked entry's place
    assert push["removed"]["mark"] == push["removed"]["keys"][at] and push["none"] == [True, "page"]
    # Catches: a box with no entry, or the card offering it.
    assert empty["shut"] == [True, True] and [a[0] for a in empty["acts"]] == ["page:new", "page:settings"]
    assert empty["sent"] == []
