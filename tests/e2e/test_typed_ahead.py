"""What a person types while a session is still opening reaches it whole, in headless Chrome on the fake app with the
scene `typed_ahead`, whose terminals say nothing for a while and then give back every byte that reaches them. Real key
events, 60 ms apart.

- **Across the end of the loader:** a sentence begun under «Attaching…» and ended in the terminal is there once, in
  order; so is one begun before the app has even heard of the press on the row. Backspace takes back what was typed there; a
  character that is composed (an accent of a dead key, an input method) is one character.
- **Before the page has drawn the press:** the answer of a press and the push that shows its session come by two ways,
  either of them first. A line typed between the two is the session's, whole, and none of its letters acts on the session
  that was in the pane before (`s` stops one). ↵ or `s` right behind an arrow is for the row that the arrow went to.
- **Before the page has its terminal:** what the terminal says comes a third way. A push that shows the session before
  that is there lets nothing of the line be lost.
- **↵ is never kept:** the words stand in the session's input, unsent, and the message line says so; what is typed after
  it follows a space. A line break of the person's own is one there too, and sends nothing.
- **Never into a question nobody has read:** for a session that waits for its person, one that has never had a turn, and
  a start, nothing of the line gets in, the part typed after the terminal has the keys included, until the hands rest.
- **Never into another session:** one chosen meanwhile gets nothing; nor does a session once a key went elsewhere.
- **What is seen:** nothing while nothing is typed; the words under the loader's, whose lines do not move by a pixel.
- **A session's own window:** the same.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_typed_ahead.py [--shots DIR]
"""
from __future__ import annotations

import asyncio                                                               # a person's pace
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_keys_come_back import LOADER, PANEL, SLOW, TO, WHERE, live  # where the keys are; the loader
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.keys_back import FIRST, HOLD_S, ONE, TWO             # two sessions that rest
from tests.fakes.scenes.typed_ahead import ASKS, FRESH                       # two that ask something

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PACE_S = 0.06                                                                # between two keys
SENTENCE = "/say the word n12x190147 in the end"                             # `s`, `h`, `n`, `r` run something in the list
FIELD = "document.querySelector('.pane-card textarea')"                      # where the words stand meanwhile
EARLY, ASKED = "came too early", "ask you something first"                   # what the message line says
LAG_S = HOLD_S + 0.4                                                          # a terminal's first screen is on its way for longer than it
                                                                             # was silent: the push is there before
LATE = """(() => { const Real = window.WebSocket, ask = window.fetch; window.__late = window.__lag = 0; window.__sent = [];
  const by = (socket, e) => { const path = new URL(socket.url).pathname;
    return path.endsWith('/term') ? window.__lag : path.endsWith('/state') && typeof e.data === 'string' ? window.__late : 0; };
  window.WebSocket = class extends Real { set onmessage(hear) { super.onmessage = (e) => by(this, e)
    ? setTimeout(() => hear(e), by(this, e)) : hear(e); } get onmessage() { return super.onmessage; } };
  window.fetch = (url, opts) => { const said = JSON.parse((opts && opts.body) || 'null');
    if (said && said.name) window.__sent.push([said.name, (said.args || {}).session || null]); return ask(url, opts); }; })()"""
                                                                             # a push drawn late, or what a terminal says;
                                                                             # the commands sent
LOOKS = """(() => { const f = %s, s = getComputedStyle(f), t = getComputedStyle(document.querySelector('.xterm-rows') ||
  document.body), b = f.getBoundingClientRect(), p = document.querySelector('.pane-card-title').getBoundingClientRect(),
  pane = document.getElementById('session-tab').getBoundingClientRect();
  return { title: [p.left, p.top, p.width, p.height], caret: s.caretColor, border: s.borderTopWidth,
    outline: s.outlineStyle, ground: s.backgroundColor, under: b.top >= p.bottom, inside: b.left >= pane.left && b.right <= pane.right,
    end: Math.round(f.scrollLeft + f.clientWidth) >= f.scrollWidth - 1, cut: f.scrollWidth > f.clientWidth,
    name: f.getAttribute('aria-label'), size: s.fontSize, height: b.height }; })()""" % FIELD


