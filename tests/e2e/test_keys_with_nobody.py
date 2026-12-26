"""After each of these somebody has the keys: whoever had them, or whom they were asked for. With nobody the list has
them, and one letter there stops a session. In headless Chrome on the fake app; every press is a real one.

N1. The session has the keys: the arrows that hide and show the list, the heading of Files, its branch's sign (and what
    it opens, closed) leave them there; so does a press on an empty place that ends the name typed over the session.
N2. New session's prompt has them: a press on its frame, on its sign, on the ground under the box and on the window's
    top line leaves them there, and the prompt goes on.
N3. The history, opened by its button from the session, gives them back to it: by Esc, by its button, by its own last
    line. The accounts box gives them to whom had them as it opened: the list, though the session was pressed before;
    New session's list of accounts, for the form of one more.
N4. A window too narrow for the list: Ctrl+Q shows it and gives it the keys, from the session and from a panel.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_keys_with_nobody.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.new_session_page import NEW                                   # the panel, as it stands
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome; the list's head
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.shell_tab_page import click                                   # a real press on an element
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "file_pane", "tests.fakes.clis.five_accounts")            # sessions, a folder in git, accounts
GUIDE = "0000000d"                                                           # a session at work in it
WHO = """(a => a === document.body ? 'nobody' : a.closest('#term') ? 'session' : a.closest('#sessions') ? 'list'
  : a.matches('.first-prompt') ? 'prompt' : a.closest('#panel') ? 'panel ' + a.className : a.closest('#tb-menu')
  ? 'box' : a.id || a.className)(document.activeElement)"""                  # who has the keys
TO_SESSION = "(document.dispatchEvent(new CustomEvent('ade:focus', { detail: 'terminal' })), 1)"
PANEL = "document.getElementById('panel').hidden ? '' : document.getElementById('pane').dataset.panel"
LIST = "!document.getElementById('bar').hidden"                              # it is drawn
SHOW = """(e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })(
  [...document.querySelectorAll('#app .ctl')].find((e) => e.checkVisibility() && e.title.startsWith('Show the left bar')))"""
EMPTY = """((sel) => { for (let y = 2; y < innerHeight; y += 3) for (let x = 2; x < innerWidth; x += 7) {
  const e = document.elementFromPoint(x, y); if (e && e.matches(sel)) return [x, y]; } return null; })(%r)"""
FIELD = "!!document.querySelector('.name-field')"                            # the name over the session, being typed
SPOTS = {"frame": """((b, t) => [t.right - 40, (b.bottom + t.bottom) / 2])(
    document.querySelector('#panel .prompt-box').getBoundingClientRect(),
    document.querySelector('#panel .first-prompt').getBoundingClientRect())""",
         "sign": """(r => [r.left + r.width / 2, r.top + 8])(
    document.querySelector('#panel .prompt-mark').getBoundingClientRect())""",
         "ground": """((p, b) => [b.left + b.width / 2, (b.bottom + p.bottom) / 2])(
    document.querySelector('#panel').getBoundingClientRect(),
    document.querySelector('#panel .panel-new').getBoundingClientRect())""",
         "top line": """(r => [r.left + r.width / 2, r.top + r.height / 2])(
    document.querySelector('#topbar').getBoundingClientRect())"""}           # a point beside the prompt, each


async def session_has(page) -> None:
    """The keys in the session, as a press on it gives them."""
    await page.eval(TO_SESSION)
    await until(page, f"({WHO}) === 'session'")


async def presses(person, _app) -> dict:
    """N1, then N2."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await settle(0.5); await session_has(page)
    for name, on in (("hide", ".bar-hide"), ("show", None), ("files", "#files .label-files"),
                     ("files back", "#files .label-files"), ("branch", "#files .branch-icon")):
        if on:
            await click(person, on)
        else:
            await page.mouse(*await page.eval(SHOW))                         # the one that is drawn
        await settle(0.4); seen[name] = await page.eval(WHO)
        await session_has(page)
    await person.key("Escape"); await settle(0.2)                            # what the branch's sign opened

    for name, on in (("top", "#topbar"), ("line", "#tabs"), ("foot", "#keymenu")):
        await session_has(page)
        await double_press_on(person, "#tabs .tab-session .tab-text"); await until(page, FIELD, 5.0)
        await person.type("x"); await page.mouse(*await page.eval(EMPTY % on)); await settle(0.3)
        seen[f"name, {name}"] = [await page.eval(FIELD), await page.eval(WHO)]

    await to_list(page); await person.key("n"); await until(page, f"!!{NEW}", 5.0); await settle(0.5)
    await person.type("fix")
    for name, spot in SPOTS.items():
        await page.mouse(*await page.eval(spot)); await settle(0.1)
        seen[f"prompt, {name}"] = await page.eval(WHO)
        await person.type(".")                                               # goes on where it was
    seen["prompt"] = await page.eval("document.querySelector('#panel .first-prompt').value")
    return seen


