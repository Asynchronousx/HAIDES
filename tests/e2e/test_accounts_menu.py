"""The person icon with several accounts (`js/accounts_menu`), in headless Chrome on the fake app: the list of them,
each one's own view, what each is without, an account taken out. No CLI runs: made-up accounts answer. With one
account: `test_account_menu.py`; one more: `test_account_form.py`.

L1. (`unready_accounts`) The icon has no dot: nobody waits for a sign-in. A press opens the list 6 px under it, their
    right edges on one line: each CLI with its accounts, what one is without («signed out», «not on this computer»,
    «cannot be used») at the right, the two that nothing starts on dim; none lit; a rule, «Add a CLI…», and the line that
    says what a press does. Each account that can say who is signed in is asked, once.
L2. A press on the dots opens that account's own view: the way back with its name, how it is signed in, what can be done,
    `forget` on all but the first. Its CLI is not asked again. One signed out, one not found on the computer and
    one that no start can use say so and are asked nothing they cannot answer. The way back leads to the list.
L3. By the keys: ↓ goes from line to line, → along one, and on its dots → opens the account with its first line to press
    lit; ← and Esc go back with those dots lit, Esc then closes, the keys back in the session; the key menu says which Esc it is; a letter goes nowhere.
L4. The address is in the page only once it is asked for, and not after the way back. Until an account's first answer
    the view says that it is reading, and only `rename` and the way back can be pressed.
L5. `forget` asks for a second press and says what stays; Esc, or five seconds, forget the first. The
    second takes the account out, its rows with it, and the list is drawn without it; so it is with the account the
    list is narrowed to, its session in front: every session shows again, and the pane has none. A refusal is said in
    the view, which stays as it was.
L6. The dot stands on the icon while a session waits for a sign-in, and a reader is told.
L7. (`two_accounts`) Two accounts of one CLI: their names alone, no sign and no place for one. An open list follows the
    accounts. One of them forgotten, the view of the only one left stands in the list's place, and the CLIs' icon is
    gone.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_accounts_menu.py [--shots DIR]
"""
import asyncio                                                               # five seconds
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from ade.model.session import WAITING_INPUT, WAITING_SIGN_IN                  # what a row waits for, as pushed
from tests.e2e.accounts_page import (BOX, DOT, PLACE, RECORD, SENT, holds, line, opened, own_view, shut)  # the box
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # one command; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
UNREADY, FIVE = "tests.fakes.clis.unready_accounts", "tests.fakes.clis.five_accounts"  # the scenes
TWO = "tests.fakes.clis.two_accounts"
GUIDE = "0000000d"                                                           # a row that attaches
REST = "note each session keeps its own account"                             # the list's last line
LIST = ["cli Claude Code | add", "row personal | …", "row work | …", "row Codex | add | …", "row OpenCode | add | …",
        "row Antigravity | signed out | …", "row your-cli | not on this computer | …",
        "row old-cli | cannot be used | …", "rule", "row Add a CLI…", REST]  # with one of each
ACTS = ["line make it the default", "line rename", "line sign in as someone else", "line sign out", "line forget"]   # what can be done about one that is added
LEAVES = "A press on any session leaves it."                                 # the login's way out
STAYS = "Its sessions leave the list. Its folder, its login and its conversations stay on this computer."
ADDRESS = "made-up@example.invalid"                                          # who `work` is signed in as


async def the_list(person, _app) -> dict:
    """The list as it opens; each account's own view, and what is asked for it."""
    page, seen = person.page, {}                                             # the page; per step
    await page.eval(RECORD)                                                  # every command's name from now on
    await unfolded(person, GUIDE)                                            # the manager, a session in front
    seen["dot"] = await page.eval(DOT)                                       # nobody waits
    seen["list"] = await opened(person, "row old-cli")                      # with the one that nothing pushed says
    await person.shot("accounts-list")
    seen["asked"] = await page.eval(SENT)                                    # since the page was there
    for name, then in (("personal", "head signed in"), ("Codex", "head unknown"), ("Antigravity", "line sign in"),
                       ("your-cli", "note"), ("old-cli", "note")):           # one of each kind
        own = await own_view(person, name, then)                               # its view
        seen[name] = [own["lines"], await page.eval(SENT), own["name"], own["role"]]
        await person.shot(f"accounts-{name}")
        seen["back"] = (await line(person, own["lines"][0][5:], "row personal"))["lines"]  # its first line
    await person.key("Escape"); await shut(page)                             # closed
    return seen                                                              # for the assertions


