"""One more CLI, one more account (`js/account_form`): the form behind the last line of the person icon's box, in headless
Chrome on the fake app. The accounts are really added to the app's list; no CLI runs, and a login is a stand-in.

F1. (`one_account`: Claude Code alone, four other CLIs on the computer) The line opens the form in the menu's place: a
    dialog with the way back, a button for each CLI, the first that is not here chosen and with the keys, `↵ add`, and a
    note that it joins with the account it has. One line says where the keys are, in the accent.
F2. ← → choose, stopping at the ends, and the keys stay on the buttons; at Claude Code, which is here, a field for a name
    comes with `↵ sign in` and a note on the login. ↓ and Tab reach the field, ↑ and shift+Tab leave it; its letters, ←
    and → are its own, and reach nothing else.
F3. `↵ add` adds the CLI once, with no name of its own; the box closes, its account is there, and the CLIs' icon with it.
F4. A press on a CLI that is here gives the field the keys. `↵ sign in` adds the account by the typed name and opens its
    login in the pane, whose keys it has; the box is closed.
F5. A name that is taken is refused in the form, in words, the name still there to be changed. An account that is signed
    in already needs no login: its own view opens and says who it is, also when the state that holds the account comes
    after the answer that names it: until then the view waits, and its CLI is asked once.
F6. The window left, or resized: the form and what was typed stay. Esc goes back to where it was opened from, that line
    lit, and Esc again closes; a press elsewhere closes the form at once and does nothing more.
    A press on the icon, from the form or from an account's own view, shows the accounts; the next one closes the box.
F7. With nothing to add the form says so; a CLI whose file cannot be used is named with the reason, and so are
    those whose program was not found, with what to do about one installed since the app was opened.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_account_form.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import (BOX, PLACE, RECORD, SENT, holds, opened, press, shut)  # the box
from tests.e2e.cdp import SHIFT                                              # the modifier's bit
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
THERE = "document.querySelector('.tb-account').getClientRects().length > 0"  # the person icon
ONE, GUIDE = ("whole", "tests.fakes.clis.one_account"), "0000000d"           # the scene; a row that attaches
BACK = "line Add a CLI or an account"                                        # the form's first line
FOUND = "note Found on this computer. It joins with the account it has here. Your sessions stay as they are."
GONE = ("note Not on this computer. Run a line in a terminal: HAIDES runs none of them.",
        "note One you installed appears here by itself. If it does not, quit HAIDES and open it again.")  # over and under
PI = ["line Pi | its page", "line curl -fsSL https://pi.dev/install.sh | sh"]  # its maker's page, its maker's line
DCODE = ["line Deep Agents Code | its page", "line curl -LsSf https://langch.in/dcode | bash"]  # the same of another
LOGIN = ("note Opens Claude Code's own login in the pane. "
         "Your sessions and the account you have stay as they are.")         # where the CLI is here
IDS = "window.__ade.state().sources.map((s) => s.id)"                        # the accounts, as pushed
LATE = """(async () => { const store = await import('./js/store.js'), f = window.fetch, id = 'claude@mine';
  const has = (state) => state.sources.some((one) => one.id === id);
  window.fetch = async (url, opts) => { const answer = await f(url, opts);
    if (JSON.parse((opts && opts.body) || '{}').name !== 'account-add') return answer;
    while (!has(store.getState())) await new Promise((done) => setTimeout(done, 20));
    const real = store.getState(); window.__arrive = () => store.setState(real);
    store.setState({ ...real, sources: real.sources.filter((one) => one.id !== id) }); return answer; };
  return 1; })()"""                                                          # the answer first, its state later
CARET = "(e => [e.value, e.selectionStart])(document.querySelector('#tb-menu input'))"  # the field's text, its cursor


async def form(person, head: str) -> dict:
    """The box opened, its last line pressed; the form as drawn. `head`: a line of the view before it."""
    await opened(person, head); await press(person, "#tb-menu .tb-menu-line", "Add a CLI…")  # its last line
    return await until(person.page, f"((b) => b && b.role === 'dialog' && b)({BOX})", 10.0)  # in that view's place


async def walked(person, _app) -> dict:
    """The form as it opens; its CLIs chosen by the keys; the field reached, written in and left."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await page.eval("(window.__ade.focus(), 1)")  # a session with the keys
    await until(page, f"{PLACE} === 'terminal'"); screen = await page.eval("window.__ade.screen()")
    seen["open"] = await form(person, "head signed in"); await person.shot("account-form-found")
    seen["steps"] = []                                                       # what is chosen after each key
    for key in ("ArrowRight", "ArrowLeft", "ArrowLeft", "ArrowLeft"):        # one on; back; to the first; its end
        await person.key(key); seen["steps"].append((await page.eval(BOX))["lines"][1])
    seen["here"] = await page.eval(BOX); await person.shot("account-form-here")  # a CLI that is here
    await person.key("ArrowDown"); await person.type("ab"); await person.key("ArrowLeft"); await person.type("x")
    seen["field"] = [await page.eval(CARET), await page.eval(BOX)]           # its own letters, its own ←
    await person.key("Tab", SHIFT); seen["up"] = await page.eval(BOX)        # the buttons again
    await person.key("Tab"); await person.key("Tab"); seen["down"] = await page.eval(BOX)  # the field; its end
    seen["quiet"] = [await page.eval("window.__ade.screen()") == screen,
                     await page.eval("document.getElementById('panel').hidden")]  # nothing typed elsewhere
    return seen                                                              # for the assertions


