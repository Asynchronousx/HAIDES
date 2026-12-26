"""The account in the window's top bar, in headless Chrome on the fake app: a person icon, its menu, the switch through
Claude Code's own login. No `claude` runs: the fake answers `auth status` as the scene scripts it (the same account at
every read), and the login's line runs a stand-in in the pane's pty. With several accounts: `test_accounts_menu.py`; the
form behind the menu's last line: `test_account_form.py`.

A1. (scene `whole`, a stand-in host window with every call) In the manager, folded, the session alone and fullscreen
    the icon is the bar's last control, the ordinary 8 px step after the control at its left, its right edge where
    the bar's room for the desktop's controls starts (12 px from the window's edge in fullscreen); its drawing is
    16 px, as every control's of the bar; it is drawn, inside the window and topmost at its middle, never lit at rest.
    (The notice's line beside it: `test_topbar_notice.py`, which reads every control of the bar.)
A2. (scenes `whole`, `account`) Signed in: no dot; a press opens the menu under the icon (its right edge on the icon's,
    6 px under it, 320 px wide, fixed, over the rest, no shadow, the ground and the line) and lights the icon; the menu
    holds the method in strong and «signed in» dim, «show the address» dim, a rule, `switch account`, the note dim, a
    rule, «Add a CLI or an account…».
    The page's text, attributes and pushed state hold no address before the press on «show the address», hold it
    after, and not again after a close and a new opening; no login file, token or config variable anywhere.
A3. (scenes `whole`, `no_login`) Signed out: the orange dot with a 2 px ring of the ground at the icon's top right;
    the menu: «Not signed in» orange, a rule, `sign in`, the short note, the same last line. With no session listed
    (scene `empty`) the note names none to press.
A4. (scenes `shell`, `account_switch`) Two presses reach the login: the icon, `sign in`; the menu closes, the pane
    runs the login, the tab says «Claude Code login», the note over it how to leave it, the keys are in the terminal;
    once it ends (ctrl+d into the stand-in) the account is read once more and only once, the dot goes, and the menu
    says the new account.
A5. (scene `account`) A refused login is said in the menu in the problem colour and the menu stays; a second press
    while the first is unanswered sends nothing.
A6. (scene `account`) A second press on the icon, Esc, a press outside (which does nothing else), the window's blur, a
    resize and a change of zoom each close it, the focus back where it was; while it is open a typed letter reaches no
    session and opens no panel; nothing is lit at opening, ↑ and ↓ stop at the ends, ↓ ↓ ↓ ↓ ↵ presses `switch account`.
    The pointer lights the line it moves on and a key the next one: one line at most is raised, whichever moved last.
A7. (scenes `account`, `account_log`) At a start the page reads the account once (the fake's log); the first frame is
    drawn while that answer is held back, the icon then without a dot.
A8. (scene `whole`) Settings has a line for the one account there is (`test_settings_accounts.py`), and no address.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_account_menu.py [--shots DIR]
"""
import asyncio                                                               # pauses, the app's lines
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.look_a_page import guide_in_list                              # the manager, the guide attached
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.peek_page import attach_guide                                 # the guide's terminal
from tests.e2e.sign_sizes import BAR                                         # how large a sign is, by its place
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import alone, folded, leave, manager, settled, with_host  # the layouts; the stand-in
from tests.fakes.scenes.account import MADE_UP                               # the signed-in scene's address
from tests.fakes.scenes.account_log import TOLD                              # the fake's line for one read
from tests.fakes.scenes.account_switch import AFTER                          # the account the login signs in

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPENS = " opens Claude Code's own login in the pane."                         # what either act does
NOTE_OUT = f"Sign in{OPENS} A press on any session leaves it."               # not signed in, verbatim
TAKES = ("It takes the place of this sign-in. To keep both, add an account. Sessions already running may keep the old account "
         "until you reopen them.")                                             # `sign in as someone else`
