"""The sign that lets a session lead the others, and the menu under it, in headless Chrome on the fake app with sessions
of five CLIs; who leads is the real backend's, how the orders stand is told by the scene `leading`. Every press is a real
one. The words that a press puts in the session's input: `test_lead_words.py`.

- With the setting off its sign stands there too, grey (what its press says then: `test_lead_first.py`), and no
  command makes a session lead.
- At rest, before «?», dim, in the line and in the top bar; not there for a CLI that cannot lead. A press leads; while
  another one leads the first press says so and the second moves it; a refusal is said.
- The menu: each session and how it stands, the line that tells it again, the orders left, twenty more, the end; by the pointer and by the keys; it
  follows the pushes, and goes with the leading. Each question to the person is its first line, which answers it.
- Before the first order it says so, and what to do only while the person has not done it: not to a session at work,
  nor under a question of its first order.
- A question comes as its first line while the pointer rests on another one: a press right then answers nothing, one a
  moment later does.
- A key bound to `lead-on` does the same.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_lead_control.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from ade.model.control import NO_ID                                          # a refusal's words
from tests.e2e.cdp import CTRL                                               # a modifier's bit
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.lead_page import (LEAD, LIT, MENU, ROLE, ROWS, SCENES, SIGN, allows, in_front, leads, line, menu,
                                 LINES, press_sign, refuses, tells)
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.row_drag_page import sent, watch                              # every command sent
from tests.e2e.sign_sizes import BAR, WIDE                                   # how large a sign is, by its place
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OFFER = "Let this session lead the others"
MOVES = "again: moves the lead here"
NO_INPUT = "not typed: this session shows no input now"                      # the stand-in here takes no paste
NAME = "window.__ade.state().rows.find((r) => r.key === %s).name"
SAY = "Tell it again that it leads"
LED = f"({LEAD} || {{session: null}}).session"


async def names(page, one: dict) -> dict:
    """The sessions' names, by their keys."""
    keys = [one["lead"], one["next"], *one["led"]]
    return {key: await page.eval(NAME % json.dumps(key)) for key in keys}


async def by_press(person, one: dict, seen: dict, tmp) -> None:
    """At rest; a CLI that cannot; a press; the lead moved by two; a refusal."""
    page = person.page
    await in_front(page, one["lead"])
    seen["off before"] = [(await until(page, SIGN))["title"], 0,
                   await page.eval("""fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name: 'lead-on', args: {session: window.__ade.state().view.selected}})}).then((r) => r.json())""")]
    await allows(page)
    await in_front(page, one["cannot"])
    await settle(0.3)
    seen["cannot"] = await page.eval(SIGN)
    await in_front(page, one["lead"])
    seen["rest"] = await until(page, SIGN)
    seen["keys before"] = await page.eval("document.activeElement.id")
    await watch(page)
    await press_sign(page)
    await until(page, f"{LED} === {json.dumps(one['lead'])}")
    seen["leads"], seen["keys after"] = await page.eval(SIGN), await page.eval("document.activeElement.id")
    await in_front(page, one["next"])
    seen["other"] = await page.eval(SIGN)
    await press_sign(page)
    seen["first"] = [await until(page, SAID), (await page.eval(SIGN))["title"], await page.eval(LED)]
    await press_sign(page)
    await until(page, f"{LED} === {json.dumps(one['next'])}")
    await settle(0.2)
    seen["second"] = [await page.eval(SAID), (await page.eval(SIGN))["title"]]
    refuses(tmp, one["lead"])
    await in_front(page, one["lead"])
    await press_sign(page)
    await until(page, f"{SAID} === {json.dumps(MOVES)}")
    await press_sign(page)
    await until(page, f"{SAID}.startsWith('lead-on')")
    seen["refused"] = [await page.eval(SAID), await page.eval(LED)]
    refuses(tmp, "")
    seen["sent"] = [(c["name"], c["args"]) for c in await sent(page) if c["name"].startswith("lead")]


