"""The first start's offer to bring in the sessions that run outside the app, in the real page over the fake app (scene
`first_start`); every press and key is a real one of the browser. At a first start no list is drawn: the line stands on
the start screen, under its actions. With the list open it stands in the bar, where a CLI's own trouble is said and laid
out the same, but dim, since it warns of nothing, whole at the bar's narrowest and largest. «add them» puts all three in
the list with nothing selected and nothing attached, and says what was done; «not now» leaves the list as it is.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_first_offer.py [--shots DIR]
"""
import json                                                                  # values, compared as text

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the reserved chord
from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_groups_look import picture                               # a picture of the bar alone
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LINE = "#sessions .first-offer"                                              # the line
ADD, LATER = (f"{LINE} .first-offer-answer:{which}-of-type" for which in ("first", "last"))  # its two answers
DRAWN = f"""(() => {{ const e = document.querySelector('{LINE}'), b = e.getBoundingClientRect(), s = getComputedStyle(e);
  const bar = document.getElementById('sessions').getBoundingClientRect(), a = e.querySelector('.first-offer-answers');
  const probe = document.createElement('p'); probe.className = 'problem'; probe.textContent = 'x'; e.after(probe);
  probe.style.color = 'var(--dim)'; const p = getComputedStyle(probe), dim = p.color === s.color, same = ['fontSize', 'fontFamily', 'lineHeight', 'paddingLeft'].every((k) => p[k] === s[k]);
  probe.remove(); const inks = [...e.querySelectorAll('button')].map((x) => x.getBoundingClientRect());
  return {{ shown: b.height > 0, text: e.innerText.replace(/\\s+/g, ' ').trim(), same, dim,
    inside: b.left >= bar.left && b.right <= bar.right + 0.5 && e.scrollWidth <= e.clientWidth + 1,
    together: !a.hidden && inks.length === 2 && Math.abs(inks[0].top - inks[1].top) < 1 && inks[1].right <= bar.right,
    above: b.bottom <= document.querySelector('#sessions .rows').getBoundingClientRect().top + 0.5 }}; }})()"""
OFFER = "3 sessions run outside HAIDES add them not now"                   # as read
DONE = "3 sessions added. One that is open in a terminal opens here once it is closed there."
STATE = """(() => { const s = window.__ade.state(); return [s.rows.length, s.view.selected, s.first_offer ?? null,
  s.terminal.key ?? null]; })()"""                                           # the list, who is in front, the offer
OFFERED = f"document.querySelector('{LINE}') && !document.querySelector('{LINE}').hidden"
CARD = ".start-acts .first-offer"                                            # the line on the start screen
HERE = f"!!document.querySelector('{CARD}')"                                 # it stands there
SCREEN = """(() => { const box = (e) => { const b = e && e.getBoundingClientRect(); return b && b.width ? b : null; };
  const of = (s) => box(document.querySelector(s)), offer = of('.start-acts .first-offer'), acts = of('.start-acts');
  const mark = of('.card-mark-box > *'), words = of('.start-acts .first-offer-words');
  const add = of('.start-acts .first-offer-answer'), held = document.activeElement;
  return { acts: [...document.querySelectorAll('.start-act-word')].map((e) => e.textContent),
    mark: [mark.left, mark.top], offer: offer && {
      text: document.querySelector('.start-acts .first-offer').innerText.replace(/\\s+/g, ' ').trim(),
      column: Math.abs(words.left - of('.start-act-word').left) < 1 && Math.abs(add.left - words.left) < 1,
      under: add.top >= words.bottom - 1,
      inside: offer.bottom <= acts.bottom + 0.5 && offer.right <= acts.right + 0.5 },
    lines: [...document.querySelectorAll('.first-offer')].filter(box).length,
    keys: held.matches('.first-offer-answer') ? held.textContent : null }; })()"""


async def narrow(page) -> None:
    """The bar at its narrowest, the text at its largest of the brief."""
    await command(page, "widths", {"bar": 240}); await command(page, "zoom", {"percent": 140}); await settle(0.6)


def test_all_of_them_are_added_with_one_press_and_nothing_is_selected(tmp_path, request):
    # Catches: a line over the rows or cut at 240 px; an answer alone on its line, away from the other; a look of its own, or a warning's yellow;
    # one command for each session; one of them selected; no word of those that a terminal still holds.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await until(page, OFFERED, 10.0)
        wide = await page.eval(DRAWN)
        await narrow(page)
        small = await page.eval(DRAWN)
        await picture(person, "first-offer-before")
        await page.eval(SENT); await page.eval(TAKE)
        await click(person, ADD)
        await until(page, "window.__ade.state().rows.length === 3", 10.0); await settle(0.5)
        sent = [one for one in await page.eval(TAKE) if one[0] in ("first-offer", "adopt", "select")]
        after, state = await page.eval(DRAWN), await page.eval(STATE)
        await picture(person, "first-offer-after")
        await command(page, "select", {"session": "000000e3"})
        await until(page, f"document.querySelector('{LINE}').hidden", 10.0)  # the person went on
        print(json.dumps([wide, small, sent, after, state], ensure_ascii=False))
        for one in (wide, small):
            assert one == {"shown": True, "text": OFFER, "same": True, "dim": True, "inside": True, "together": True, "above": True}
        assert sent == [["first-offer", {"answer": "add"}]]
        assert (after["shown"], after["text"], after["inside"], after["same"], after["dim"]) == (True, DONE, True, True, True)
        assert state[:3] == [3, None, None]
    run_pair(tmp_path, request, ("first_start",), checks)