NOTE_IN = "Each session keeps its own account."                              # signed in, with no act lit
ADD = [["rule"], ["line", "Add a CLI…", "text", "400"]]                      # the acts' end, however the account stands
MORE = ["line", "add another account", "text", "400"]                        # one account alone: its first act
IN = [["head", [["signed in", "text", "400"], ["claude.ai", "dim", "400"]]], ["line", "show the address", "dim", "400"],
      ["rule"], MORE, *(["line", words, "text", "400"] for words in ("rename", "sign in as someone else", "sign out")),
      *ADD, ["note", NOTE_IN, "dim", "400"]]  # signed in
OUT = [["head", [["Not signed in", "orange", "700"]]], ["rule"], MORE,
       ["line", "rename", "text", "400"], ["line", "sign in", "text", "400"],
       *ADD, ["note", NOTE_OUT, "dim", "400"]]                               # not signed in
ROLE = """const role = (c) => { for (const n of ['text', 'dim', 'orange', 'yellow', 'ground', 'line', 'raised', 'accent']) {
  const d = document.createElement('div'); d.style.color = `var(--${n})`; document.body.append(d);
  const v = getComputedStyle(d).color; d.remove(); if (v === c) return n; } return c; };
const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };"""
ICON = f"""(() => {{ {ROLE}
  const c = document.querySelector('#topbar .tb-account'); if (!c) return null;
  const d = c.querySelector('.tb-dot'), shown = !!d && d.getClientRects().length > 0;
  const k = shown ? getComputedStyle(d.querySelector('circle')) : null;
  return {{state: c.dataset.state || null, on: c.classList.contains('on'), label: c.getAttribute('aria-label'),
    title: c.title, icon: c.querySelector('svg.icon').dataset.icon, colour: role(getComputedStyle(c).color),
    box: box(c), drawing: box(c.querySelector('svg.icon')),
    dot: shown ? {{box: box(d), fill: role(k.fill), ring: role(k.stroke), width: k.strokeWidth}} : null}}; }})()"""
MENU = f"""(() => {{ {ROLE}
  const m = document.getElementById('tb-menu'); if (!m || m.hidden) return null;
  const c = getComputedStyle(m), kind = (e) => e.className.split(' ').find((k) => k.startsWith('tb-menu-')).slice(8);
  const one = (e) => {{ const s = getComputedStyle(e); return [e.textContent, role(s.color), s.fontWeight]; }};
  const items = [...m.children].flatMap((e) => (e.matches('.tb-menu-foot') ? [...e.children] : [e])).filter((e) => e.getClientRects().length).map((e) => kind(e) === 'rule' ? ['rule']
    : kind(e) === 'head' ? ['head', [...e.children].map(one)] : [kind(e), ...one(e)]);
  return {{items, lit: [...m.querySelectorAll('.lit')].map((e) => [e.textContent, role(getComputedStyle(e.closest('.tb-menu-line')).backgroundColor)]),
    box: box(m), position: c.position, z: c.zIndex, shadow: c.boxShadow, ground: role(c.backgroundColor),
    border: c.borderTopWidth + ' ' + role(c.borderTopColor), focus: m.contains(document.activeElement),
    corner: c.borderTopLeftRadius === getComputedStyle(document.documentElement).getPropertyValue('--radius').trim()}};
}})()"""
RAISED = f"""(() => {{ {ROLE} return [...document.querySelectorAll('#tb-menu .tb-menu-line')].filter((e) =>
  role(getComputedStyle(e).backgroundColor) === 'raised').map((e) => e.textContent); }})()"""  # raised, by whatever rule
HAS = """(w => document.documentElement.outerHTML.includes(w) || JSON.stringify(window.__ade.state()).includes(w))"""
LEAK = """(() => { const text = document.documentElement.outerHTML + JSON.stringify(window.__ade.state());
  return ['.credentials', 'credentials.json', 'accessToken', 'refreshToken', 'CLAUDE_CONFIG_DIR'].filter((w) => text.includes(w)); })()"""
RECORD = """(() => { if (window.__sent_names) return 1; window.__sent_names = []; const f = window.fetch;
  window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null');
    if (b && b.name) window.__sent_names.push(b.name); } catch (e) {} return f(url, opts); }; return 1; })()"""