async def the_sentence(person, one: dict, seen: dict) -> None:
    """The menu before any order: the line that writes the first words again."""
    page = person.page
    await in_front(page, one["next"])
    seen["menu alone"] = await menu(page)
    await person.shot("lead-00-say")
    await line(page, 0)
    await until(page, SAID)
    await settle(0.2)
    seen["again"] = [await page.eval(SAID), await page.eval(MENU)]


async def by_menu(person, one: dict, seen: dict, tmp) -> None:
    """The menu's lines by the pointer and by the keys, while the orders change, until the leading ends."""
    page, (a, b, c) = person.page, one["led"]
    await the_sentence(person, one, seen)
    tells(tmp, orders=17, given={a: "working", b: "answered", c: "asks_you", one["lead"]: "waits"})
    await until(page, f"{LEAD}.given.length === 4")
    seen["at work"] = (await page.eval(SIGN))["title"]
    seen["menu"] = await menu(page)
    seen["states"] = await page.eval("""[...document.querySelectorAll('.lead-state')].map((e) => getComputedStyle(e).color)""")
    seen["edges"] = await page.eval("""[document.querySelector('.popup-menu').getBoundingClientRect().right,
      document.querySelector('#controls').getBoundingClientRect().right].map(Math.round)""")
    await person.shot("lead-01-menu")
    await person.key("ArrowDown")
    await person.key("ArrowDown")
    seen["lit"] = [await page.eval(LIT)]
    tells(tmp, orders=18, given={a: "answered", b: "working", c: "ended", one["lead"]: "not_taken"})
    await until(page, f"({MENU} || []).includes('(18 orders given)')")
    seen["followed"], seen["lit"] = await page.eval(MENU), [*seen["lit"], await page.eval(LIT)]
    for _ in range(9):                                                       # past the words, to the end
        await person.key("ArrowDown")
    seen["lit"] = [*seen["lit"], await page.eval(LIT)]
    await person.key("ArrowUp")
    seen["lit"] = [*seen["lit"], await page.eval(LIT)]
    await person.key("Enter")                                                # the sentence again
    await settle(0.2)
    seen["closed"] = await page.eval(MENU)
    await menu(page)
    await line(page, 6)                                                      # the words between
    seen["words pressed"] = [await page.eval(MENU) is not None, await page.eval(f"{LEAD}.orders")]
    await person.key("Escape")
    tells(tmp, orders=18, held="keys", unheard="order 1 is answered",
          given={a: ["not_taken", "stopped"], b: ["waits", "unsent"], c: ["waits", "keys"], one["lead"]: ["waits", "yes"]})
    await until(page, f"{LEAD}.held === 'keys'")
    seen["held"] = await menu(page)
    await person.shot("lead-04-held")
    await line(page, 1)                                                      # a session: gone to
    await until(page, f"window.__ade.state().view.selected === {json.dumps(a)}")
    seen["went"] = [await page.eval(MENU), (await page.eval(SIGN))["title"]]
    await in_front(page, one["next"])
    await menu(page)
    answer = await page.eval("""fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name: 'lead-off', args: {}})}).then((r) => r.json())""")  # ended while the menu is open
    await until(page, f"{LEAD} === null")
    await settle(0.2)
    seen["ended"] = [answer["ok"], await page.eval(MENU), (await page.eval(SIGN))["title"]]


async def asked(person, one: dict, seen: dict, tmp) -> None:
    """Each question: the sign as it is while it leads, its line, what a press on it sends; then the end by the menu."""
    page, to = person.page, one["led"][0]
    await leads(page, one["next"])
    seen["asked"] = {}
    for kind, key in (("account", to), ("no_prompts", to), ("stopped", to)):
        tells(tmp, orders=9, given={to: "waits"}, needs=[kind, key])
        await until(page, f"({LEAD}.needs || {{}}).kind === {json.dumps(kind)}")
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 720, "y": 450}); await settle(0.3)  # off it
        sign, lines = await page.eval(SIGN), await menu(page)
        first = await page.eval("getComputedStyle(document.querySelector('.popup-line')).color")
        await person.shot(f"lead-02-{kind}")
        await watch(page)
        await line(page, 0)
        await until(page, f"{LEAD}.needs === null")
        seen["asked"][kind] = [sign["colour"], sign["title"], lines[0], first,
                               [(c["name"], c["args"]) for c in await sent(page)]]
    tells(tmp, orders=9, given={to: "waits"}, needs=["stopped", to])
    await until(page, f"({LEAD}.needs || {{}}).kind === 'stopped'")
    lines = await menu(page)
    await watch(page)
    await line(page, 1)                                                      # beside it: no
    await until(page, f"{LEAD}.needs === null")
    seen["no"] = [lines[1], [(c["name"], c["args"]) for c in await sent(page)]]
    seen["yes"] = [(await page.eval(SIGN))[k] for k in ("colour", "eyes")]
    lines = await menu(page)
    await line(page, len(lines) - 1)
    await until(page, f"{LEAD} === null")
    seen["off"] = await page.eval(SIGN)


