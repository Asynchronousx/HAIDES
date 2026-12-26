"""Settings › Accounts (`js/settings_accounts`), in headless Chrome on the fake app: a line for each account, what can be
done about it in place, one more account from there. No CLI runs: made-up accounts answer.

P1. (`unnamed_accounts`) A part between «Start» and «More»: a line for each account with its CLI's sign, its name, dim
    the end of its folder where it has none and another of its CLI has none either, and at the right only what is out of
    the ordinary. Each account's CLI is asked who is signed in as the panel opens, once. Every line is closed.
P2. A press opens a line, its arrow down, and closes the one before: its acts, and the note under them. The first account
    is not to be forgotten; the one signed out has `sign in`.
P3. By the keys: ↓ lights the first line, ↵ opens it, ↓ ↑ walk its acts, ↵ on `rename` gives the field the keys with the
    name in it; Esc leaves it and the panel stays; ↵ keeps the name, which the line then says.
P4. A name another account of that CLI has is refused under the acts, the field still there. An empty one is kept: the
    end of the folder stands in its place again.
P5. `sign out` asks for a second press and says what it takes: the sessions that are open, and that the rest stays; Esc
    forgets the first press and leaves the panel open. The second signs out: the line says so, and offers `sign in`.
P6. `forget` takes the account out of the list, at the second press. `sign in` closes the panel, and the login has the
    keys. The last line opens the form, and Esc there comes back to the panel.
P7. The box under the person icon has the same acts for the same account, in the same words.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_settings_accounts.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import RECORD, SENT, holds, line, opened, own_view, press  # the box, what was sent
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # one command; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE = ("whole", "tests.fakes.clis.unnamed_accounts")                       # two with no name, one out, one with a key
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)"  # as `,` opens it
PART = """(() => { const b = document.querySelector('.settings-box-accounts'), a = document.activeElement;
  if (!b || !b.offsetParent) return null; const text = (e) => (e ? e.textContent : '');
  const heads = [...document.querySelectorAll('.panel-settings > .field-head')].map((e) => text(e).trim());
  return { heads, lines: [...b.querySelectorAll('.settings-account')].map((l) => {
      const field = l.querySelector('input'), name = field ? `[${field.value}]` : text(l.querySelector('.settings-account-name'));
      return [name, text(l.querySelector('.settings-end')),
        l.querySelector('.cli-sign path') ? 'line' : text(l.querySelector('.cli-sign')), l.getAttribute('aria-expanded'),
        l.querySelector('.settings-end svg').dataset.icon.replace('chevron-', '')]; }),
    acts: [...b.querySelectorAll('.settings-btn')].map(text), note: text(b.querySelector('.settings-note')),
    said: text(b.querySelector('.problem')), last: text(b.lastChild), lit: [...b.querySelectorAll('.lit')].map((e) =>
      (e.matches('.settings-account') ? text(e.querySelector('.settings-account-name')) : text(e))),
    keys: a.matches('.account-name') ? 'field' : a.closest('.panel-settings') ? 'panel' : a.tagName,
    told: (document.getElementById(a.getAttribute('aria-activedescendant')) || {}).ariaLabel || '' }; })()"""
STAYS = "Its sessions, its folder and its conversations stay."               # a sign-out's
RESTS = "Its sessions leave the list. Its folder, its login and its conversations stay on this computer."  # a forget's
ARMED = "p.acts.some((w) => w.startsWith('again'))"                          # an act waits for its second press


async def part(page, test: str) -> dict:
    """The part as drawn once `test`, about its value `p`, is true."""
    return await until(page, f"((p) => p && ({test}) && p)({PART})", 10.0)


async def panel(person) -> dict:
    """The panel opened, its accounts in view and answered."""
    await person.page.eval(OPEN); await part(person.page, "p.lines.length > 0")
    await person.page.eval("(document.querySelector('.settings-box-accounts').scrollIntoView({block: 'center'}), 1)")
    await settle(0.5)                                                        # every CLI has answered, nothing moves
    return await person.page.eval(PART)


async def turned(person, name: str) -> dict:
    """A press on the line of one account; the part with that line open."""
    await press(person, ".settings-account", name)
    return await part(person.page, f"p.lines.some((l) => l[0] === {json.dumps(name)} && l[3] === 'true')")


async def act(person, words: str) -> None:
    """A press on one of the open account's acts."""
    await press(person, ".settings-account-acts .settings-btn", words)