READS = "window.__sent_names.filter((n) => n === 'account').length"          # how many reads the page sent
LOGINS = "window.__sent_names.filter((n) => n === 'account-login').length"   # how many logins it asked
LOGIN = "(t => t.kind === 'login' && t.alive)(window.__ade.state().terminal)"  # the login runs in the pane
TAB_WORD = "(e => e ? e.textContent : null)(document.querySelector('#tab-row .tab-session .tab-text'))"  # its name
PANE_NOTE = "(e => e && e.getClientRects().length ? e.textContent : null)(document.querySelector('.term-note'))"  # over it
IN_TERM = "!!(document.activeElement && document.activeElement.closest('#term'))"  # the keys go to the terminal
PANEL = "!document.getElementById('panel').hidden"                           # a panel open in the centre
PAD = "parseFloat(getComputedStyle(document.getElementById('topbar')).paddingRight)"  # the room at its right
SPOT = """((sel, text) => { const e = [...document.querySelectorAll(sel)].find((x) => x.getClientRects().length
  && (text === null || x.textContent === text)); if (!e) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # the middle of a shown element


async def press(person, selector: str, text: "str | None" = None) -> None:
    """A real press and release at the middle of the first shown element `selector` (whose text is `text`)."""
    at = await until(person.page, f"{SPOT}({json.dumps(selector)}, {json.dumps(text)})", 10.0)  # drawn
    await (await person.front()).mouse(at[0], at[1])                         # pressed and released


async def opened(person, head: str) -> dict:
    """A real press on the icon; the menu once its head's first words are `head`."""
    await press(person, "#topbar .tb-account")                               # the icon
    return await until(person.page, f"(m => m && m.items[0][1][0][0] === {json.dumps(head)} && m)({MENU})", 10.0)


async def press_line(person, words: str) -> None:
    """A real press on the menu's line `words`."""
    await press(person, "#tb-menu .tb-menu-line", words)                     # by its words


async def closed(page) -> bool:
    """The menu gone and the icon no longer lit."""
    return await until(page, f"{MENU} === null && !document.querySelector('#topbar .tb-account').classList.contains('on')")


async def places(person, _app) -> dict:
    """The bar in the manager, folded, the session alone and fullscreen, with the stand-in of every call."""
    page, seen = person.page, {}                                             # the page; per layout
    await with_host(page, "all")                                             # the host offers the toggle too
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide's terminal
    for name, reach in (("manager", manager), ("folded", folded), ("alone", alone)):  # each layout
        seen[name] = {**await reach(page), "icon": await page.eval(ICON), "pad": await page.eval(PAD)}  # drawn, read
        await leave(person)                                                  # no panel, no file
    await manager(page)                                                      # back
    await page.eval("window.__host.say({frame: 'own', fullscreen: true})")   # the window fills the screen
    seen["full"] = {**await settled(page, "b.fullscreen"), "icon": await page.eval(ICON), "pad": await page.eval(PAD)}
    await person.shot("account-icon-fullscreen")
    return seen                                                              # for the assertions


def test_the_icon_is_the_last_control_of_the_bar_in_every_layout(tmp_path, request):
    """A1, one run."""
    seen = run_pair(tmp_path, request, ("whole",), places)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name in ("manager", "folded", "alone", "full"):                      # each layout
        b, icon = seen[name], seen[name]["icon"]                             # the bar; the icon
        labels = [c["label"] for c in b["controls"]]                         # the right group, in order
        # Catches: the icon missing in a layout, or anywhere but last.
        assert labels[-1:] == ["CLIs and accounts (c)"] and labels.count("CLIs and accounts (c)") == 1, (name, labels)
        account = b["controls"][-1]                                          # the icon's control
        # Catches: an icon larger than the bar's others, hidden, outside, covered, or lit at rest.
        assert account["icon"][2:] == [BAR, BAR] and account["box"][2:] == [24, 24], (name, account)
        assert account["seen"] and account["inside"] and account["top"] and not account["on"], (name, account)
        # Catches: a wider step before the icon, or the icon standing apart from the control at its left.
        steps = [round(c["box"][0] - p["box"][0] - p["box"][2], 2) for p, c in zip(b["controls"], b["controls"][1:])]
        assert all(abs(step - 8) <= 1 for step in steps), (name, steps)
        # Catches: the icon off the bar's right end (the room kept for the desktop's controls, 12 px in fullscreen).
        assert abs(b["width"] - b["pad"] - account["box"][0] - account["box"][2]) <= 0.5, (name, b["pad"], account)
        assert (icon["label"], icon["title"], icon["icon"], icon["colour"]) == ("CLIs and accounts (c)", "CLIs and accounts (c)", "user", "dim")
    # Catches: fullscreen not reached, or the bar's end not 12 px from the window's edge there.
    assert seen["full"]["fullscreen"] is True and seen["full"]["pad"] == 12
    assert [c["label"] for c in seen["alone"]["controls"]] == [
        "Let this session lead the others", "Help: what each part does", "Back", "Settings", "CLIs and accounts (c)"]