def test_the_list_says_what_each_account_is_without_and_each_has_its_own_view(tmp_path, request):
    """L1 and L2, one run."""
    seen = run_pair(tmp_path, request, ("whole", UNREADY), the_list)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    box = seen["list"]                                                       # as it opened
    # Catches: a dot for an account that is signed out with nobody waiting; an account left out, or said wrongly.
    assert seen["dot"] == [False, ""] and box["lines"] == LIST, (seen["dot"], box["lines"])
    # Catches: a sign missing or a place not kept, a line drawn as chosen or lit at the opening, a usable one dim.
    assert box["signs"] == ["line", None, None, "line", "line", "line", "Y", None, None] and box["chosen"] == 0, box
    assert box["dim"] == ["your-cli | not on this computer | …", "old-cli | cannot be used | …"], box["dim"]
    assert box["lit"] == box["accents"] == box["ticked"][1:] == [], box                           # nothing chosen, nothing in the accent
    # Catches: a box elsewhere than under its icon, or that does not take the keys.
    assert box["box"][2] == box["icon"][2] and box["box"][1] == box["icon"][3] + 6 and box["focus"], box
    assert (box["role"], box["name"]) == ("menu", "Accounts"), box
    # Catches: an account not asked as the box opens, asked twice, or one whose program is not here.
    asks = [args.get("source", "") for name, args in seen["asked"] if name == "account"]
    assert sorted(asks) == ["", "agy", "claude@work", "codex", "opencode"], seen["asked"]
    own, asked = lambda name: seen[name][0], lambda name: seen[name][1]      # a view's lines; what was asked for it
    forget = "line forget"                                     # on every one but the first
    # Catches: an own view without its way back, with an act that is not its own, or the first account to be forgotten.
    rest = "note Each session keeps its own account."
    assert own("personal") == ["line personal", "head signed in | claude.ai", "rule",
                               *ACTS[:4], rest], own("personal")
    assert own("Codex") == ["line Codex", "head unknown", "rule", *ACTS, rest], own("Codex")
    assert own("Antigravity") == ["line Antigravity", ACTS[0], "line rename", "line sign in", forget,
                                  f"note Sign in opens Antigravity's own login in the pane. {LEAVES}"], own("Antigravity")
    assert own("your-cli") == ["line your-cli", "line rename", forget, "note your-cli was not found on this computer."]
    assert own("old-cli")[:3] == ["line old-cli", "line rename", forget] and "old-cli" in own("old-cli")[3], own("old-cli")
    # Catches: an account asked again for its own view, in one opening of the box.
    assert [asked(name) for name in ("personal", "Codex", "Antigravity", "your-cli", "old-cli")] == [[]] * 5, seen
    # Catches: a view that a reader is not told of by its name; a way back that leads elsewhere.
    assert seen["Codex"][2:] == ["Codex", "menu"] and seen["back"] == LIST, seen["Codex"]


