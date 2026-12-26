"""The first screen on a computer without Claude Code where other coding CLIs are (`js/card`, the card `others`), in
headless Chrome on the fake app: it leads with what is there. No CLI runs. What each CLI is: `tests/fakes/clis`.

S1. (`codex_alone`) The card, top to bottom: «Codex is on this computer», what adding it does, `↵ add Codex`, and last
    one dim line on what was not found, with the command that installs it and its copy. The list says nothing of it, and
    «Claude» is written nowhere else.
S2. ↵ adds it, once however often it is pressed, «adding…» meanwhile; the start card stands there then, the list as
    quiet. A press of the pointer does the same. A refusal is said on the message line and it can be pressed again.
S3. (`nothing_yet`: five of them) `↵ add a CLI…` opens the form under the person icon; Esc closes it, back on the
    screen; its ↵ adds the chosen one.
S4. (`no_claude`: none of them) The card is the one it always was, the command over nothing.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_first_screen.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, RECORD, SENT, press, shut           # the box under the person icon
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CARD = """(() => { const c = document.querySelector('.pane-card');
  const shown = [...c.children].flatMap((e) => (e.className === 'pane-card-lines' ? [...e.children] : [e]))
    .filter((e) => e.getClientRects().length), css = (e) => getComputedStyle(e);
  return { kind: c.dataset.kind, texts: shown.map((e) => e.textContent), dim: shown.map((e) => css(e).color
      === css(document.querySelector('.pane-card-lines > *') || c).color),
    down: shown.every((e, i) => !i || shown[i - 1].getBoundingClientRect().bottom <= e.getBoundingClientRect().top),
    high: shown.map((e) => Math.round(e.getBoundingClientRect().height)),
    page: document.body.innerText, problem: Boolean(document.querySelector('#sessions .problem:not([hidden])')),
    name: document.querySelector('.pane-card-control').ariaLabel }; })()"""  # what is drawn, in the page's order
FOOT = "Claude Code was not found. To install it, run this in a terminal:"   # what is only missing
INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"                   # quoted from the setup page
ONE = ["Codex is on this computer", "Add it, and its sessions show here.", "It joins with the account it has here.",
       "↵ add Codex", FOOT, INSTALL]                                         # top to bottom
SOME = ["Codex, OpenCode, Antigravity, Pi and your-cli are on this computer", "Add one, and its sessions show here.",
        "It joins with the account it has here.", "↵ add a CLI…", FOOT, INSTALL]  # with five of them
START = "document.querySelector('.pane-card').dataset.kind === 'none'"       # the start card
CONTROL = "document.querySelector('.pane-card-control').textContent"         # its words
HELD = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  const b = JSON.parse((opts && opts.body) || 'null'); if (!b || b.name !== 'account-add' || !window.__no) return f(url, opts);
  return new Promise((done) => setTimeout(() => done(new Response(JSON.stringify({ok: false, error: 'made-up reason'}))), 400));
  }; window.__no = true; return 1; })()"""                                   # a refusal that takes its time, while asked


async def the_screen(person) -> dict:
    """The card of the other CLIs, once it is drawn."""
    await until(person.page, "document.querySelector('.pane-card').dataset.kind === 'others'", 15.0)
    return await person.page.eval(CARD)                                      # the check has ended


async def one(person, _app) -> dict:
    """The screen with one CLI; a refusal; then ↵."""
    page, seen = person.page, {"card": await the_screen(person)}             # as it opens
    await person.shot("first-screen")
    await page.eval(HELD); await page.eval(RECORD)                           # refused below; every command from now on
    await person.key("Enter"); seen["meanwhile"] = await until(page, f"{CONTROL} === 'adding…' && {CONTROL}", 5.0)
    await person.key("Enter"); await press(person, ".pane-card-control")     # pressed again, and by the pointer
    seen["refused"] = [await until(page, "(t => t.includes('made-up reason') && t)(document.body.innerText)", 5.0) and True,
                       await until(page, f"{CONTROL} === '↵ add Codex'", 5.0), await page.eval(SENT)]
    await page.eval("(window.__no = false, 1)"); await person.key("Enter")   # and now it is taken
    await until(page, START, 10.0); await settle()                           # the next read of the list
    seen["sent"], seen["then"] = await page.eval(SENT), await page.eval(CARD)  # the start card
    await person.shot("first-screen-added")
    return seen                                                              # for the assertions