async def signed_in(person, _app) -> dict:
    """The guide attached; the icon read; the menu opened, the address asked, closed, opened again."""
    page, seen = person.page, {}                                             # the page; per step
    await guide_in_list(person)                                              # 1440×900, the manager
    seen["icon"] = await until(page, f"(i => i && i.state === 'in' && i)({ICON})", 10.0)  # the first read drawn
    seen["before"] = await page.eval(f"{HAS}({json.dumps(MADE_UP)})")        # the address nowhere yet
    seen["menu"] = await opened(person, "signed in")                         # the menu, read again
    seen["lit"] = await page.eval(ICON)                                      # the icon while open
    seen["open"] = await page.eval(f"{HAS}({json.dumps(MADE_UP)})")          # still nowhere
    await person.shot("account-menu-in")
    await press_line(person, "show the address")                             # asked
    seen["asked"] = await until(page, f"(m => m.items[1][0] === 'address' && m)({MENU})", 5.0)
    seen["after"] = await page.eval(f"{HAS}({json.dumps(MADE_UP)})")         # in the page now
    seen["leak"] = await page.eval(LEAK)                                     # with the address drawn
    await person.key("Escape")                                               # closed
    seen["closed"] = await closed(page)                                      # gone
    seen["gone"] = await page.eval(f"{HAS}({json.dumps(MADE_UP)})")          # left with the menu
    seen["again"] = await opened(person, "signed in")                        # a new opening
    seen["again_has"] = await page.eval(f"{HAS}({json.dumps(MADE_UP)})")     # not again
    return seen                                                              # for the assertions


def test_signed_in_the_menu_keeps_the_address_until_asked(tmp_path, request):
    """A2, one run."""
    seen = run_pair(tmp_path, request, ("whole", "account"), signed_in)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    icon, lit, menu = seen["icon"], seen["lit"], seen["menu"]                # read as drawn
    # Catches: a dot while signed in, or the icon not lit while its menu is open.
    assert icon["dot"] is None and not icon["on"] and lit["on"] is True
    # Catches: the menu's words, order or tones moved from the picture's, the address shown at once, or `shown` in the
    # head (which can be the address).
    assert menu["items"] == IN and menu["lit"] == [] and menu["focus"] is True, menu["items"]
    # Catches: a menu placed elsewhere than under the icon, another width, a shadow, or not over the rest.
    right, bottom = lit["box"][0] + lit["box"][2], lit["box"][1] + lit["box"][3]  # the icon's edges
    assert abs(menu["box"][0] + menu["box"][2] - right) <= 0.5 and abs(menu["box"][1] - bottom - 6) <= 0.5, menu
    assert (menu["box"][2], menu["position"], menu["z"], menu["shadow"]) == (322, "fixed", "40", "none"), menu
    assert (menu["ground"], menu["border"], menu["corner"]) == ("ground", "1px line", True), menu
    # Catches: the address in the page or the state before it is asked, missing once asked, or kept after a close.
    assert (seen["before"], seen["open"], seen["after"], seen["gone"], seen["again_has"]) == (False, False, True, False, False)
    assert seen["asked"]["items"][1] == ["address", MADE_UP, "text", "400"]   # the line replaced by it
    assert seen["again"]["items"] == IN and seen["closed"] is True
    # Catches: a login file, a token's name or the config folder's variable reaching the page or the state.
    assert seen["leak"] == []