async def by_key(person, one: dict, seen: dict) -> None:
    """The keys with nothing bound; then one bound; the session alone, its sign in the top bar."""
    page = person.page
    seen["bound"] = await page.eval("Object.values(window.__ade.state().keys).some((v) => v.includes('lead'))")
    await page.eval("""import('./js/store.js').then(({ getState, setState }) => {
      setState({ ...getState(), keys: { ...getState().keys, l: 'lead-on' } }); return 1; })""")
    await page.eval("(document.getElementById('sessions').focus(), 1)")
    await person.key("l")
    await until(page, f"{LED} === {json.dumps(one['next'])}")
    await in_front(page, one["lead"])
    await page.eval("""import('./js/store.js').then(({ getState, setState }) => {
      setState({ ...getState(), keys: { ...getState().keys, l: 'lead-on' } }); return 1; })""")
    await person.key("l")
    seen["key first"] = [await until(page, SAID), await page.eval(LED)]
    await person.key("l")
    await until(page, f"{LED} === {json.dumps(one['lead'])}")
    await page.eval("""import('./js/store.js').then(({ getState, setState }) => {
      setState({ ...getState(), keys: { ...getState().keys, l: 'lead-on' } }); return 1; })""")
    await person.key("l")
    seen["key menu"] = [await until(page, MENU), await page.eval(LIT)]
    await person.key("Escape")
    await person.key("f")                                                    # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    seen["alone"] = await until(page, SIGN)
    seen["alone menu"] = await menu(page)
    await person.shot("lead-03-alone")
    await person.key("Escape")
    await person.key("q", CTRL)


def test_the_sign_its_two_presses_and_its_menu(tmp_path, request):
    """One run."""
    async def checks(person, _app):
        await unfolded(person)
        page, seen = person.page, {}
        one = await page.eval(ROWS)
        seen["one"], seen["names"] = one, await names(page, one)
        seen["roles"] = {name: await page.eval(f"{ROLE}({json.dumps(name)})") for name in ("dim", "accent", "orange", "red")}
        await by_press(person, one, seen, tmp_path)
        await by_menu(person, one, seen, tmp_path)
        await asked(person, one, seen, tmp_path)
        await by_key(person, one, seen)
        return seen
    seen = run_pair(tmp_path, request, SCENES, checks, tmp=tmp_path)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    by_presses(seen)
    in_the_menu(seen)
    questions(seen)
    elsewhere(seen)