def test_not_now_by_the_keys_leaves_the_list_as_it_is(tmp_path, request):
    # Catches: ↵ on an answer taken by the list; a «not now» that adds them; a line that stays; the keys left on a button
    # that is gone; an answer that a later read asks again.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        await until(page, OFFERED, 10.0)
        await page.eval(SENT); await page.eval(TAKE)
        await page.eval(f"document.querySelector('{LATER}').focus()")
        await page.key("Enter", 0, "\r")                                     # with its character, as a keyboard sends it
        await until(page, f"document.querySelector('{LINE}').hidden", 10.0)
        await settle(2.5)                                                    # two more reads of the list
        sent = [one for one in await page.eval(TAKE) if one[0] in ("first-offer", "adopt", "select", "new")]
        state, hidden = await page.eval(STATE), await page.eval(f"document.querySelector('{LINE}').hidden")
        focus = await page.eval("document.activeElement.id")
        print(json.dumps([sent, state, hidden, focus]))
        assert sent == [["first-offer", {"answer": "not-now"}]] and state[:3] == [0, None, None]
        assert hidden is True and focus == "sessions"
    run_pair(tmp_path, request, ("first_start",), checks)


def test_the_start_screen_itself_asks_and_the_keys_answer(tmp_path, request):
    # Catches: a first start that says nothing of them, for the bar is closed (the line was in the bar alone); the line
    # in both places, or in none once the bar is opened and closed; a mark that jumps; Tab that reaches no answer.
    async def checks(person, app):
        page, seen = person.page, {}
        await page.viewport(1440, 900)
        await until(page, HERE, 10.0); await settle(1.0)
        seen["start"] = await page.eval(SCREEN); await person.shot("first-offer-start")
        await person.key("q", CTRL); await until(page, OFFERED, 5.0); await settle(0.5)
        seen["list"] = await page.eval(SCREEN)
        await person.key("f"); await until(page, HERE, 5.0); await settle(0.5)
        for at in ("add", "later", "again"):
            await person.key("Tab"); await settle(0.2); seen[at] = (await page.eval(SCREEN))["keys"]
        await person.shot("first-offer-start-keys")
        await page.eval(SENT); await page.eval(TAKE)
        await page.key("Enter", 0, "\r")                                     # with its character, as a keyboard sends it
        await until(page, "window.__ade.state().rows.length === 3", 10.0); await settle(0.5)
        seen["sent"] = [one for one in await page.eval(TAKE) if one[0] in ("first-offer", "adopt", "select", "new")]
        seen["done"], seen["said"] = await page.eval(SCREEN), await page.eval(SAID)
        seen["state"] = await page.eval(STATE); await person.shot("first-offer-start-done")
        print(json.dumps(seen, ensure_ascii=False)); start, there = seen["start"], seen["list"]
        assert start["offer"] == {"text": OFFER, "column": True, "under": True, "inside": True}, seen
        assert (start["lines"], there["lines"], there["offer"]) == (1, 1, None), seen
        assert start["acts"] == there["acts"] == ["New session", "Settings"], seen
        assert [seen["add"], seen["later"], seen["again"]] == ["add them", "not now", "add them"], seen
        assert seen["sent"] == [["first-offer", {"answer": "add"}]] and seen["state"][:3] == [3, None, None], seen
        assert seen["said"] == DONE and seen["done"]["offer"] is None, seen
        assert seen["done"]["acts"] == ["New session", "Settings", "Choose a session"], seen
        assert start["mark"] == there["mark"] == seen["done"]["mark"], seen
    run_pair(tmp_path, request, ("first_start",), checks)


def test_not_now_on_the_start_screen(tmp_path, request):
    # Catches: a press on the start screen that adds them, or says anything; a line that stays.
    async def checks(person, app):
        page = person.page
        await page.viewport(1000, 640)                                       # a small window: whole there too
        await until(page, HERE, 10.0); await settle(0.5)
        small = await page.eval(SCREEN)
        await page.eval(SENT); await page.eval(TAKE)
        await click(person, f"{CARD} .first-offer-answer:last-of-type")
        await until(page, f"!({HERE})", 10.0); await settle(0.3)
        sent = [one for one in await page.eval(TAKE) if one[0] in ("first-offer", "adopt", "select", "new")]
        after, said = await page.eval(SCREEN), await page.eval(SAID)
        print(json.dumps([small, sent, after, said], ensure_ascii=False))
        assert small["offer"]["inside"] and small["offer"]["text"] == OFFER
        assert sent == [["first-offer", {"answer": "not-now"}]] and said == ""
        assert after["lines"] == 0 and after["acts"] == ["New session", "Settings"] and after["mark"] == small["mark"]
    run_pair(tmp_path, request, ("first_start",), checks)