async def typed(person, text: str, page=None) -> None:
    """A line typed at a person's pace, whatever happens on the page meanwhile."""
    target = await person.front(page)                                        # in front before the first key
    await target.type_text(text, PACE_S)


async def got(person, key: str, page=None) -> str:
    """What the session `key` has read, once its terminal is there and nothing more is on its way."""
    page = page or person.page
    await until(page, live(key), HOLD_S + 8)                                 # its first screen
    await asyncio.sleep(0.5)                                                 # echoed
    return (await page.eval("window.__ade.screen()")).split(FIRST + key)[-1].strip()  # as `cat -v` writes it


async def pressed(person, key: str) -> None:
    """The row pressed, its loader there with the keys."""
    await person.page.eval(TO % "list")
    await click_row(person, key)
    await until(person.page, f"{LOADER} && {WHERE} === 'loader' && window.__ade.state().view.selected === {key!r}")


async def whole(person, _app) -> dict:
    """The sentence across the loader's end; one begun before the answer; taken back, composed, with a ↵ in it."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await click_row(person, ONE); await typed(person, SENTENCE)              # at once, and past the loader's end
    seen["across"] = [await got(person, ONE), await page.eval(WHERE)]
    await pressed(person, TWO); await typed(person, "goodd"); await person.key("Backspace")
    await typed(person, " x")
    await page.send("Input.imeSetComposition", {"text": "´", "selectionStart": 1, "selectionEnd": 1})
    await page.send("Input.insertText", {"text": "é"})                       # the accent and its letter: one character
    seen["composed"] = await got(person, TWO)
    await pressed(person, ONE); await typed(person, "one")
    await page.key("Enter", 0, "\r"); await typed(person, "two"); await page.key("Enter", 0, "\r")  # never kept
    seen["enter"] = [await got(person, ONE), EARLY in await page.eval(SAID)]
    await pressed(person, TWO); await typed(person, "a"); await page.key("Enter", SHIFT, "\r")
    await typed(person, "b")
    await person.key("Tab"); await person.key("Escape")                      # neither does anything
    seen["break"] = [await page.eval(WHERE), await got(person, TWO), await page.eval(SAID)]
    await pressed(person, ONE); await typed(person, "a")                     # a space goes down; the loader ends
    await page.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": " ", "code": "Space",
                                               "windowsVirtualKeyCode": 32})
    await until(page, live(ONE), HOLD_S + 8)
    await page.send("Input.dispatchKeyEvent", {"type": "char", "text": " ", "key": " "}); await typed(person, "b")
    seen["between"] = await got(person, ONE)                                 # its character came after
    await page.eval(TO % "list"); await click_row(person, TWO); await until(page, live(TWO), HOLD_S + 8)
    await page.eval(SLOW % "select")                                         # no press is answered at once from here on
    await page.eval(TO % "list"); await click_row(person, ONE); await typed(person, "hx"); await person.key("Backspace")
    seen["early"] = [await page.eval(PANEL), await page.eval(WHERE)]         # the list did nothing of it
    await typed(person, SENTENCE)
    seen["before the answer"] = await got(person, ONE)
    return seen


def test_what_is_typed_while_a_session_opens_reaches_it_whole(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("typed_ahead",), whole)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: finding A26: the first letters dropped, the rest in the input as if it had been typed so.
    assert seen["across"] == [SENTENCE, "terminal"]
    assert seen["composed"] in ("good xé", "good xM-CM-)")                   # `cat -v` writes the two bytes
    assert seen["enter"] == ["one two", True]                                # no `^M`: nothing was sent
    assert seen["break"] == ["loader", "a\n b", ""]                          # a line feed, drawn as one; nothing sent
    assert seen["between"] == "a b"                                          # Catches: two words made one
    # Catches: a letter typed before the answer taken for the list's, or lost.
    assert seen["early"] == [None, "list"] and seen["before the answer"] == "h" + SENTENCE


async def drawn_late(person, _app) -> dict:
    """Each press answered at once and drawn 0.6 s later: the line typed meanwhile, and what the page asked for."""
    page, seen = person.page, {}                                             # the page; per case
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": LATE})  # before the page's own
    await page.eval("(document.documentElement.dataset.old = '1')"); await page.send("Page.reload")
    await until(page, "(d => !!d && !d.dataset.old && d.dataset.state === 'ready')(document.documentElement)", 20)
    await unfolded(person)                                                   # the manager
    await click_row(person, ONE); await until(page, live(ONE), HOLD_S + 8)   # one that runs, in the pane
    await page.eval("(window.__late = 600, window.__sent = [], 1)")
    for name, key in (("late", TWO), ("back", ONE)):                         # to another that runs, and back
        await click_row(person, key); await typed(person, SENTENCE)
        seen[name] = [await got(person, key), await page.eval(WHERE), await page.eval(PANEL)]
    seen["sent"] = [one for one in await page.eval("window.__sent") if one[1]]  # those for a session
    await page.eval("(window.__late = 0, 1)"); await asyncio.sleep(0.8)      # every push drawn
    drawn = await page.eval("window.__ade.state().rows.map((r) => r.key)")   # as the list has them
    there, back = ("ArrowDown", "ArrowUp") if drawn.index(ONE) < drawn.index(TWO) else ("ArrowUp", "ArrowDown")
    await page.eval(TO % "list"); await page.eval("(window.__late = 600, window.__sent = [], 1)")
    await person.key(there); await person.key("Enter"); await typed(person, SENTENCE)  # ONE to TWO, no pause
    seen["arrow, enter"] = [await got(person, TWO), await page.eval(WHERE)]
    await page.eval("(window.__late = 0, 1)"); await asyncio.sleep(0.8)
    await page.eval(TO % "list"); await page.eval("(window.__late = 600, 1)")
    await person.key(back); await person.key("s"); await asyncio.sleep(1)  # TWO to ONE, and that one stopped
    seen["sent then"] = [one for one in await page.eval("window.__sent") if one[1]]; seen["rows"] = drawn
    await page.eval("(window.__late = 0, 1)"); await asyncio.sleep(0.8)
    await click_row(person, ONE); await until(page, live(ONE), HOLD_S + 8)
    await page.eval(f"(window.__lag = {LAG_S * 1000}, 1)")                   # the push comes first from here on
    await click_row(person, TWO); await typed(person, SENTENCE); await until(page, live(TWO), HOLD_S + 8)
    await asyncio.sleep(LAG_S); seen["terminal late"] = [await got(person, TWO), await page.eval(WHERE)]
    return seen


def test_a_line_typed_before_the_press_is_drawn_is_the_new_sessions(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("typed_ahead",), drawn_late)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the key map let go at the answer: `s` stopped the session before, and the line was lost.
    assert [one for one in seen["sent"] if one[0] not in ("select", "diff", "tree", "files", "log")] == []
    assert seen["late"] == [SENTENCE, "terminal", None] and seen["back"] == [SENTENCE, "terminal", None]
    # Catches: a key right behind an arrow that acts on the row the arrow left: the line in that session, or it stopped.
    assert seen["arrow, enter"] == [SENTENCE, "terminal"]
    assert seen["sent then"] == [["select", TWO], ["select", TWO], ["select", ONE], ["stop", ONE]]
    # Catches: finding F5: the page types into a terminal whose number it does not have yet, and that is dropped.
    assert seen["terminal late"] == [SENTENCE, "terminal"]


async def kept_out(person, _app) -> dict:
    """Nothing in a session that may ask, in a start, in another session, nor after a key elsewhere."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    for name, key in (("asks", ASKS), ("fresh", FRESH)):
        await click_row(person, key); await typed(person, SENTENCE); await person.key("Enter")  # past the loader's end
        seen[name] = [await got(person, key), ASKED in await page.eval(SAID)]
        await asyncio.sleep(0.7); await typed(person, "ok")                  # rested: read, and answered
        seen[name].append(await got(person, key))
    await pressed(person, ONE); await typed(person, "meant for one")
    await click_row(person, TWO)                                             # another one
    seen["another"] = [await got(person, TWO), await page.eval(SAID)]
    await pressed(person, ONE); await typed(person, "gone")
    await person.key("q", CTRL); await asyncio.sleep(0.2)                    # the reserved chord: the list has the keys
    seen["elsewhere"] = [await page.eval(WHERE), await page.eval(f"{FIELD}.value"), await got(person, ONE)]
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # New session
    await until(page, "document.activeElement.id === 'new-first-prompt'")
    await person.key("Enter"); await typed(person, "and more of it"); await person.key("Enter")  # not over yet
    await until(page, "window.__ade.screen().includes('claude --bg')", 15)   # its question, on the screen
    await asyncio.sleep(0.3)
    seen["start"] = await page.eval("[window.__ade.state().terminal.kind, window.__ade.screen().includes('of it')]")
    return seen