def test_the_first_screen_leads_with_the_cli_that_is_there_and_adds_it_by_a_key(tmp_path, request):
    """S1 and S2, one run."""
    seen = run_pair(tmp_path, request, ("tests.fakes.clis.codex_alone",), one)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    card, add = seen["card"], ["account-add", {"name": "Codex", "cli": "codex"}]  # as it opened; what adds it
    # Catches: an error about a CLI this person does not use, in front; the control under the command, or its words
    # broken over two lines; the foot as loud as the rest.
    assert card["texts"][:4] == ONE[:4] and card["texts"][4:] == ONE[4:] and card["down"], card["texts"]
    assert card["dim"][1:5] == [True, True, False, True] and card["high"][4] == card["high"][1], card
    assert card["page"].count("Claude") == 1 and not card["problem"], card["page"]  # in the foot alone
    assert card["name"] == "add Codex", card["name"]                         # to a reader: the sign is not read
    # Catches: a second press that adds it twice, a refusal nobody reads, a control left at «adding…».
    assert seen["refused"] == [True, True, [add]] and seen["sent"] == [add], seen
    # Catches: Claude Code's error back once another CLI is there, or the screen left standing.
    assert "Claude" not in seen["then"]["page"] and not seen["then"]["problem"], seen["then"]["page"]


async def some(person, _app) -> dict:
    """The screen with several CLIs: the form, left once, then used."""
    page, seen = person.page, {"card": await the_screen(person)}             # as it opens
    await person.shot("first-screen-several"); await page.eval(RECORD)       # every command from now on
    drawn = f"((b) => b && b.role === 'dialog' && b)({BOX})"                 # the form
    await press(person, ".pane-card-control"); seen["form"] = await until(page, drawn, 10.0)  # by the pointer
    await person.shot("first-screen-form")
    await person.key("Escape"); seen["left"] = [await shut(page), (await page.eval(CARD))["kind"]]  # closed
    await person.key("Enter"); await until(page, drawn, 10.0)                # by the key
    await person.key("ArrowRight"); await person.key("Enter")                # the second of them, added
    seen["added"] = [await shut(page), await until(page, START, 10.0)]       # the start card
    seen["sent"] = [one for one in await page.eval(SENT) if one[0] == "account-add"]  # what was sent
    return seen                                                              # for the assertions


def test_with_several_the_control_opens_the_form(tmp_path, request):
    """S3, one run."""
    seen = run_pair(tmp_path, request, ("tests.fakes.clis.nothing_yet",), some)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["card"]["texts"] == SOME, seen["card"]["texts"]              # named, and asked which
    # Catches: a control that adds the first of them unasked, a form elsewhere than under its icon, with no CLI chosen.
    assert seen["form"]["lines"][1] == "clis *Codex, OpenCode, Antigravity, Pi, your-cli", seen["form"]["lines"]
    assert seen["form"]["box"][2] == seen["form"]["icon"][2] and seen["form"]["focus"], seen["form"]
    # Catches: Esc that opens the account's menu, or that leaves the form open; ↵ that does something else here.
    assert seen["left"] == [True, "others"] and seen["added"] == [True, True], seen
    assert seen["sent"] == [["account-add", {"name": "", "cli": "opencode"}]], seen["sent"]


async def none(person, _app) -> dict:
    """The card with nothing to lead with."""
    await until(person.page, "document.querySelector('.pane-card').dataset.kind === 'claude-absent'", 15.0)
    return await person.page.eval(CARD)                                      # as drawn


def test_with_no_other_cli_the_card_is_the_one_it_was(tmp_path, request):
    """S4, one run."""
    seen = run_pair(tmp_path, request, ("no_claude",), none)                 # one run
    # Catches: an empty foot that takes room, or a control with nothing to add.
    assert seen["texts"] == ["Claude Code was not found", "It is not installed, or it is not on the PATH this app sees.",
                             "To install it, run this in a terminal:", INSTALL], seen["texts"]
