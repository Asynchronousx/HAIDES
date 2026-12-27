"""A session that nobody has named, on the page («better to leave it out as a id as we do so the user can change it later»),
in headless Chrome on the fake app with the scene `unnamed` and, beside Claude Code, a CLI that a file describes
(`tests/fakes/clis/described`), whose program runs in a real terminal.

What each place draws, and what is pushed: the list, its hover, the line over the session, the notice in front and the
bubble behind, what a screen reader is told; the filter, by the id and by the folder; the history; New session's sessions
that run elsewhere. Then the rename field, empty with the id as its hint, and a name that a CLI gives. Last, a session of
the other CLI started from nothing. The rule is the backend's (`tests/unit/model/test_session_name.py`).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_unnamed_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.facts_page import row_facts                                   # what a rest of the pointer says
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_notify_page import MADE, install, restart                # the bubbles' stand-in; a row moved on
from tests.e2e.test_told import HEARD, LISTEN                                # what a screen reader is told
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.described import KEY as THEIRS                         # the other CLI's session, which has a name
from tests.fakes.scenes.unnamed import ASKS, CALM, ENDS, LETTER, OUT, RESTS, TITLE  # the rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("unnamed", "tests.fakes.clis.described")                           # Claude Code's rows, the other CLI's
DRAWN = """Object.fromEntries([...document.querySelectorAll('#sessions .row[data-key]')].filter((r) => !r.hidden)
  .map((r) => [r.dataset.key, r.querySelector('.name').textContent]))"""     # what the list calls each
TOP = "document.querySelector('#tab-row .tab-session .tab-text').textContent.trim()"  # over the session
LINE = """(l => l && [l.querySelector('.notice-name').textContent, l.querySelector('.notice-name').nextElementSibling.textContent,
  l.getAttribute('aria-label')])(document.querySelector('#notice .notice-line'))"""  # the notice in front
NAME = '#sessions .row[data-key="%s"] .name'                                 # a row's name
FIELD = """(f => f && [f.value, f.placeholder, document.activeElement === f])(
  document.querySelector('#sessions .rename-field'))"""                      # its text, its hint, the keys in it
HIDDEN = "[...document.querySelectorAll('#sessions .filter-hidden .name')].map((e) => e.textContent)"  # the filter's
PAST = "[...document.querySelectorAll('#panel .history-row .name')].map((e) => e.textContent)"  # the history's
ELSEWHERE = "[...document.querySelectorAll('#panel .elsewhere-row .name')].map((e) => e.textContent)"  # New session's


async def names_said(page, key: str) -> list:
    """What a rest of the pointer says of a session's names: its name, the first signs of its id, its CLI's own name."""
    said = (await row_facts(page))[key]                                      # the box's facts
    return [said["name"], said["id"], said.get("also")]                      # None: nothing more to say


async def named_by_id(person) -> dict:
    """Each place as it stands, the calm session in the pane."""
    page, seen = person.page, {}                                             # the page; per place
    await until(page, f"Object.keys({DRAWN}).length === 6")                  # the other CLI's too
    seen["list"], seen["hover"] = await page.eval(DRAWN), await names_said(page, ASKS)
    await person.shot("unnamed-01-list")
    await page.eval(LISTEN)
    await restart(page, ASKS)                                                # it needs you, the page in front
    seen["notice"] = await until(page, LINE)
    await until(page, "window.__heard.length"); seen["heard"] = await page.eval(HEARD)  # written a moment after it is drawn
    await person.shot("unnamed-02-notice")
    await page.eval("window.__note.set(false, false)")                       # another window in front
    await restart(page, ENDS)
    seen["bubble"] = (await until(page, f"(m => m.length && m)({MADE})"))[0]
    await page.eval("window.__note.set(false, true)")
    seen["found"] = {}                                                       # what is typed → rows, hidden ones
    for typed in ("3cc4", "c04e", "shop"):
        await command(page, "filter", {"text": typed}); await until(page, f"window.__ade.state().search.text === '{typed}'")
        await settle(0.3)
        seen["found"][typed] = [list(await page.eval(DRAWN)), await page.eval(HIDDEN)]
    await command(page, "filter", {})                                        # closed
    for panel, rows in (("history", PAST), ("new", ELSEWHERE)):
        await page.eval(f"(document.dispatchEvent(new CustomEvent('ade:panel', {{detail: '{panel}'}})), 1)")
        seen[panel] = await until(page, f"(n => n.length && n)({rows})", 10.0)
        await settle(0.3)
        await person.key("Escape"); await settle(0.3)
    return seen


async def given_a_name(person) -> dict:
    """The field on one without a name: Esc, then a name typed; on the one that was given it; a CLI's own name."""
    page, seen = person.page, {}                                             # the page; per step
    await page.eval(SENT); await page.eval(TAKE)                             # every command from here
    await double_press_on(person, NAME % ASKS)                               # opened by the first press
    await until(page, FIELD); await settle(1.0)                              # the pane has it, a push has come
    seen["open"], seen["top"] = await page.eval(FIELD), await page.eval(TOP)
    await person.shot("unnamed-03-field")
    await person.key("Escape"); await settle(0.4)
    seen["esc"] = [(await page.eval(DRAWN))[ASKS], [name for name, _args in await page.eval(TAKE)]]
    await double_press_on(person, NAME % ASKS); await until(page, FIELD)
    await person.key("Enter"); await settle(1.0)                             # nothing typed: it has none, as before
    seen["empty"] = (await page.eval(DRAWN))[ASKS]
    await double_press_on(person, NAME % ASKS); await until(page, FIELD)
    await person.type("my parser"); await person.key("Enter")
    await until(page, f"{DRAWN}[{json.dumps(ASKS)}] === 'my parser'")
    seen["hover"], seen["top_named"] = await names_said(page, ASKS), await page.eval(TOP)
    await double_press_on(person, NAME % ASKS); await until(page, FIELD)
    seen["again"] = await page.eval(FIELD)                                   # a name to edit now
    await person.key("Escape")
    await restart(page, RESTS)                                               # as after its first prompt
    await until(page, f"{DRAWN}[{json.dumps(RESTS)}] === {json.dumps(TITLE)}")
    return seen