async def by_keys(person, _app) -> dict:
    """The list and an account's view walked by the keys alone, from a session that has them."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE)                                            # a session in front
    await page.eval("(window.__ade.focus(), 1)"); await until(page, f"{PLACE} === 'terminal'")  # with the keys
    screen = await page.eval("window.__ade.screen()")                        # before any letter
    seen["list"] = await opened(person, "row Codex")                         # nothing lit
    for key in ("ArrowDown",) * 4:                                           # the CLI's line, two accounts, Codex
        await person.key(key)
    seen["third"] = await page.eval(BOX)                                     # lit
    await person.key("ArrowRight"); seen["along"] = [(await page.eval(BOX))["lit"]]  # its `add`
    await person.key("ArrowRight"); seen["along"].append((await page.eval(BOX))["lit"])  # its dots
    await person.key("ArrowRight"); await holds(page, "head unknown"); await settle()
    seen["own"] = await page.eval(BOX)                                       # its first line to press lit
    await person.type("xq"); await settle()                                  # the close's key, the list's
    seen["typed"] = [await page.eval("window.__ade.screen()") == screen, (await page.eval(BOX))["lines"][0]]
    await person.key("ArrowLeft"); seen["left"] = await holds(page, "row Codex")  # back, the line lit
    await person.key("Enter"); await holds(page, "head unknown")             # and in again
    await person.key("Escape"); seen["esc"] = await holds(page, "row Codex")  # back
    for _ in range(4): await person.key("ArrowLeft")
    await settle(); seen["stays"] = (await page.eval(BOX))["lit"]  # to its name; the first view stays
    await person.key("Escape"); seen["shut"] = [await shut(page), await page.eval(PLACE)]  # closed, the keys back
    return seen                                                              # for the assertions


def test_the_keys_walk_the_list_and_each_view_and_come_back(tmp_path, request):
    """L3, one run."""
    seen = run_pair(tmp_path, request, ("whole", FIVE), by_keys)             # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line lit at the opening, a walk that starts elsewhere, a lit line that is not raised or not named.
    assert seen["list"]["lit"] == [] and seen["third"]["lit"] == ["Codex"] and seen["third"]["raised"] == [
        "Codex | add | …"] and seen["along"] == [["add"], ["dots"]], seen
    assert seen["third"]["pointed"] == "Codex: a new session with Codex" and seen["third"]["keys"].startswith("esc close"), seen["third"]
    # Catches: → that does nothing, the way back lit first, or the key menu telling the wrong Esc.
    assert seen["own"]["lit"] == ["make it the default"] and seen["own"]["keys"].startswith("esc back"), seen["own"]
    # Catches: a letter that reaches the session or a page action from here.
    assert seen["typed"] == [True, "line Codex"], seen["typed"]
    # Catches: a way back that forgets where it came from, or ← that closes the box.
    assert seen["left"]["lit"] == seen["esc"]["lit"] == ["dots"] and seen["stays"] == ["Codex"], seen
    # Catches: Esc that leaves the box open, or the keys lost.
    assert seen["shut"] == [True, "terminal"], seen["shut"]


HAS = f"(document.documentElement.outerHTML + JSON.stringify(window.__ade.state())).includes({json.dumps(ADDRESS)})"
HOLD = """(() => { window.__held = []; const f = window.fetch;
  window.fetch = (url, opts) => { const b = JSON.parse((opts && opts.body) || 'null');
    if (!b || b.name !== 'account') return f(url, opts);
    return f(url, opts).then((r) => new Promise((done) => window.__held.push(() => done(r)))); }; return 1; })()"""  # held
LET = "(window.__held.splice(0).forEach((d) => d()), 1)"                     # every held answer, given


async def the_address(person, _app) -> dict:
    """The first answer of an account awaited; its address asked for, left, and the view opened again."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await page.eval(HOLD)                     # the manager; its answers held
    await opened(person, "row Codex")
    for key in ("ArrowDown",) * 3 + ("ArrowRight",): await person.key(key)   # the dots of «work»
    await person.key("Enter"); await holds(page, "loading")                  # nothing known yet
    await settle(0.5); seen["waits"] = await page.eval(BOX)                  # past its 300 ms
    await until(page, "window.__held.length > 1"); await page.eval(LET)    # answered
    seen["came"] = await holds(page, "head signed in"); seen["has"] = [await page.eval(HAS)]  # not in the page yet
    seen["shown"] = await line(person, "show the address", "address"); seen["has"].append(await page.eval(HAS))
    await person.key("Escape"); await holds(page, "row work"); seen["has"].append(await page.eval(HAS))  # gone with it
    await own_view(person, "work", "line show the address"); seen["has"].append(await page.eval(HAS))  # the last answer
    return seen                                                              # for the assertions