async def signed_out(person, _app) -> dict:
    """The guide attached; the icon with its dot; the menu."""
    page, seen = person.page, {}                                             # the page; per step
    await guide_in_list(person)                                              # 1440×900, the manager
    seen["icon"] = await until(page, f"(i => i && i.state === 'out' && i)({ICON})", 10.0)  # the first read drawn
    seen["menu"] = await opened(person, "Not signed in")                     # the menu
    await person.shot("account-menu-out")
    return seen                                                              # for the assertions


async def signed_out_alone(person, _app) -> list:
    """No session listed: the menu's lines."""
    await unfolded(person)                                                   # the manager, its list empty
    menu = await opened(person, "Not signed in")                             # the menu
    await person.key("Escape"); await closed(person.page)                    # closed
    return menu["items"]                                                     # as drawn


def test_signed_out_the_icon_carries_the_orange_dot(tmp_path, request):
    """A3, two runs: with sessions, with none."""
    seen = run_pair(tmp_path, request, ("whole", "no_login"), signed_out)    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    icon, dot = seen["icon"], seen["icon"]["dot"]                            # read as drawn
    # Catches: no dot signed out, another colour, no ring of the ground, or the ring's width moved.
    assert dot is not None and (dot["fill"], dot["ring"], dot["width"]) == ("orange", "ground", "2px"), icon
    # Catches: a dot away from the icon's top right, or outside its box.
    c, d = icon["box"], dot["box"]                                           # the control; the dot
    assert d[0] + d[2] <= c[0] + c[2] and d[1] >= c[1] and d[0] >= c[0] + c[2] / 2 and d[1] + d[3] <= c[1] + c[3] / 2, icon
    # Catches: the menu's words, order or tones moved from the picture's.
    assert seen["menu"]["items"] == OUT, seen["menu"]["items"]
    # Catches: a first login told to press a session when there is none.
    none = run_pair(tmp_path / "none", request, ("empty", "no_login"), signed_out_alone)  # no session
    assert none == [*OUT[:-1], ["note", f"Sign in{OPENS}", "dim", "400"]], none