def test_a_press_leaves_the_keys_with_who_had_them(tmp_path, request):
    """N1 and N2."""
    seen = run_pair(tmp_path, request, SCENES, presses)
    # Catches: the list's keys given to a hand that goes on typing for its session.
    assert [seen[name] for name in ("hide", "show", "files", "files back", "branch")] == ["session"] * 5, seen
    assert [seen[f"name, {name}"] for name in ("top", "line", "foot")] == [[False, "session"]] * 3, seen
    # Catches: a prompt that is cut in the middle, its rest typed at the sessions.
    assert [seen[f"prompt, {name}"] for name in SPOTS] == ["prompt"] * 4 and seen["prompt"] == "fix....", seen


async def ways_back(person, _app) -> dict:
    """N3, then N4."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await settle(0.5)
    for name in ("esc", "button", "last line"):                              # the history, three ways out
        await session_has(page); await press_head(person, ".history-ctl")
        await until(page, f"({PANEL}) === 'history'"); await settle(0.3)
        if name == "esc":
            await person.key("Escape")
        elif name == "button":
            await press_head(person, ".history-ctl")
        else:
            await click(person, "#panel .act.cancel")
        await until(page, f"({PANEL}) === ''"); await settle(0.2); seen[f"history, {name}"] = await page.eval(WHO)

    await session_has(page); await click_row(person, GUIDE); await settle(0.3); await to_list(page)
    await person.key("c"); await until(page, f"({WHO}) === 'box'", 5.0); await settle(0.2)
    await person.key("Escape"); await settle(0.2); seen["box, from the list"] = await page.eval(WHO)

    await press_head(person, ".plus"); await until(page, f"!!{NEW}", 5.0); await settle(0.6)
    await person.key("Tab", SHIFT); await person.key("ArrowDown" if (await page.eval(NEW))["open"] == "with" else "Enter")
    await settle(0.3)
    for _ in range(12):                                                      # on to «add»
        if await page.eval("document.querySelector('#panel .choice-btn.lit')?.dataset.value") == "add":
            break
        await person.key("ArrowRight"); await settle(0.03)
    await person.key("Enter"); await until(page, f"({WHO}) === 'box'", 5.0); await settle(0.3)
    await person.key("Escape"); await settle(0.2); seen["box, from New session"] = await page.eval(WHO)
    await person.key("Escape"); await person.key("Escape"); await until(page, f"({PANEL}) === ''")

    await page.viewport(683, 740); await until(page, f"!({LIST})", 5.0)      # half of a small screen
    await session_has(page); await person.key("q", CTRL); await settle(0.5)
    seen["narrow"] = [await page.eval(LIST), await page.eval(WHO)]
    await person.shot("narrow-ctrl-q")
    await click(person, "#topbar .tb-settings"); await until(page, f"({PANEL}) === 'settings'"); await settle(0.3)
    await person.key("q", CTRL); await settle(0.5)
    seen["narrow, a panel"] = [await page.eval(LIST), await page.eval(WHO), await page.eval(PANEL)]
    return seen


def test_what_closes_gives_the_keys_back(tmp_path, request):
    """N3 and N4."""
    seen = run_pair(tmp_path, request, SCENES, ways_back)
    # Catches: a history closed over a session that reads no more letters.
    assert [seen[f"history, {name}"] for name in ("esc", "button", "last line")] == ["session"] * 3, seen
    # Catches: keys given to whoever had them at the pointer's last press, however long ago.
    assert seen["box, from the list"] == "list" and seen["box, from New session"].startswith("panel choice"), seen
    # Catches: keys in a list that nobody sees.
    assert seen["narrow"] == [True, "list"] and seen["narrow, a panel"] == [True, "list", ""], seen
