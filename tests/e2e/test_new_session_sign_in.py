"""New session on an account nobody is signed in on (`js/panel_new`, `js/start_later`): `↵ sign in`, its CLI's own login
in the pane, then the session; in headless Chrome at 1440×900 on the fake app, every command recorded. The fake app's
first login is left with nobody signed in, its second one signs in (`second_login`).

S1. The list of `with` says «signed out» in that account's box; under the box one dim sentence, no model and nothing of
    where it edits, and the start reads `↵ sign in`.
S2. ↵ opens that account's login in the pane and starts nothing: the panel is closed, the keys are in the login.
S3. The login ended with nobody signed in: nothing starts, and the prompt stands in New session again.
S4. Another session selected since: nothing starts either, though the account is signed in then. (Told to the page by a
    state of the test's own.)
S5. The login ended and the account is signed in: the session starts as it was asked for, with its prompt, once, and the
    message line says so.
S6. «New session in <folder>» of such an account's row opens New session on that folder and account instead.
S7. A login that was left, then a second one that takes longer than the first one's start would have waited: the session
    starts once the second one has signed in.
S8. A login that runs in the pane before the page has its answer, and ends with the next push: its session starts too.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_sign_in.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds, press_box, press_line, record, sent  # the panel as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a rest
from tests.e2e.sessions_menu_page import choose, press, row, to_list         # a row's menu
from tests.e2e.test_account_menu import TAB_WORD                             # the name in the Session tab's place
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
UNREADY = ("whole", "tests.fakes.clis.unready_accounts", "tests.fakes.clis.second_login")  # Antigravity is signed out
SHOP, OTHER, AGY = "0000000a", "0000000d", "agy/0000000f"                    # rows: two of Claude Code's, Antigravity's
KIND = "window.__ade.state().terminal.kind"                                  # what the pane runs
SIGNED_IN = """import('./js/store.js').then(({ getState, setState }) => { const was = getState();
  setState({ ...was, sources: was.sources.map(({ lacks, ...one }) => (one.id === 'agy' ? one : { ...one, ...(lacks && { lacks }) })) });
  return 1; })"""                                                            # as a push after a login that worked
SAID = "document.querySelector('#keymenu').innerText"                        # the message line
ASKED = ("start", "account-login")                                           # what may go out here
BY_HAND = """(() => { const { setTimeout: set, clearTimeout: clear, fetch: ask } = window;
  const late = window.__late = new Map(); let last = 0;
  window.setTimeout = (f, ms, ...rest) => { if (ms !== 15000) return set.call(window, f, ms, ...rest);
    last -= 1; late.set(last, f); return last; };
  window.clearTimeout = (id) => { if (!late.delete(id)) clear.call(window, id); };
  window.fetch = async (at, what) => { const body = String(what && what.body);
    if (body.startsWith('{"name":"start",')) return Response.json({ ok: false, error: 'kept by the test' });
    const answer = await ask.call(window, at, what);
    if (body.includes('account-login')) await new Promise((go) => set.call(window, go, 700));
    return answer; }; return 1; })()"""                                      # the 15 s a start waits, ended by hand;
                                                                             # a login's answer after its push; a start
                                                                             # goes no further: the pane stays free
ENDS = """(async () => { const { signInFirst, render } = await import('./js/start_later.js');
  await signInFirst({ folder: '/home/user/shop', source: 'agy' });
  const { getState } = await import('./js/store.js'), now = getState(), { kind } = now.terminal;
  render({ ...now, terminal: { ...now.terminal, kind: null } }); return kind; })()"""  # what ran as the answer came
TIME_UP = """(() => { const all = [...window.__late.values()]; window.__late.clear(); all.forEach((f) => f());
  return all.length; })()"""                                                 # those 15 s are over: how many waited


PROMPT = "document.querySelector('#panel .first-prompt').value"              # the first prompt as it stands


async def left(person) -> str:
    """The prompt whose session never ran stands in New session again: read, then emptied, for a panel as it comes."""
    await to_list(person.page); await person.key("n"); await until(person.page, f"!!{NEW}", 5.0)
    text = await person.page.eval(PROMPT); await person.page.eval(f"({PROMPT} = '', 1)")
    await person.key("Escape"); await until(person.page, "document.getElementById('panel').hidden", 5.0)
    return text


async def login(person) -> list:
    """New session on Antigravity with a prompt, ↵: what was sent once the login runs in the pane."""
    page = person.page                                                       # page 1
    await to_list(page); await person.key("n"); await until(page, f"!!{NEW}", 5.0)
    if (await holds(page, "p.open === 'with' || p.lines.length > 2"))["open"] != "with":          # answered; folded: the folder was used
        await press_line(person, "with")
    await press_box(person, "account", "=agy"); await holds(page, "p.go === '↵ sign in'")
    await person.type("tidy the tools"); await person.key("Enter")
    await until(page, f"{KIND} === 'login'", 10.0)
    return await sent(page, *ASKED)


async def ended(person) -> None:
    """The login answered: it ends."""
    await until(person.page, "document.activeElement.classList.contains('xterm-helper-textarea')", 5.0)
    await person.key("Enter"); await until(person.page, f"{KIND} !== 'login'", 10.0)


async def checks(person, _app) -> dict:
    """S1 to S6."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await record(page)
    await to_list(page); await person.key("n"); seen["boxes"] = (await holds(page, "p.open === 'with'"))["boxes"]
    await press_box(person, "account", "=agy"); seen["out"] = await holds(page, "p.go === '↵ sign in' && !p.resume")  # S1
    await person.shot("sign-in-01"); await person.key("Escape")
    seen["login"] = [await login(person), await page.eval("document.getElementById('panel').hidden")]  # S2
    seen["tab"] = await page.eval(TAB_WORD)                                     # whose login it is
    await person.shot("sign-in-02-login")
    await ended(person); seen["still out"] = await sent(page, *ASKED, wait=1.0)  # S3
    await page.eval(f"document.querySelector({json.dumps(row(AGY))}).scrollIntoView({{block: 'center'}})")  # S6
    await press(person, row(AGY)); await choose(person, "New session in tools")
    seen["row"] = [await holds(page, "p.go === '↵ sign in'"), await sent(page, *ASKED)]; await person.key("Escape")
    await command(page, "select", {"session": OTHER})                         # they went on with something else
    await until(page, f"window.__ade.state().view.selected === {json.dumps(OTHER)}", 5.0)
    await page.eval(SIGNED_IN); seen["went on"] = await sent(page, *ASKED, wait=1.0)  # S4
    seen["left"] = await left(person); await sent(page, *ASKED)              # nobody sent it yet
    seen["again"] = await login(person); await ended(person)                 # S5
    seen["said"] = await until(page, f"({SAID}.match(/starting a session in [^…]*…/) || [''])[0]", 5.0)
    seen["started"] = await sent(page, *ASKED, wait=1.5)
    return seen                                                              # for the assertions