def test_nothing_typed_early_gets_into_a_question_or_another_session(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("typed_ahead",), kept_out)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line, or its second half, that answers a question nobody has read.
    assert seen["asks"] == ["", True, "ok"] and seen["fresh"] == ["", True, "ok"]
    assert seen["start"] == ["launch", False]
    assert seen["another"] == ["", ""]                                       # Catches: one session's words in another
    assert seen["elsewhere"] == ["list", "", ""]


async def looks(person, _app) -> dict:
    """The loader with nothing typed, with a word and with more than the pane is wide, dark and light, at two zooms."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    for theme, zoom in (("dark", 100), ("light", 140), ("dark", 140)):
        assert (await command(page, "palette", {"name": theme}))["ok"]
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await asyncio.sleep(0.5)
        for name, words, key in (("word", "mend it", TWO), ("long", "word " * 36 + "end", ONE)):
            await pressed(person, key)
            before = await page.eval(LOOKS)
            await page.send("Input.insertText", {"text": words}); await asyncio.sleep(0.1)
            seen[f"{theme} {zoom} {name}"] = [before, await page.eval(LOOKS)]
            await person.shot(f"{theme}-{zoom}-{name}")
            await page.eval(TO % "list"); await until(page, "!window.__ade.state().terminal.card", HOLD_S + 8)
    return seen


def test_the_words_stand_under_the_loader_and_move_nothing(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("typed_ahead",), looks)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name, (before, after) in seen.items():
        # Catches: a caret or a frame in an empty loader; its lines pushed up as the first letter comes.
        assert before["caret"] == "rgba(0, 0, 0, 0)" and before["title"] == after["title"], name
        for one in (before, after):
            assert (one["border"], one["outline"], one["ground"]) == ("0px", "none", "rgba(0, 0, 0, 0)"), name
            assert one["under"] and one["inside"] and one["name"] == "Goes into the session once it is there", name
        assert after["cut"] == name.endswith("long") and after["end"], name  # the last typed is what is seen


async def own_window(person, _app) -> dict:
    """The session sent out and typed into at once."""
    main, seen = person.page, {}                                             # the main window; what was found
    await unfolded(person, ONE); await until(main, live(ONE), HOLD_S + 8)    # open
    assert (await command(main, "out", {"session": ONE}))["ok"]              # a window of its own
    own = await person.chrome.new_page(f"{await main.eval('location.href')}?apart={ONE}")
    assert await person.wait_ready(page=own)                                 # drawn
    await until(own, live(ONE), HOLD_S + 8)
    answer = await command(main, "restart", {"session": ONE})                # its terminal opens anew
    assert answer["ok"], answer
    await until(own, f"{LOADER} && {WHERE} === 'loader'")
    await typed(person, SENTENCE, own); await person.key("Enter", page=own)  # past the loader's end
    seen["own"] = await got(person, ONE, own)
    return seen


def test_the_same_in_a_sessions_own_window(tmp_path, request):
    # Catches: a page with no key map of its own where the field loses what the main window's keeps.
    seen = run_pair(tmp_path, request, ("typed_ahead", "apart"), own_window)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # before it is judged
    assert seen["own"] == SENTENCE + "^M"                                    # whole, then sent by a ↵ that was in time