def by_presses(seen):
    """At rest, the first press, the second, the refusal."""
    one, role = seen["one"], seen["roles"]
    # Catches: no sign of it until Settings says so; a command that lets one lead while the person has not allowed it.
    assert seen["off before"][0] == OFFER and "Settings" in seen["off before"][2]["error"]
    # Catches: a sign offered where it can do nothing; one not beside «?», in another colour, larger than an icon.
    assert seen["cannot"] is None
    assert [seen["rest"][k] for k in ("where", "colour", "title", "said", "menu", "icon", "eyes")] == [
        "line", role["dim"], OFFER, OFFER, None, [WIDE, BAR], "none"] and "help-ctl" in seen["rest"]["next"]
    # Catches: a press that takes the keys, or a lead that is not lit.
    assert seen["keys before"] == seen["keys after"]
    assert (seen["leads"]["colour"], seen["leads"]["title"]) == (role["accent"], "leads · nobody at work")  # pointed at
    assert seen["leads"]["eyes"] == role["red"] and seen["other"]["eyes"] == "none"
    # Above, catches: the eyes left dark where it leads, or lit where another one does.
    # Catches: a lead moved by one press, a second press that sends nothing, words that stay, a refusal not said.
    assert (seen["other"]["colour"], seen["other"]["title"]) == (role["accent"], OFFER)  # the pointer rests on it
    assert seen["first"] == [MOVES, MOVES, one["lead"]] and seen["second"] == [NO_INPUT, "leads · nobody at work"]
    assert seen["refused"] == [f"lead-on: {seen['names'][one['lead']]}: {NO_ID}", one["next"]]
    assert seen["sent"] == [
        (name, {"session": key}) for name, key in (("lead-on", one["lead"]), ("lead-words", one["lead"]), ("lead-on", one["next"]),
                                                   ("lead-words", one["next"]), ("lead-on", one["lead"]))]


def in_the_menu(seen):
    """Its lines, what follows a push, the keys, its end."""
    one, name, role = seen["one"], seen["names"], seen["roles"]
    a, b, c = (name[key] for key in one["led"])
    # Catches: a line missing, out of its order or in other words; a state in the wrong tone; a menu off its line.
    assert seen["menu alone"] == [SAY, "|", "(no order yet)", "Stop leading"]  # at work already
    # Catches: a line that does nothing, or a menu left open over the words it wrote.
    assert seen["again"][0] and seen["again"][1] is None
    assert seen["at work"] == "leads · 3 at work"
    assert seen["menu"] == [f"{a} · working", f"{b} · answered", f"{c} · asks you", f"{name[one['lead']]} · waits", SAY, "|",
                            "(17 orders given)", "Stop leading"]
    assert seen["states"] == [role["dim"], role["dim"], role["orange"], role["dim"]]
    assert seen["edges"][0] == seen["edges"][1]
    # Catches: a menu that stays as it was opened, a lit line lost by a push, words that the keys stop on.
    assert seen["followed"] == [f"{a} · answered", f"{b} · working", f"{c} · ended", f"{name[one['lead']]} · not taken",
                                SAY, "|", "(18 orders given)", "Stop leading"]
    assert seen["lit"] == [b, b, "Stop leading", SAY] and seen["closed"] is None
    # Catches: an order that waits for the person's own hand, and nobody who tells them.
    assert seen["held"] == ["(it has not heard that order 1 is answered: open it)", f"{a} · not taken: you stopped it",
                            f"{b} · your words there are not sent", f"{c} · waits for your next prompt there",
                            f"{name[one['lead']]} · waits for your yes", SAY, "|", "(an answer for it is here: waits for your next prompt there)", "(18 orders given)",
                            "Stop leading"]
    assert seen["words pressed"] == [True, 18] and seen["went"] == [None, OFFER]
    # Catches: a menu that outlives the leading.
    assert seen["ended"] == [True, None, OFFER]


def questions(seen):
    """What each `needs` says, and what its line sends."""
    one, role = seen["one"], seen["roles"]
    a = seen["names"][one["led"][0]]
    # Catches: a question not in orange in the menu, a sign that says it by another colour than that it leads, a question
    # in other words, or that its line does not answer.
    def yes(kind):
        return ["lead-yes", {"session": one["led"][0], "kind": kind}]        # which question it was given to
    asks = {"account": ("work on your other accounts too: allow", yes("account")),
            "no_prompts": ("work in sessions that ask no permission: allow", yes("no_prompts")),
            "stopped": (f"you stopped «{a}»: may it go on?", yes("stopped"))}
    assert seen["asked"] == {kind: [role["accent"], words, words, role["orange"], [tuple(does)]]
                             for kind, (words, does) in asks.items()}
    # Catches: a question that can only be answered with yes, or left standing.
    assert seen["no"] == ["no, it stays stopped", [("lead-no", {"session": one["led"][0], "kind": "stopped"})]]
    assert seen["yes"] == [role["accent"], role["red"]] and (seen["off"]["colour"], seen["off"]["title"]) == (role["dim"], OFFER)