def test_a_session_on_an_account_nobody_is_signed_in_on(tmp_path, request):
    """S1 to S6, one run."""
    seen = run_pair(tmp_path, request, UNREADY, checks)                      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    out = seen["out"]
    # Catches: a start offered where none can run, words of its CLI's models with nobody to ask them for.
    assert out["lines"] == ["in: ~/shop", "with: Antigravity"], out
    assert "Antigravitysigned out" in seen["boxes"][0][1], seen["boxes"]
    assert out["said"] == "Antigravity is not signed in: its own login opens first, then the session starts", out
    assert out["anyway"] is True and out["resume"] == "", out
    assert seen["tab"].lower() == "antigravity login", seen["tab"]           # catches: another CLI's login named Claude Code's
    asked = [["account-login", {"source": "agy"}]]                           # its login, nothing else
    # Catches: a session started that answers «not signed in», the login of another account, the panel left over it.
    assert seen["login"] == [asked, True] and seen["again"] == asked, seen["login"]
    # Catches: a start after a login that was left; a prompt lost with the panel; a start on another account, or twice.
    assert seen["still out"] == [] and seen["left"] == "tidy the tools", seen["left"]
    assert seen["started"] == [["start", {"folder": "/home/user/guide", "prompt": "tidy the tools", "model": "auto",
                                          "effort": "auto", "source": "agy"}]], seen["started"]
    assert seen["said"] == "starting a session in guide…", seen["said"]
    # Catches: a session that starts under the person's hands, once they went on with something else.
    assert seen["went on"] == [], seen["went on"]
    # Catches: a row's start that fails for nobody signed in; one that opens on another folder.
    panel, went = seen["row"]
    assert panel["folder"] == "~/tools" and panel["lines"] == ["in: ~/tools", "with: Antigravity"] and went == [], seen["row"]


async def twice(person, _app) -> dict:
    """S7, S8."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await page.eval(BY_HAND); await record(page)
    await login(person); await ended(person)                                 # left with nobody signed in
    seen["waits"] = await until(page, "window.__late.size", 5.0)             # its start: 15 s more
    await left(person); await sent(page, *ASKED)                             # the first one's prompt out of the way
    seen["again"] = await login(person); await settle(1.0)                   # the second one is open, and answered
    seen["old"] = await page.eval(TIME_UP)                                   # the first one's 15 s end meanwhile
    await ended(person); seen["started"] = await sent(page, *ASKED, wait=1.5)  # signed in
    seen["at once"] = [await page.eval(ENDS), [one[0] for one in await sent(page, *ASKED)]]
    return seen                                                              # for the assertions


def test_a_second_login_that_takes_long_has_its_session_too(tmp_path, request):
    """S7 and S8, one run."""
    seen = run_pair(tmp_path, request, UNREADY, twice)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["waits"] == 1 and seen["again"] == [["account-login", {"source": "agy"}]], seen
    # Catches: the time of a start that was dropped ending the one after it.
    assert seen["old"] == 0 and [one[0] for one in seen["started"]] == ["start"], seen
    # Catches: a login followed only from the push after its answer, its start lost with no other push while it runs.
    assert seen["at once"] == ["login", ["account-login", "start"]], seen["at once"]