def test_the_form_offers_each_cli_and_its_keys_are_its_own(tmp_path, request):
    """F1 and F2, one run."""
    seen = run_pair(tmp_path, request, ONE, walked)                          # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    box = seen["open"]                                                       # as it opened
    # Catches: a CLI left out, one that is here chosen first, a field where nothing is to be named, another note.
    assert box["lines"] == [BACK, "clis Claude Code, *Codex, OpenCode, Antigravity, your-cli", "act ↵ add", FOUND,
                            "rule", GONE[0], *PI, *DCODE, GONE[1]]
    # Catches: a form read as a menu, its Esc told wrongly, the keys elsewhere than on the buttons, or not shown there.
    assert (box["role"], box["name"], box["keys"].split(" • ")[0]) == ("dialog", BACK[5:], "esc back"), box
    assert box["lit"] == ["Claude Code, *Codex, OpenCode, Antigravity, your-cli"], box["lit"]
    assert box["accents"] == ["Codex"], box["accents"]                       # one line, on the chosen button
    assert box["pointed"] == "Codex", box                                    # to a reader: the one chosen
    # Catches: ← → that wrap or that choose nothing.
    chosen = [one.split("*")[1].split(",")[0] for one in seen["steps"]]      # after → ← ← ←
    assert chosen == ["OpenCode", "Codex", "Claude Code", "Claude Code"], seen["steps"]
    # Catches: a CLI that is here offered with no name, or the keys taken from the buttons by the field that comes.
    here = seen["here"]                                                      # Claude Code
    assert here["lines"][1:] == ["clis *Claude Code, Codex, OpenCode, Antigravity, your-cli", "name []",
                                 "note Leave it empty and it is called Claude Code 2.", "act ↵ sign in",
                                 LOGIN, "rule", GONE[0], *PI, *DCODE, GONE[1]], here["lines"]
    assert here["accents"] == ["Claude Code"], here                          # one line, on the button
    # Catches: a field that loses its letters or its cursor to the box, or that ↑ ↓ and Tab cannot reach and leave.
    (text, caret), box = seen["field"]                                       # after a, b, ←, x
    assert (text, caret) == ("axb", 2) and box["lit"] == ["field"] and box["accents"] == ["field"], seen["field"]
    assert seen["up"]["accents"] == ["Claude Code"] and seen["down"]["lit"] == ["field"], seen
    assert "name [axb]" in seen["down"]["lines"] and seen["quiet"] == [True, True], seen