async def another_cli(person) -> dict:
    """One of the other CLI, started with no first prompt: as pushed, as drawn, its field."""
    page = person.page                                                       # the page
    before = await page.eval("window.__ade.state().rows.map((r) => r.key)")
    where = await page.eval(f"window.__ade.state().rows.find((r) => r.key === {json.dumps(THEIRS)}).cwd")  # on the disk
    assert (answer := await command(page, "start", {"folder": where, "source": "madeup"}))["ok"], answer
    key = await until(page, f"(window.__ade.state().rows.find((r) => !{json.dumps(before)}.includes(r.key)) || {{}}).key")
    await until(page, f"!!document.querySelector('#sessions .row[data-key=\"{key}\"]')")
    drawn = (await page.eval(DRAWN))[key]
    await double_press_on(person, NAME % key); await until(page, FIELD)
    await person.shot("unnamed-04-another-cli")
    field = await page.eval(FIELD)
    await person.key("Escape")
    return {"key": key, "drawn": drawn, "field": field, "hover": await names_said(page, key)}


async def checks(person, _app) -> dict:
    """The page with the stand-in of a bubble, the calm session in the pane; the three parts one after the other."""
    await install(person, "granted")
    await unfolded(person, CALM)
    return {"by_id": await named_by_id(person), "given": await given_a_name(person), "other": await another_cli(person)}


def test_a_session_without_a_name_is_called_by_its_id_until_it_has_one(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    at, given, other = seen["by_id"], seen["given"], seen["other"]
    # Catches: the folder's name for three sessions of one folder; a hover that says somebody named it so.
    assert at["list"] == {CALM: "tidy the price list", ASKS: ASKS, ENDS: ENDS, RESTS: RESTS, LETTER: "answer the supplier",
                          THEIRS: "sort the garden photos"} and at["hover"] == [ASKS, ASKS, None]
    # Catches: «3cc41e53 needs you», which says nothing outside the window; the two notices and the reader with
    # different words.
    assert at["notice"] == [f"{ASKS} in shop", "needs you", f"{ASKS} in shop, needs you"]
    assert at["heard"] == [f"{ASKS} in shop, needs approval"]
    assert (at["bubble"]["title"], at["bubble"]["body"]) == (f"{ENDS} in shop finished", "shop, your turn")
    # Catches: a word that stands in the list and that the filter does not find; the folder that it finds no more.
    assert at["found"] == {"3cc4": [[ASKS], []], "c04e": [[], ["c04e77f1"]],
                           "shop": [[CALM, ASKS, ENDS, RESTS], ["c04e77f1"]]}
    assert at["history"] == ["c04e77f1"] and at["new"] == [OUT[4:12]]
    # Catches: an id to be deleted before a name can be typed; Enter on an empty field that gives it one.
    assert given["open"] == ["", ASKS, True] and given["top"] == ASKS
    assert given["esc"][0] == ASKS and "rename" not in given["esc"][1] and given["empty"] == ASKS
    assert given["hover"] == ["my parser", ASKS, None] and given["top_named"] == "my parser"  # its id stays
    assert given["again"] == ["my parser", "", True]                         # with a name: as it always was
    # Catches: another CLI's new session without a word of its own, or called by the id its CLI tells later.
    own = other["key"].partition("/")[2]
    assert len(own) == 8 and other["drawn"] == own and other["field"] == ["", own, True]
    assert other["hover"] == [own, own, None]                                # one id: its name's