async def switched(person, _app) -> dict:
    """Nothing selected: the icon, `sign in`; the login in the pane; its end."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing selected
    await page.eval(RECORD)                                                  # every command's name from now on
    seen["out"] = await until(page, f"(i => i && i.state === 'out' && i)({ICON})", 10.0)  # signed out
    await opened(person, "Not signed in")                                    # the first press
    await press_line(person, "sign in")                                     # the second
    seen["after_press"] = await until(page, f"{MENU} === null && window.__ade.state().view.tab === 'session' "
                                            f"&& {LOGIN} && window.__sent_names.slice()", 15.0)
    await person.shot("account-login-in-the-pane")
    seen["tab_word"] = await until(page, TAB_WORD, 5.0)                      # the view's name in the tab's place
    seen["note"] = await until(page, PANE_NOTE, 5.0)                         # the note over it
    seen["keys_in_term"] = await until(page, IN_TERM, 10.0)                  # the keys go to the terminal
    reads = await page.eval(READS)                                           # before the login ends
    await person.key("d", CTRL)                                              # ctrl+d: the stand-in ends
    await until(page, f"!{LOGIN}", 10.0)                                     # the login ended
    seen["read_after_end"] = await until(page, f"{READS} === {reads + 1} && {READS} - {reads}", 10.0)  # once more
    await asyncio.sleep(1.5)                                                 # later pushes read nothing more
    seen["reads_later"] = await page.eval(f"{READS} - {reads}")              # still that one
    seen["in"] = await until(page, f"(i => i && i.state === 'in' && i)({ICON})", 5.0)  # the icon follows
    seen["menu"] = await opened(person, "signed in")                         # the menu says the new account
    await press_line(person, "show the address")                             # asked
    seen["asked"] = await until(page, f"(m => m.items[1][0] === 'address' && m.items[1][1])({MENU})", 5.0)
    return seen                                                              # for the assertions


def test_two_presses_reach_the_login_and_the_icon_follows_its_end(tmp_path, request):
    """A4, one run."""
    seen = run_pair(tmp_path, request, ("shell", "account_switch"), switched)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a press that sends nothing or another command, a menu left over the pane, a login with no name in the
    # tab line, or keys left outside the terminal.
    assert seen["out"]["dot"] is not None and seen["after_press"].count("account-login") == 1
    assert (seen["tab_word"], seen["keys_in_term"]) == ("Claude Code login", True)
    # Catches: a login that never says how to leave it.
    assert seen["note"] == "Claude Code login · esc cancel"
    # Catches: an account never read again after the login, or read at every push.
    assert seen["read_after_end"] == seen["reads_later"] == 1
    # Catches: the icon or the menu left on the account before the login.
    assert seen["in"]["dot"] is None and seen["menu"]["items"] == IN and seen["asked"] == AFTER


HOLD_LOGIN = """(() => { window.__logins = 0; window.__held = []; const f = window.fetch;
  window.fetch = (url, opts) => { const b = JSON.parse((opts && opts.body) || 'null');
    if (!b || b.name !== 'account-login') return f(url, opts); window.__logins += 1;
    return new Promise((done) => window.__held.push(() => done(new Response(JSON.stringify(
      {ok: false, error: 'account-login: a made-up refusal'}), {headers: {'Content-Type': 'application/json'}})))); };
  return 1; })()"""                                                          # every login refused, when released


async def refused(person, _app) -> dict:
    """The login refused by the page's fetch, pressed twice before its answer."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing selected
    await until(page, f"(i => i && i.state === 'in')({ICON})", 10.0)         # the first read drawn
    await page.eval(HOLD_LOGIN)                                              # refusals, held
    await opened(person, "signed in")                                        # the menu
    await press_line(person, "sign in as someone else")                              # the first press
    await press_line(person, "sign in as someone else")                              # a second, unanswered yet
    await asyncio.sleep(0.5)                                                 # anything sent has left
    seen["sent"] = await page.eval("window.__logins")                        # once
    await page.eval("(window.__held.splice(0).forEach((d) => d()), 1)")      # answered
    seen["menu"] = await until(page, f"(m => m && m.items.some((i) => i[0] === 'said') && m)({MENU})", 5.0)
    seen["sent_after"] = await page.eval("window.__logins")                  # still once
    await person.shot("account-menu-refused")
    return seen                                                              # for the assertions


def test_a_refused_login_is_said_in_the_menu_and_sent_once(tmp_path, request):
    """A5, one run."""
    seen = run_pair(tmp_path, request, ("account",), refused)                # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a press while one is in flight sending again, or the refusal closing the menu or said elsewhere.
    assert seen["sent"] == seen["sent_after"] == 1
    said = [i for i in seen["menu"]["items"] if i[0] == "said"]              # the refusal's line
    assert said == [["said", "account-login: a made-up refusal", "yellow", "400"]], seen["menu"]["items"]
    pointed = [[*line[:2], "accent", line[3]] if line[1:2] == ["sign in as someone else"] else line for line in IN]  # the pointer's
    pointed[-1] = ["note", TAKES, "dim", "400"]                              # what it does
    assert seen["menu"]["items"][:-1] == pointed                             # the menu as it was, the words after


async def closing(person, page, seen: dict) -> None:
    """Each way to close it, the focus read after each."""
    await opened(person, "signed in"); await press(person, "#topbar .tb-account")  # a second press on the icon
    seen["icon"] = await closed(page)                                        # closed
    await opened(person, "signed in"); await person.key("Escape")            # Esc
    seen["esc"] = [await closed(page), await page.eval(IN_TERM)]             # closed, the keys back
    selected = await page.eval("window.__ade.state().view.selected")         # before the press outside
    await opened(person, "signed in"); await press(person, "#sessions .row")  # a press on the first row
    seen["outside"] = [await closed(page), await page.eval("window.__ade.state().view.selected") == selected]
    await opened(person, "signed in"); await page.eval("(window.dispatchEvent(new Event('blur')), 1)")  # blur
    seen["blur"] = await closed(page)                                        # closed
    await opened(person, "signed in"); await page.viewport(1400, 900)        # a resize
    seen["resize"] = await closed(page); await page.viewport(1440, 900)      # closed; back
    await opened(person, "signed in"); await command(page, "zoom", {"percent": 110})  # the zoom
    seen["zoom"] = await closed(page); await command(page, "zoom", {"percent": 100})  # closed; back
    await until(page, "getComputedStyle(document.documentElement).getPropertyValue('--topbar').trim() === '36px'")