async def added(person, _app) -> dict:
    """A CLI added; then a second account of the one that was here, up to its login."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await page.eval(RECORD)                   # every command from now on
    seen["before"] = [await page.eval(IDS), await page.eval(THERE)]
    await form(person, "head signed in"); await press(person, "#tb-menu .choice-btn", "Antigravity")  # by the
    await holds(page, "clis Claude Code, Codex, OpenCode, *Antigravity")     # pointer, one of each
    await press(person, "#tb-menu .choice-btn", "Codex")
    await holds(page, "clis Claude Code, *Codex"); await person.key("Enter")  # ↵
    seen["shut"] = await shut(page)                                          # on its sessions
    seen["ids"] = await until(page, f"{IDS}.length === 2 && {IDS}", 5.0)     # it is there
    seen["icon"] = await page.eval(THERE)                                # as before the second
    seen["add"] = [one for one in await page.eval(SENT) if "-" in one[0]]    # what was sent, the reads apart
    await form(person, "row "); await press(person, "#tb-menu .choice-btn", "Claude Code")  # one more of it
    seen["name"] = await holds(page, "name"); await person.type("spare")     # the field has the keys
    await press(person, "#tb-menu .act")                                     # by its button
    seen["login"] = await until(page, "(t => t.kind === 'login' && t.alive)(window.__ade.state().terminal)", 15.0)
    seen["after"] = [await shut(page), await until(page, f"{PLACE} === 'terminal'", 5.0),
                     await until(page, f"{IDS}.length === 3 && {IDS}", 5.0)]
    seen["sent"] = [one for one in await page.eval(SENT) if "-" in one[0]]   # what was sent, the reads apart
    await person.shot("account-form-login")
    return seen                                                              # for the assertions


def test_a_cli_joins_at_once_and_a_second_account_through_its_login(tmp_path, request):
    """F3 and F4, one run."""
    seen = run_pair(tmp_path, request, ONE, added)                           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a CLI added twice, or by another name than its own; a box left over its sessions; no icon to tell them by.
    assert seen["before"] == [[""], True], seen["before"]                    # one account, and the one icon for them
    assert seen["add"] == [["account-add", {"name": "", "cli": "codex"}]], seen["add"]
    assert seen["shut"] and seen["ids"] == ["", "codex"] and seen["icon"] is True, seen
    # Catches: a press that leaves the keys on the buttons, where a name is wanted.
    assert seen["name"]["lit"] == ["field"], seen["name"]
    # Catches: an account added with no login, the login of another one, or a login nobody can type in.
    assert seen["sent"] == [["account-add", {"name": "spare", "cli": "claude"}],
                            ["account-login", {"source": "claude@spare"}]], seen["sent"]
    assert seen["after"] == [True, True, ["", "codex", "claude@spare"]], seen["after"]


async def refused(person, _app) -> dict:
    """A name that is taken; then one whose account is signed in already."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE)                                            # the manager
    await form(person, "head signed in"); await press(person, "#tb-menu .choice-btn", "Codex"); await person.key("Enter")
    await until(page, f"{IDS}.length === 2", 5.0); await shut(page)          # one more, called by its CLI
    await page.eval(RECORD); await form(person, "row ")                 # and the form again
    await press(person, "#tb-menu .choice-btn", "Claude Code"); await holds(page, "name"); await person.type("codex")
    await person.key("Enter"); seen["taken"] = await holds(page, "said")     # refused
    await person.shot("account-form-refused")
    for _ in "codex":                                                        # the name changed
        await person.key("Backspace")
    await person.type("mine"); await person.key("Enter")                     # one whose folder has a login
    seen["own"] = await holds(page, "head signed in")                        # its own view
    seen["sent"] = [one[0] for one in await page.eval(SENT) if one[0] != "accounts"]  # what was sent
    return seen                                                              # for the assertions


def test_a_refusal_is_said_in_the_form_and_an_account_signed_in_already_needs_no_login(tmp_path, request):
    """F5, one run."""
    seen = run_pair(tmp_path, request, ONE, refused)                         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    taken = seen["taken"]                                                    # after the refusal
    # Catches: a refusal that closes the form, loses the name, or is not said; the keys lost with it.
    assert "name [codex]" in taken["lines"] and "codex" in taken["lines"][-1].lower() and taken["lit"] == ["field"], taken
    # Catches: a login opened for an account that has one, or nothing said of which account the name found.
    assert seen["own"]["lines"][0] == "line mine" and "line show the address" in seen["own"]["lines"], seen
    # The box asks every account who it is as it opens, so what counts here is what follows the first `account-add`.
    assert seen["sent"][seen["sent"].index("account-add"):] == ["account-add", "account-add", "account"], seen["sent"]


async def came_late(person, _app) -> dict:
    """An account signed in already; the state that holds it comes after the answer that names it."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await page.eval(RECORD); await page.eval(LATE)  # the manager
    await form(person, "head signed in"); await press(person, "#tb-menu .choice-btn", "Claude Code")
    await holds(page, "name"); await person.type("mine"); await person.key("Enter")  # one whose folder has a login
    await until(page, "!!window.__arrive", 10.0); await settle(0.5)          # answered, its account not there yet
    seen["waits"] = await page.eval(BOX)                                     # past the 300 ms of the reading sign
    await page.eval("(window.__arrive(), 1)"); seen["own"] = await holds(page, "head signed in")  # it is there now
    seen["asked"] = [args["source"] for name, args in await page.eval(SENT) if name == "account" and "source" in args]
    return seen                                                              # for the assertions


def test_an_account_whose_state_comes_after_the_answer_still_says_who_it_is(tmp_path, request):
    """F5, one run."""
    seen = run_pair(tmp_path, request, ONE, came_late)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an account said to have no login because the state did not hold it yet.
    assert not any("without an account" in one for one in seen["waits"]["lines"]), seen["waits"]
    # Catches: a view that asks before its account is there, and never again: it waits until it is opened anew.
    assert "line show the address" in seen["own"]["lines"] and seen["asked"] == ["claude@mine"], seen  # and once


async def left(person, _app) -> dict:
    """The form through a blur and a resize; Esc twice; a press elsewhere."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await form(person, "head signed in")      # the form
    await press(person, "#tb-menu .choice-btn", "Claude Code"); await holds(page, "name"); await person.type("wo")
    await page.eval("(window.dispatchEvent(new Event('blur')), 1)"); await page.viewport(1300, 800); await settle()
    seen["stays"] = await page.eval(BOX); await person.type("rk")            # and is written on
    seen["on"] = (await page.eval(BOX))["lines"][2]                          # the name
    await person.key("Escape"); seen["back"] = await holds(page, "head signed in")  # to the view before
    await person.key("Escape"); seen["shut"] = await shut(page)              # closed
    selected = await page.eval("window.__ade.state().view.selected")         # before the press
    await form(person, "head signed in"); await press(person, "#sessions .row:not(.selected)")  # elsewhere
    seen["press"] = [await shut(page), await page.eval("window.__ade.state().view.selected") == selected]
    return seen                                                              # for the assertions


