"""One movement for whatever is said to the person (`js/message_moves`), in headless Chrome on the fake app with the scene
`hide_work` among the sessions of five CLIs, at 1440×900.

M1. What is said at the foot comes up from under the window's lower edge and goes back down, as the quick commands do and
    in their time, whether they are closed or open; open, their keys are there until it lies over them.
M2. It is gone for the page at once: no words, no attribute; what still moves is a picture of it at its place, with its
    words and its colours, that no reader is given and no press reaches, and that is gone after.
M3. Another message comes while the one before goes; the same words again, and new ones for a held row, change in place.
M4. The way back of a hidden session comes and goes so too, and a message that comes under it lifts it in the same time.
M5. The line of a session that needs you comes from the upper edge; the notice of an outside command and the question of a
    closing window, which stand at no edge, fade in their place. The next command of the same caller moves nothing; where
    the notice is cut, its picture shows the words that were in sight and no more, on a ground that hides what is back.
M6. With less motion asked for: everything at once, and no picture.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_message_moves.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_closing_page import ASK, LOSE, TWO, with_window          # a window that asks before it closes
from tests.e2e.test_hidden_line import SCENES, by_key, undone                # a session hidden by its key, and brought back
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hide_work import ROOF                                # a row with nothing at work

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WATCH = """(() => { const own = Element.prototype.animate; window.__moves = []; Element.prototype.animate = function (frames, how) {
  const r = this.getBoundingClientRect(); window.__moves.push({ on: this.id || this.className || 'picture',
    words: (this.innerText || '').replace(/\\s+/g, ' ').trim(), from: frames[0].transform ?? frames[0].opacity ?? 'own',
    to: frames.at(-1).transform ?? frames.at(-1).opacity ?? 'own', ms: how.duration, curve: how.easing, back: how.direction === 'reverse',
    at: [r.left, r.top, r.width, r.height].map(Math.round), ground: getComputedStyle(this).backgroundColor,
    reached: getComputedStyle(this).pointerEvents !== 'none', read: this.ariaHidden !== 'true' });
  return own.call(this, frames, how); }; return 1; })()"""                   # every movement a script starts
MOVES = "window.__moves.splice(0)"                                           # those since the last read
FOOT = """(() => { const k = document.getElementById('keymenu'), s = k.querySelector('.said'), drawn = k.hidden ? k : s;
  return { words: s.textContent, on: k.hasAttribute('data-said'), keys: getComputedStyle(k.querySelector('.menu-keys')).visibility,
    at: (r => [r.left, r.top, r.width, r.height].map(Math.round))(drawn.getBoundingClientRect()), ground: getComputedStyle(drawn).backgroundColor,
    pictures: [...document.body.children].filter((e) => e.inert).length }; })()"""  # the foot now
CALL = "import('./js/keymenu.js').then((m) => { m.%s; return [%s, window.__moves.splice(0)]; })"  # and what is so at once
DRAW = "Promise.all(['store', '%s'].map((n) => import(`./js/${n}.js`))).then(([s, m]) => { %s; return window.__moves.splice(0); })"
LINE = "m.render(s.getState(), [{ key: s.getState().rows.find((r) => r.key !== s.getState().view.selected).key, kind: 'needs', name: 'made up' }])"
OUTSIDE = "m.render({ driving: { outside: %s } })"                           # as pushed
SIGHT = """((mark) => [...mark.children].filter((part) => { const box = part.getBoundingClientRect(), word = part.lastElementChild;
  const r = word ? word.getBoundingClientRect() : box; return box.width > 2 && r.top < box.bottom - 2; }).map((e) => e.textContent.replace(/[^a-zA-Z]/g, '')))"""
MARK = f"{SIGHT}(document.querySelector('#marks .mark-outside'))"           # its words in sight; those of its picture
PICTURE = f"((e) => [{SIGHT}(e), getComputedStyle(e).backgroundColor])([...document.body.children].find((e) => e.inert))"
MIDDLE = """new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(document.getAnimations()
  .filter((a) => a.effect.getTiming().duration === 150).map((a) => { a.pause(); a.currentTime = 75; }).length))))"""  # once it
                                                                             # moves: one held in its first frame is not drawn so
ON = "document.getAnimations().map((a) => a.play()).length"                  # and on
LIFT = "Math.round(document.querySelector('.hidden-line').getBoundingClientRect().top)"
LESS = {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}


async def called(person, call: str, shot: str = "") -> dict:
    """What a module says at the foot: so at once, its movements, and once they are over; half-way in a picture."""
    page = person.page
    now, moves = await page.eval(CALL % (call, FOOT))
    if shot:
        await page.eval(MIDDLE); await person.shot(shot); await page.eval(ON)
    await settle(0.5)
    return {"now": now, "moves": moves, "then": await page.eval(FOOT)}


async def checks(person, _app) -> dict:
    """Everything read, in one walk."""
    page, seen = person.page, {}
    await with_window(person); await unfolded(person)                        # a window that asks, for M5
    assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]
    await page.eval(WATCH)
    await page.eval("import('./js/quick_bar.js').then((m) => (m.open(), 1))"); await settle(0.5)  # what all of it goes by
    await page.eval("import('./js/quick_bar.js').then((m) => (m.close(), 1))"); await settle(0.5)
    seen["bar"] = await page.eval(MOVES)
    for name, value in (("closed", "asked"), ("open", "always")):            # M1, M2
        assert (await command(page, "setting", {"name": "quick_commands", "value": value}))["ok"]; await settle(0.4)
        seen[name] = {"in": await called(person, "say('one thing')", f"moves-{name}-in"), "out": await called(person, "say('')", f"moves-{name}-out")}
    assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]; await settle(0.4)
    await called(person, "say('one thing')")                                 # M3
    seen["another"] = await called(person, "done('another')", "moves-another")
    seen["same"] = (await called(person, "done('another')"))["moves"]
    await called(person, "sayOver('into this folder')"); seen["held"] = (await called(person, "sayOver('into that one')"))["moves"]
    await called(person, "say('')")
    await by_key(person, ROOF); await settle(0.6)                            # M4
    seen["hidden in"] = [m for m in await page.eval(MOVES) if m["on"] == "hidden-line"]
    rest = await page.eval(LIFT); await page.eval(CALL % ("say('one thing')", FOOT)); await page.eval(MIDDLE)
    seen["lift"] = [rest, await page.eval(LIFT)]; await person.shot("moves-lift"); await page.eval(ON); await settle(0.5)
    seen["lift"].append(await page.eval(LIFT)); await called(person, "say('')"); seen["lift"].append(await page.eval(LIFT))
    await undone(person, ROOF); await settle(0.5)
    seen["hidden out"] = [m for m in await page.eval(MOVES) if m["words"].endswith("undo")]
    seen["top in"] = await page.eval(DRAW % ("notice", LINE)); await settle(0.5)  # M5
    seen["top out"] = await page.eval(DRAW % ("notice", "document.querySelector('#notice .notice-line').click()")); await settle(1.0)
    first, again = ({"command": "tell", "caller": "HAIDES", "at": at} for at in (1, 62))
    seen["mark in"] = await page.eval(DRAW % ("marks", OUTSIDE % json.dumps(first)))
    seen["mark again"] = await page.eval(DRAW % ("marks", OUTSIDE % json.dumps(again))); await settle(0.4)
    seen["mark out"] = await page.eval(DRAW % ("marks", OUTSIDE % "null")); await settle(0.4)
    assert (await command(page, "zoom", {"percent": 140}))["ok"]; await settle(0.8)  # no room for all of it
    await page.eval(DRAW % ("marks", OUTSIDE % json.dumps(first))); await settle(0.4); seen["cut"] = await page.eval(MARK)
    await page.eval(DRAW % ("marks", OUTSIDE % "null")); await page.eval(MIDDLE); seen["cut out"] = await page.eval(PICTURE)
    await person.shot("moves-mark-out"); await page.eval(ON)
    assert (await command(page, "zoom", {"percent": 100}))["ok"]; await settle(0.8); await page.eval(MOVES)
    await page.eval(f"{LOSE}({json.dumps(TWO)})"); await page.eval(MOVES); await page.eval(ASK); await settle(0.4)
    seen["asks in"] = await page.eval(MOVES); await person.key("Escape"); seen["asks out"] = await page.eval(MOVES); await settle(0.5)
    seen["left"] = (await page.eval(FOOT))["pictures"]
    await page.send("Emulation.setEmulatedMedia", LESS)                      # M6
    seen["less"] = [await called(person, "say('one thing')"), await called(person, "say('')")]
    return seen


def test_every_message_comes_and_goes_by_one_movement(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    up, down = seen["bar"]                                                   # the quick commands' own way
    assert (up["from"], up["to"], up["ms"], up["curve"], down["back"]) == ("translateY(100%)", "none", 150, "ease-out", True)
    comes, goes = (up["from"], "own", up["ms"], "ease-out"), ("own", up["from"], up["ms"], "ease-in")  # a reversed ease-out
    way = lambda move: (move["from"], move["to"], move["ms"], move["curve"])  # noqa: E731
    for name, on in (("closed", "keymenu"), ("open", "said")):
        came, went = seen[name]["in"], seen[name]["out"]
        # Catches: a message that is there or gone all at once, one that comes another way than it goes, or another length.
        assert [(m["on"], *way(m)) for m in came["moves"]] == [(on, *comes)], (name, came["moves"])
        assert [(m["on"], *way(m)) for m in went["moves"]] == [("picture", *goes)], (name, went["moves"])
        (picture,) = went["moves"]                                           # Catches: words that are still there for a reader
        assert (went["now"]["words"], went["now"]["on"]) == ("", False)      # or for the next key; a picture that is read,
        assert (picture["read"], picture["reached"]) == (False, False)       # or takes a press; one of another look or place
        assert (picture["words"], picture["at"], picture["ground"]) == ("one thing", came["then"]["at"], came["then"]["ground"]), name
        assert (went["now"]["pictures"], went["then"]["pictures"]) == (1, 0)  # Catches: one that is never taken away
    keys = [seen["open"][way_]["now" if at == 0 else "then"]["keys"] for way_ in ("in", "out") for at in (0, 1)]
    assert keys == ["visible", "hidden", "visible", "visible"], keys         # Catches: an empty bar before the message is there
    # Catches: a second message that only swaps its words; one said again, or a held row's, that jumps at each word.
    assert [(m["on"], m["words"], *way(m)) for m in seen["another"]["moves"]] == [
        ("picture", "one thing", *goes), ("keymenu", "another", *comes)], seen["another"]["moves"]
    assert (seen["same"], seen["held"]) == ([], [])
    assert [way(m) for m in seen["hidden in"]] == [comes] and [way(m) for m in seen["hidden out"]] == [goes], (seen["hidden in"], seen["hidden out"])
    rest, middle, lifted, back = seen["lift"]                                # Catches: the line that jumps over a message
    assert lifted < middle < rest == back, seen["lift"]
    assert [way(m) for m in seen["top in"]] == [("translateY(-150%)", "own", 150, "ease-out")], seen["top in"]
    assert [way(m) for m in seen["top out"]] == [("own", "translateY(-150%)", 150, "ease-in")], seen["top out"]
    for what in ("mark", "asks"):                                            # Catches: what stands in the middle flying in
        assert [way(m) for m in seen[f"{what} in"]] == [(0, "own", 150, "ease-out")], seen[f"{what} in"]
        assert [way(m) for m in seen[f"{what} out"]] == [("own", 0, 150, "ease-in")], seen[f"{what} out"]
    assert seen["mark again"] == [] and seen["left"] == 0                    # Catches: a flicker at each order of a lead
    # Catches: a word that had no room and shows, cut, while the notice goes; two texts one over the other.
    assert "outside" not in seen["cut"] and seen["cut out"][0] == seen["cut"] and seen["cut out"][1] != "rgba(0, 0, 0, 0)", (
        seen["cut"], seen["cut out"])
    came, went = seen["less"]                                                # Catches: a movement where none is wanted
    assert came["moves"] == went["moves"] == [] and came["now"]["words"] == "one thing" and went["now"]["pictures"] == 0