async def pointer_and_keys(person, page) -> list:
    """The menu open: the pointer onto its first line, ↓, the pointer moved there once more, off the menu, ↓ again; the
    raised lines after each."""
    x, y = await page.eval(f"{SPOT}('#tb-menu .tb-menu-line', null)")        # the first line's middle
    seen = []                                                                # after each
    for step in ((x, y), "ArrowDown", (x + 6, y), (400, 500), "ArrowDown"):  # a place of the pointer, or a key
        if isinstance(step, str):
            await person.key(step)                                           # a key
        else:
            await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": step[0], "y": step[1]})  # moved
        await asyncio.sleep(0.2)                                             # drawn
        seen.append(await page.eval(RAISED))                                 # by the pointer or by a key
    return seen                                                              # for the assertions


async def keys(person, _app) -> dict:
    """A row attached, the keys in its terminal; the menu closed every way; the keys while open."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, "00000002")                                       # a running row of the fixture
    await until(page, "(t => t.kind === 'attach' && t.alive && !t.card)(window.__ade.state().terminal)", 15.0)
    await page.eval("(window.__ade.focus(), 1)"); await until(page, IN_TERM)  # the keys in the session
    await page.eval(RECORD)                                                  # every command's name from now on
    await closing(person, page, seen)                                        # every way to close
    await page.eval("(window.__ade.focus(), 1)"); await until(page, IN_TERM)  # the keys in the session again
    screen = await page.eval("window.__ade.screen()")                        # before the letters
    await opened(person, "signed in"); await person.type("xn,")              # letters, the new panel's, Settings'
    await asyncio.sleep(0.5)                                                 # anything typed has arrived
    seen["typed"] = [await page.eval("window.__ade.screen()") == screen, await page.eval(PANEL),
                     await page.eval(MENU) is not None]                      # the session, a panel, the menu
    walk = []                                                                # the lit line after each key
    for key in ("ArrowUp", "ArrowDown", "ArrowUp", *("ArrowDown",) * 5):         # ↑ ↓ ↑, then ↓ past the end
        await person.key(key); walk.append((await page.eval(MENU))["lit"])   # read after each
    seen["walk"] = walk                                                      # for the assertions
    await person.key("Escape"); await closed(page); await opened(person, "signed in")  # nothing lit again
    seen["both"] = await pointer_and_keys(person, page)                      # the two in turn
    await person.key("Escape"); await closed(page)                           # closed
    seen["opening"] = (await opened(person, "signed in"))["lit"]             # nothing lit at opening
    for key in (*("ArrowDown",) * 4, "Enter"):                               # ↓ ↓ ↓ ↓ ↵
        await person.key(key)                                                # pressed
    seen["login"] = await until(page, f"{MENU} === null && {LOGIN} && {LOGINS}", 15.0)  # the switch pressed
    return seen                                                              # for the assertions


def test_the_menu_closes_every_way_and_holds_the_keys(tmp_path, request):
    """A6, one run."""
    seen = run_pair(tmp_path, request, ("account",), keys)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a way that leaves the menu open, the focus not given back, or a press outside that also selects.
    assert seen["icon"] and seen["blur"] and seen["resize"] and seen["zoom"]
    assert seen["esc"] == [True, True] and seen["outside"] == [True, True]
    # Catches: a letter reaching the session or opening a panel while the menu is open, or the menu closed by it.
    assert seen["typed"] == [True, False, True]
    # Catches: a line lit at opening, ↑ or ↓ running past the ends (or wrapping), or the lit line not drawn raised.
    first, second = ([[words, "raised"]] for words in ("show the address", "add another account"))  # each lit line
    last = [["Add a CLI…", "raised"]]                          # the end
    acts = [[[words, "raised"]] for words in ("rename", "sign in as someone else", "sign out")]        # between them and the end
    assert seen["walk"] == [[], first, first, second, *acts, last] and seen["opening"] == []
    # Catches: two lines raised at once (the pointer's and the keys'), a line left lit once the pointer is off it.
    show, name = ["show the address"], ["add another account"]                            # the two lines
    assert seen["both"] == [show, name, show, [], show], seen["both"]
    # Catches: ↓ four times and ↵ pressing «show the address» or nothing.
    assert seen["login"] == 1


HOLD_READ = """(() => { window.__held = []; const f = window.fetch;
  window.fetch = (url, opts) => { const b = JSON.parse((opts && opts.body) || 'null');
    if (!b || b.name !== 'account') return f(url, opts);
    return f(url, opts).then((r) => new Promise((done) => window.__held.push(() => done(r)))); }; })()"""  # held


async def told(app, seconds: float) -> int:
    """How many reads the fake printed (`account_log`) within `seconds`; every other line skipped."""
    loop, count = asyncio.get_running_loop(), 0                              # the clock; the reads
    end = loop.time() + seconds                                              # the bound
    while (left := end - loop.time()) > 0:                                   # until the bound
        try:
            line = await asyncio.wait_for(app.stdout.readline(), left)       # one line, or the bound
        except asyncio.TimeoutError:                                         # nothing more in time
            break                                                            # done
        if not line:                                                         # the app's output ended
            break                                                            # done
        count += line.decode().strip() == TOLD                               # a read of the account
    return count                                                             # how many


async def start(person, app) -> dict:
    """The page's start: the reads the fake counted; a new start with the answer held."""
    page, seen = person.page, {}                                             # the page; per step
    await until(page, f"(i => i && i.state === 'in')({ICON})", 10.0)         # the first read drawn
    seen["first"] = await told(app, 2.0)                                     # the reads of this start
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": HOLD_READ})  # before the page's scripts
    await page.send("Page.reload")                                           # a new start
    seen["drawn"] = await until(page, "document.documentElement?.dataset.state === 'ready' && window.__held "
                                      f"&& window.__held.length === 1 && {ICON}", 20.0)  # drawn, the answer held
    await page.eval("(window.__held.splice(0).forEach((d) => d()), 1)")      # answered
    seen["after"] = await until(page, f"(i => i && i.state === 'in' && i)({ICON})", 10.0)  # drawn from it
    seen["second"] = await told(app, 1.0)                                    # the reads of that start
    return seen                                                              # for the assertions