def test_the_form_outlives_a_look_elsewhere_and_leaves_by_esc_or_a_press(tmp_path, request):
    """F6, one run."""
    seen = run_pair(tmp_path, request, ONE, left)                            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    stays = seen["stays"]                                                    # after the blur and the resize
    # Catches: a name lost by looking it up in another window, or a form left behind by its icon.
    assert "name [wo]" in stays["lines"] and seen["on"] == "name [work]" and stays["box"][2] == stays["icon"][2], stays
    # Catches: Esc that closes all at once, that forgets where the form was opened from, or that leaves it open.
    assert seen["back"]["lit"] == ["Add a CLI…"] and seen["shut"] is True, seen["back"]
    # Catches: a press elsewhere that the form keeps, or that also opens a session.
    assert seen["press"] == [True, True], seen["press"]


OUT = """(() => { const f = window.fetch; window.fetch = async (url, opts) => { const answer = await f(url, opts);
  if (JSON.parse((opts && opts.body) || '{}').name !== 'account-add') return answer;
  const said = await answer.json(); said.result.signed_in = false; return new Response(JSON.stringify(said)); }; return 1; })()"""


async def by_the_icon(person, _app) -> dict:
    """A CLI added with nobody signed in on it, its own view open; the icon pressed; the form open; the icon pressed."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, GUIDE); await page.eval(OUT)                      # the manager
    await form(person, "head signed in"); await press(person, "#tb-menu .choice-btn", "Codex")
    await holds(page, "clis Claude Code, *Codex"); await person.key("Enter")  # added
    seen["own"] = await holds(page, "line Codex")                            # its own view, which stays
    await until(page, f"{IDS}.length === 2", 5.0)                            # its state is there too
    await press(person, ".tb-account"); seen["list"] = await holds(page, "row ")  # the accounts
    await person.shot("account-icon-shows-the-list")
    await press(person, ".tb-account"); seen["shut"] = await shut(page)      # the second press
    await form(person, "row "); await press(person, ".tb-account")      # over the form
    seen["form"] = await holds(page, "row ")
    await person.key("Escape"); seen["esc"] = await shut(page)               # its first view: Esc closes
    return seen                                                              # for the assertions


def test_a_press_on_the_icon_shows_the_accounts_whatever_the_box_shows(tmp_path, request):
    """F6, one run."""
    seen = run_pair(tmp_path, request, ONE, by_the_icon)                     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a press on the icon that closes the view an added CLI left open, so that the accounts need a second one.
    assert "line Codex" in seen["own"]["lines"][0] and "row Codex" in " ".join(seen["list"]["lines"][1:]), seen
    # Catches: an icon that no longer closes its box, a form that keeps the press, or a way back left over from it.
    assert seen["shut"] is True and seen["esc"] is True and seen["form"]["lines"] == seen["list"]["lines"], seen


NOTHING = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  const b = JSON.parse((opts && opts.body) || 'null'); if (!b || b.name !== 'accounts') return f(url, opts);
  return Promise.resolve(new Response(JSON.stringify({ok: true, result: {accounts: [], unusable:
    [{file: 'mine.toml', why: 'line 3: no program is named'}], addable: [{cli: 'codex', label: 'Codex', program: 'codex',
    found: false, added: false, several: true}, {cli: 'agy', label: 'Antigravity', program: 'agy', found: true, added: true,
    several: false}]}}))); }; return 1; })()"""                                # one not here; one that has its only account


async def nothing(person, _app) -> dict:
    """The form with nothing to add."""
    await unfolded(person, GUIDE); await person.page.eval(NOTHING)           # what the backend would say then
    return await form(person, "head signed in")                              # as drawn


def test_with_nothing_to_add_the_form_says_so_and_names_a_file_that_cannot_be_used(tmp_path, request):
    """F7, one run."""
    seen = run_pair(tmp_path, request, ONE, nothing)                         # one run
    # Catches: a CLI offered that is not on the computer or that has its one account; an act with nothing to do.
    assert seen["lines"] == [BACK, "note No coding CLI that can be added was found on this computer.",
                             "rule", GONE[0], "line Codex", GONE[1], "note mine.toml cannot be used: line 3: no program is named"], seen["lines"]