async def writing(person) -> dict:
    """`rename` pressed; the part once the field has the keys."""
    await act(person, "rename")
    return await part(person.page, "p.keys === 'field'")


async def read_and_renamed(person, _app) -> dict:
    """The part closed, each line opened, then a name given, refused and taken away."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person); await page.viewport(1280, 900); await page.eval(RECORD)
    seen["closed"] = await panel(person); seen["asked"] = await page.eval(SENT)
    await person.shot("accounts-01-settings-closed")
    seen["first"] = await turned(person, "Claude Code"); await person.shot("accounts-02-settings-open")
    seen["codex"] = await turned(person, "Codex")
    await press(person, ".settings-account", "Codex"); await part(page, "p.acts.length === 0")  # folded again
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden"); await panel(person)
    walk = []                                                                # the lit one after each key
    for key in ("ArrowDown", "Enter", "ArrowDown", "ArrowDown", "ArrowUp", "ArrowUp", "ArrowUp", "ArrowDown", "ArrowDown"):
        await person.key(key); await settle(0.1); at = await page.eval(PART); walk.append([at["lit"], at["told"]])
    seen["walk"] = walk
    await person.key("Enter"); seen["field"] = await part(page, "p.keys === 'field'")  # `rename`
    await person.type("x"); await person.key("Escape"); seen["left"] = await part(page, "p.keys === 'panel'")
    await person.key("Enter"); await part(page, "p.keys === 'field'"); await person.type("home")
    await person.shot("accounts-03-settings-rename")
    await person.key("Enter"); seen["named"] = await part(page, "p.lines[0][0].endsWith('home')")
    await press(person, ".settings-account:nth-of-type(n+3)", "Claude Code 2")  # the second one, under the open first
    await part(page, "p.lines[1][3] === 'true'"); await writing(person)
    await person.type("Home"); await person.key("Enter"); seen["taken"] = await part(page, "p.said")  # one has it
    await person.key("Escape"); await part(page, "p.keys === 'panel'")
    await turned(person, "Claude Code · home"); await writing(person)
    await person.key("Backspace"); await person.key("Enter")                 # the whole name was chosen: nothing left
    seen["none"] = await part(page, "p.lines[0][0] === 'Claude Code'")
    seen["sent"] = [one for one in await page.eval(SENT) if one[0] == "account-rename"]
    return seen                                                              # for the assertions


def test_each_account_has_a_line_that_opens_in_place_and_its_name_is_changed_there(tmp_path, request):
    """P1 to P4, one run."""
    seen = run_pair(tmp_path, request, SCENE, read_and_renamed)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    closed = seen["closed"]                                                  # as it opened
    # Catches: the part elsewhere, an account left out, «signed in» said, or two that nothing tells apart.
    assert closed["heads"] == ["Look", "Alerts", "Session list", "Remote typing and control", "Accounts"], closed["heads"]
    assert [one[:3] for one in closed["lines"]] == [["Claude Code", "", "line"], ["Claude Code 2", "", "line"], [
        "Codex", "signed out", "line"], ["OpenCode", "your own key", "line"]]
    assert {(*one[3:],) for one in closed["lines"]} == {("false", "right")}, closed["lines"]
    assert closed["last"] == "Add a CLI or an account…" and closed["acts"] == closed["lit"] == [], closed
    # Catches: an account asked twice, or one not asked: what is said would be of the last start.
    asked = [args.get("source", "") for name, args in seen["asked"] if name == "account"]
    assert sorted(asked) == ["", "claude@work", "codex", "opencode"], seen["asked"]
    # Catches: the first account offered to be forgotten; two lines open; an arrow that stays; a sign-out of nobody.
    assert seen["first"]["acts"] == ["make it the default", "rename", "sign in as someone else", "sign out"], seen["first"]
    assert seen["first"]["note"].startswith("Sign in as someone else takes the place of this sign-in. To keep both, add an account."), seen["first"]
    assert seen["codex"]["acts"] == ["make it the default", "rename", "sign in", "forget"], seen["codex"]
    assert [one[3:] for one in seen["codex"]["lines"]] == [["false", "right"], ["false", "right"], ["true", "down"],
                                                           ["false", "right"]], seen["codex"]
    # Catches: keys that do not reach the lines, a walk that runs past the first, or a reader told nothing.
    lit = [one[0] for one in seen["walk"]]                                   # ↓ ↵ ↓ ↓ ↑ ↑ ↑ ↓ ↓
    first, chosen = ["Claude Code"], ["make it the default"]                 # the first line; its first act
    assert lit == [first, first, chosen, ["rename"], chosen, first, first, chosen, ["rename"]], lit
    assert seen["walk"][0][1] == "Claude Code", seen["walk"]
    # Catches: a field with no word on what an empty one means, Esc that closes the panel, or a letter kept after it.
    assert seen["field"]["note"] == "With no name it is called Claude Code.", seen["field"]
    assert seen["left"]["lines"][0][0] == "Claude Code" and seen["left"]["lit"] == ["rename"], seen["left"]
    # Catches: a name that is not said, or a number that goes to another account with it.
    assert [one[0] for one in seen["named"]["lines"][:2]] == ["Claude Code · home", "Claude Code 2"], seen["named"]
    # Catches: two accounts of one CLI with one name; a refusal that is not said; the name typed lost with it.
    assert "home" in seen["taken"]["said"].lower() and seen["taken"]["lines"][1][0] == "[Home]", seen["taken"]
    # Catches: a name that cannot be taken away.
    assert [args for _, args in seen["sent"]] == [{"name": "home"}, {"source": "claude@work", "name": "Home"}, {"name": ""}]


async def signed_out(person, _app) -> dict:
    """An account signed out and forgotten; another one's login; the form, there and back; the box's own view."""
    page, seen = person.page, {}                                             # the page; per step
    await page.viewport(1280, 900); await unfolded(person, "0000000d"); await page.eval(RECORD)
    await settle(0.5)                                                        # a resize closes the box
    await opened(person, "row Claude Code"); await person.shot("accounts-05-box-list")
    seen["box"] = await own_view(person, "Claude Code 2", "line sign out")
    await person.shot("accounts-05-box"); await line(person, "rename", "name []")
    await person.type("spare"); await person.key("Enter"); seen["box-named"] = await holds(page, "line spare")
    await line(person, "rename", "name [spare]"); await person.key("Backspace")  # the whole name is chosen
    await person.key("Escape"); seen["box-left"] = await holds(page, "line spare")  # Esc leaves it as it was
    await line(person, "rename", "name [spare]"); await person.key("Backspace"); await person.key("Enter")
    await holds(page, "line rename"); await line(person, "sign out", "line again to sign out")
    seen["box-armed"] = await holds(page, "note"); await person.shot("accounts-06-box-sign-out")
    await person.key("Escape"); await person.key("Escape"); await panel(person)
    seen["own"] = await turned(person, "Claude Code 2")
    await act(person, "sign out"); seen["armed"] = await part(page, ARMED)
    await person.shot("accounts-04-settings-sign-out")
    await person.key("Escape"); seen["esc"] = await part(page, f"!{ARMED}")
    seen["none"] = [one[0] for one in await page.eval(SENT)]
    await act(person, "sign out"); await act(person, "again to sign out")    # both presses
    seen["out"] = await part(page, "p.lines[1][1] === 'signed out'")
    seen["sent"] = [one for one in await page.eval(SENT) if one[0] == "account-logout"]
    await act(person, "forget"); seen["rests"] = await part(page, ARMED)
    await act(person, "again to forget"); seen["left"] = await part(page, "p.lines.length === 3")
    await press(person, ".settings-box-accounts .settings-import"); seen["form"] = await holds(page, "clis")
    await person.shot("accounts-07-form")
    await person.key("Escape"); await until(page, "document.getElementById('tb-menu').hidden", 5.0)
    seen["back"] = await part(page, "p.keys === 'panel'")                    # still there
    await turned(person, "Codex"); await act(person, "sign in")              # its own login
    seen["login"] = await until(page, "(s => s.terminal.kind === 'login' && s.terminal.alive)(window.__ade.state()) && "
                                      "document.getElementById('panel').hidden && "
                                      "document.activeElement.classList.contains('xterm-helper-textarea')", 15.0)
    return seen                                                              # for the assertions


def test_an_account_is_signed_out_by_two_presses_that_say_what_it_takes(tmp_path, request):
    """P5 to P7, one run."""
    seen = run_pair(tmp_path, request, SCENE, signed_out)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    own, armed = seen["own"], seen["armed"]                                  # before and after the first press
    # Catches: another set of acts, or other words, in the box than in the panel.
    assert own["acts"] == ["make it the default", "rename", "sign in as someone else", "sign out", "forget"], own
    assert [f"line {words}" for words in own["acts"]] == [one for one in seen["box"]["lines"] if one[5:] in own["acts"]]
    assert f"note {armed['note']}" in seen["box-armed"]["lines"], (armed["note"], seen["box-armed"]["lines"])
    # Catches: a name written in the box that is not kept, or Esc there that keeps one or leaves the view.
    assert seen["box-named"]["lit"] == seen["box-left"]["lit"] == ["rename"], (seen["box-named"], seen["box-left"])
    # Catches: one press that signs out; words that are not true of an account with a folder of its own, or sessions
    # that would stop and are not named.
    assert armed["note"].startswith("Claude Code will be signed out of this account. ") and STAYS in armed["note"], armed
    assert "sessions of it are open: they may stop until you sign in again." in armed["note"], armed["note"]
    assert "every terminal" not in armed["note"], armed["note"]
    # Catches: Esc that closes the panel, or that leaves the press waiting.
    assert seen["esc"]["acts"] == own["acts"] and "account-logout" not in seen["none"], seen["none"]
    # Catches: another account signed out, or a line that still offers it.
    assert seen["sent"] == [["account-logout", {"source": "claude@work"}]], seen["sent"]
    assert "sign in" in seen["out"]["acts"] and "sign out" not in seen["out"]["acts"], seen["out"]
    # Catches: a forget that is said to sign out, or that leaves the line there.
    assert seen["rests"]["note"] == RESTS and seen["left"]["acts"] == [], seen["rests"]
    assert [one[0] for one in seen["left"]["lines"]] == ["Claude Code", "Codex", "OpenCode"], seen["left"]
    # Catches: a form that closes the panel, or that does not come back to it; a login behind the panel.
    assert seen["form"]["role"] == "dialog" and seen["back"] and seen["login"], seen["back"]


async def light(person, _app) -> dict:
    """The part in the light palette, for the pictures."""
    page = person.page                                                       # the page
    await unfolded(person); await page.viewport(1280, 900)
    assert (await command(page, "palette", {"name": "light"}))["ok"]          # as Settings sets it
    await panel(person); await turned(person, "Claude Code 2"); await person.shot("accounts-08-light-open")
    await act(person, "sign out"); seen = await part(page, ARMED)
    await person.shot("accounts-09-light-sign-out")
    return seen                                                              # its words


def test_the_part_is_the_same_in_the_light_palette(tmp_path, request):
    """Pictures, and the words."""
    seen = run_pair(tmp_path, request, SCENE, light)                         # one run
    # Catches: a palette that changes what is drawn.
    assert seen["acts"][3] == "again to sign out · esc cancel" and seen["lines"][2][1] == "signed out", seen