def test_one_read_at_a_start_and_the_first_frame_never_waits(tmp_path, request):
    """A7, one run."""
    seen = run_pair(tmp_path, request, ("account", "account_log"), start)    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the page reading the account more than once at a start (or never), or at every push.
    assert seen["first"] == 1 and seen["second"] == 1
    # Catches: a first frame that waits for the account's answer, or a dot drawn before it.
    assert seen["drawn"]["state"] == "unknown" and seen["drawn"]["dot"] is None and seen["after"]["dot"] is None


ROWS = """[...document.querySelectorAll('.panel-settings .settings-word')].map((w) => w.textContent)"""


async def settings(person, _app) -> dict:
    """Settings opened; its rows' words; anything of the account."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)")  # as `,`
    words = await until(page, f"(w => w.length > 3 && w)({ROWS})", 10.0)     # drawn
    return {"words": words, "accounts": await page.eval("document.querySelectorAll('.settings-account').length"),
            "said": await page.eval("document.querySelector('.settings-box-accounts').textContent")}


def test_settings_says_which_account_there_is_and_not_whose_it_is(tmp_path, request):
    """A8, one run."""
    seen = run_pair(tmp_path, request, ("whole",), settings)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the old Account row beside the part for all of them, or an address shown that nobody asked for.
    assert "Account" not in seen["words"] and seen["accounts"] == 1 and "@" not in seen["said"], seen