def elsewhere(seen):
    """The key bound by the person, and the session alone's bar."""
    one, a = seen["one"], seen["names"][seen["one"]["led"][0]]
    # Catches: a key of its own by default; one bound to it that asks nothing before the lead moves.
    assert seen["bound"] is False and seen["key first"] == [MOVES, one["next"]]
    assert seen["key menu"][1] == a and seen["key menu"][0][-1] == "Stop leading"
    # Catches: no sign in the top bar, or one whose menu does not open there.
    assert seen["alone"]["where"] == "bar" and "tb-help" in seen["alone"]["next"]
    assert seen["alone menu"] == seen["key menu"][0]


async def under_the_pointer(person, tmp) -> dict:
    """The menu open, the pointer at rest on a session's line; a question comes there; a press at once, one later."""
    page, seen = person.page, {}
    await unfolded(person); one = await page.eval(ROWS)
    await leads(page, one["lead"]); await settle(0.5)
    given = {one["next"]: "working", one["led"][0]: "working"}
    tells(tmp, orders=2, given=given); await until(page, f"({LEAD} || {{given: []}}).given.length === 2")
    await press_sign(page); await until(page, MENU)
    x, y = await page.eval(f"{LINES}(0)")                                    # its first line's middle
    under = f"(e => e.closest('.popup-line')?.textContent ?? null)(document.elementFromPoint({x}, {y}))"
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y}); await settle(0.3)
    seen["before"] = await page.eval(under); await watch(page)

    async def press() -> list:
        """A press where the pointer rests; the answers it sent."""
        for kind in ("mousePressed", "mouseReleased"):
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})
        await settle(0.4)
        return [one["name"] for one in await sent(page) if one["name"] in ("lead-yes", "lead-no")]

    tells(tmp, orders=2, given=given, needs=["no_prompts", one["next"]]); await until(page, f"!!{LEAD}.needs")
    seen["under it then"] = await page.eval(under)
    seen["at once"] = await press(); await settle(0.6); seen["later"] = await press()
    return seen


def test_a_line_that_comes_under_the_pointer_takes_no_press_at_once(tmp_path, request):
    """A press that was meant for what stood there says no yes."""
    tmp = tmp_path / "app-tmp"                                               # the scene reads its file there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, SCENES, lambda person, _app: under_the_pointer(person, tmp), tmp=tmp)
    assert seen["before"] != seen["under it then"] and "allow" in seen["under it then"], seen
    # Catches: a session that asks no permission given to the leading one by a press on another session's name.
    assert seen["at once"] == [] and seen["later"] == ["lead-yes"], seen


async def before_any(person, tmp) -> dict:
    """The menu's line before the first order: over a session at rest, over one at work, under a question."""
    page, seen = person.page, {}
    one = await page.eval(ROWS)
    await leads(page, one["led"][0])                                         # at rest
    seen["rest"] = (await menu(page))[-2]
    await person.key("Escape")
    tells(tmp, orders=0, given={}, needs=["account", one["led"][1]])         # its first order waits for the yes
    await until(page, f"({LEAD}.needs || {{}}).kind === 'account'")
    seen["asked"] = await menu(page)
    await person.key("Escape")
    tells(tmp, orders=0, given={})
    await until(page, f"{LEAD}.needs === null")
    await in_front(page, one["next"])                                        # at work
    await press_sign(page)
    await press_sign(page)
    await until(page, f"{LED} === {json.dumps(one['next'])}")
    seen["at work"] = (await menu(page))[-2]
    return seen


def test_before_the_first_order_it_says_what_to_do_only_while_it_is_not_done(tmp_path, request):
    """Catches: «tell it what you want done» said to a person who has: the session works on it, or asks something."""
    tmp = tmp_path / "app-tmp"                                               # the scene reads its file there
    tmp.mkdir()
    seen = run_pair(tmp_path, request, SCENES, lambda person, _app: before_any(person, tmp), tmp=tmp)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["rest"] == "(no order yet: tell it what you want done)"
    assert seen["at work"] == seen["asked"][-2] == "(no order yet)" and seen["asked"][1] == "no, it may not"