def test_an_address_is_in_the_page_only_once_asked_and_an_answer_is_awaited_in_place(tmp_path, request):
    """L4, one run."""
    seen = run_pair(tmp_path, request, ("whole", FIVE), the_address)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an account taken for unknown or signed in before it answered, or a line that moves under the pointer.
    assert seen["waits"]["lines"] == ["line work", "loading Loading…", "rule", *ACTS[:2],
                                      "note New session then starts with it, in every folder."], seen["waits"]
    assert seen["waits"]["lit"] == ["make it the default"], seen["waits"]    # two things that no answer changes
    assert seen["came"]["lit"] == ["make it the default"], seen["came"]                   # and it stays lit
    # Catches: the address in the page or the state before it is asked, or kept once the view was left.
    assert seen["has"] == [False, True, False, False] and f"address {ADDRESS}" in seen["shown"]["lines"], seen


REFUSED = "made-up has sessions that would end with it"                      # what the page is answered below
REFUSE = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  const b = JSON.parse((opts && opts.body) || 'null'); if (!b || b.name !== 'account-forget') return f(url, opts);
  return Promise.resolve(new Response(JSON.stringify({ok: false, error: %s}))); }; return 1; })()""" % json.dumps(REFUSED)


LEFT = """((v, s) => [v.selected, v.hidden_sources.length, document.querySelectorAll('#sessions .row').length > 9,
  (s.terminal.card || {}).kind])(window.__ade.state().view, window.__ade.state())"""  # in front; narrowed; the rows; the pane


async def forgotten(person, _app) -> dict:
    """An account taken out by two presses, and one that is refused."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await page.eval(RECORD)                   # every command from now on
    sources = "window.__ade.state().sources.map((s) => s.id)"                # as pushed
    ours = await page.eval("window.__ade.state().rows.find((r) => r.source === 'agy').key")  # one of its sessions
    await command(page, "select", {"session": ours, "now": True}); await command(page, "filter-source", {"source": "agy"})
    await until(page, "document.querySelectorAll('#sessions .row').length === 3 && window.__ade.state().view.selected")
    await opened(person, "row Antigravity"); await own_view(person, "Antigravity", "head unknown")
    seen["armed"] = await line(person, "forget", "line again to forget")  # the first press
    await person.shot("accounts-forget")
    await person.key("Escape"); await holds(page, "row Codex")               # left: forgotten
    await own_view(person, "Antigravity", "line forget")           # as before
    await line(person, "forget", "line again to forget"); await asyncio.sleep(5.3)  # five seconds
    seen["late"] = (await page.eval(BOX))["lines"]; seen["sent"] = await page.eval(SENT)  # nothing went
    await line(person, "forget", "line again to forget")       # once more
    await line(person, "again to forget", "row Codex")                       # and the second press
    seen["gone"] = [(await page.eval(BOX))["lines"], await until(page, f"!{sources}.includes('agy') && {sources}"),
                    await page.eval("document.querySelectorAll('#sessions .row[data-key^=\"agy/\"]').length")]
    seen["forgot"] = [one for one in await page.eval(SENT) if one[0] == "account-forget"]
    seen["left"] = await until(page, f"((v) => !v[0] && v)({LEFT})", 5.0)  # the list, the pane
    await page.eval(REFUSE); await own_view(person, "Codex", "line forget")  # its sessions are at work
    await line(person, "forget", "line again to forget")       # asked twice
    seen["busy"] = await line(person, "again to forget", "said"); await person.shot("accounts-forget-refused")
    return seen                                                              # for the assertions


def test_an_account_is_forgotten_by_two_presses_and_a_refusal_is_said_in_its_view(tmp_path, request):
    """L5, one run."""
    seen = run_pair(tmp_path, request, ("whole", FIVE), forgotten)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    armed = seen["armed"]["lines"]                                           # after the first press
    # Catches: one press that forgets, or a second that nobody is told of; what stays not said where it is asked.
    assert "line again to forget · esc cancel" in armed and f"note {STAYS}" in armed, armed
    assert "line forget" in seen["late"], seen["late"]         # left alone: as it was
    told = [name for name, _ in seen["sent"] if name != "accounts"]          # the row of signs asks for the accounts too
    assert set(told) == {"account"}, seen["sent"]                      # nothing forgotten
    # Catches: the account still listed, its rows left behind, or forgotten twice.
    lines, sources, rows = seen["gone"]                                      # the list; the pushed accounts; its rows
    assert not any("Antigravity" in one for one in lines) and lines[-1] == REST, lines
    assert sources == ["", "claude@work", "codex", "opencode", "your-cli"] and rows == 0, seen["gone"]
    assert seen["forgot"] == [["account-forget", {"source": "agy"}]], seen["forgot"]
    # Catches: a list left empty by an account that is gone, or a pane that still shows its session.
    assert seen["left"] == [None, 0, True, "none"], seen["left"]
    # Catches: a refusal that closes the box or is not said, or that leaves the line armed.
    busy = seen["busy"]["lines"]                                             # the refusal, the view as it was
    assert busy[-1] == f"said {REFUSED}" and "line forget" in busy, busy


WAITS = """(async () => { const { getState, setState } = await import('./js/store.js'), real = getState(), seen = [];
  const drawn = () => %s, one = real.rows.find((r) => r.source === 'agy');
  for (const waits of %s) {
    const row = {...one, waiting_for: waits, orange: true};
    setState({...real, rows: real.rows.map((r) => (r === one ? row : r))}); seen.push(drawn()); }
  setState(real); seen.push(drawn()); return seen; })()""" % (DOT, json.dumps([WAITING_SIGN_IN, WAITING_INPUT]))  # each wait


async def the_dot(person, _app) -> list:
    """The icon while a session waits for a sign-in, for an answer, and for nothing."""
    await unfolded(person, GUIDE)                                            # the manager
    return await person.page.eval(WAITS)                                     # three pushes


def test_the_dot_stands_only_while_a_session_waits_for_a_sign_in(tmp_path, request):
    """L6, one run."""
    seen = run_pair(tmp_path, request, ("whole", FIVE), the_dot)             # one run
    # Catches: no dot for a session that nothing but a login helps, one for any other wait, or a dot said by no word.
    assert seen == [[True, "a session needs a sign-in"], [False, ""], [False, ""]], seen


FOLLOWS = """(async () => { const { getState, setState } = await import('./js/store.js'), real = getState();
  const first = () => document.querySelectorAll('#tb-menu .tb-menu-row').length;
  setState({...real, sources: real.sources.slice(0, 1)}); const one = first(); setState(real); return [one, first()]; })()"""


async def two(person, _app) -> dict:
    """Two accounts of one CLI, then one."""
    await unfolded(person)                                                   # the manager
    seen = {"list": await opened(person, "row work")}                       # by their names
    seen["follows"] = await person.page.eval(FOLLOWS)                        # one gone, and there again
    seen["own"] = await own_view(person, "work", "head signed in")               # and in its own view
    await line(person, "forget", "line again to forget"); await line(person, "again to forget", "row Add")
    seen["left"] = await until(person.page, f"((b) => b && b.lines.some((l) => l.startsWith('head signed in')) && b)({BOX})")
    seen["icon"] = await person.page.eval("document.querySelector('.tb-account').getClientRects().length > 0")  # with one account too
    await person.key("Escape"); seen["shut"] = await shut(person.page)       # its first view: closed at once
    return seen                                                              # for the assertions


def test_two_accounts_of_one_cli_are_told_by_their_names(tmp_path, request):
    """L7, one run."""
    seen = run_pair(tmp_path, request, (TWO,), two)                          # one run
    # Catches: two accounts of the only CLI that are not under its name.
    assert seen["list"]["lines"][:3] == ["cli Claude Code | add", "row personal | …", "row work | …"], seen
    assert seen["own"]["lines"][0] == "line work" and seen["own"]["signs"] == [None], seen["own"]
    # Catches: an open list that keeps an account forgotten elsewhere, or that misses one added.
    assert seen["follows"] == [1, 4], seen["follows"]
    # Catches: a list of one, a way back to nothing, or the only account asked to be forgotten.
    left = seen["left"]["lines"]                                             # the only account's own view
    assert not any(one.startswith("line claude") or "Forget" in one for one in left), left
    assert left[-2] == "row Add a CLI…" and "line add another account" in left and seen["icon"] and seen["shut"], seen
