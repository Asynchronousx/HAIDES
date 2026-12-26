"""«add a CLI or an account…» in New session's list of `with` (`js/new_added`): there and back, in headless Chrome at
1440×900 on the fake app (`one_account`: Claude Code alone, four other CLIs on the computer). The accounts are really
added to the app's list; no CLI runs, and a login is a stand-in that ends at a key.

A1. The box that is no account stands last in the list; a press on it opens the form under the person icon. New session
    stays behind it as it was.
A2. The form left by Esc: New session has the same folder, the same words and the same account; the list it was asked
    for in is open still, with the keys in it.
A3. A CLI added: the panel names it, the list closed, the words and the folder kept, and the keys are in the prompt.
A4. An account whose login runs in the pane, which closes the panel: once it has ended, New session stands there again
    with the words, the folder and that account, and ↵ starts there.
A5. A login that is left: New session again, with the words and the folder, on an account that is there.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_add.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, press, shut                         # the box under the person icon
from tests.e2e.new_session_page import (NEW, holds, press_box, press_folder, press_line, record, sent)  # the panel
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.one_account", "tests.fakes.clis.spare_signs_in")  # «spare» signs in at a key
SHOP, FOLDER, WORDS = "0000000a", "~/tools", "tidy the tools"                # a row; the folder and the words chosen
PROMPT = "document.querySelector('#panel .first-prompt').value"              # the first prompt as it stands
LOGIN = "(t => t.kind === 'login' && t.alive)(window.__ade.state().terminal)"  # a login runs in the pane
KEPT = f"p.folder === '{FOLDER}'"                                            # the folder is the one chosen


async def form(person) -> dict:
    """The list of `with` opened, its last box pressed: the form."""
    await press_line(person, "with"); await holds(person.page, "p.open === 'with'")
    await press_box(person, "account", "add")
    return await until(person.page, f"((b) => b && b.role === 'dialog' && b)({BOX})", 10.0)


async def panel(page, what: str) -> list:
    """The panel once `what` holds of it, and its prompt."""
    return [await holds(page, what, 10.0), await page.eval(PROMPT)]


async def account(person, name: str) -> None:
    """The form filled with one more account of Claude Code's, up to its login in the pane."""
    await form(person); await press(person, "#tb-menu .choice-btn", "Claude Code")
    await until(person.page, "document.activeElement.matches('#tb-menu input')", 5.0)
    await person.type(name); await person.key("Enter")
    await until(person.page, LOGIN, 15.0)
    await until(person.page, "document.activeElement.classList.contains('xterm-helper-textarea')", 5.0)


async def checks(person, _app) -> dict:
    """A1 to A5."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await record(page); await to_list(page); await person.key("n")
    await press_folder(person, FOLDER); await person.type(WORDS)
    await press_line(person, "with"); seen["list"] = (await holds(page, "p.open === 'with'"))["boxes"]
    await person.key("Escape"); seen["form"] = await form(person)            # A1
    seen["behind"] = await panel(page, KEPT); await person.shot("new-session-add-form")
    await person.key("Escape"); await shut(page); seen["left"] = await panel(page, KEPT)  # A2
    await person.key("Escape"); await form(person); await press(person, "#tb-menu .choice-btn", "Codex"); await person.key("Enter")  # A3
    await shut(page); seen["cli"] = await panel(page, "p.lines.includes('with: Codex') && p.focus")
    await person.shot("new-session-add-cli")
    await account(person, "spare"); seen["gone"] = await page.eval("document.getElementById('panel').hidden")  # A4
    await person.key("Enter"); seen["back"] = await panel(page, "p.lines.includes('with: spare') && p.go === '↵ start'")
    await person.shot("new-session-add-back"); await sent(page, "start")
    await person.key("Enter"); seen["starts"] = await sent(page, "start", wait=1.0)
    return seen                                                              # for the assertions


def test_one_more_account_is_added_from_new_session_and_back(tmp_path, request):
    """A1 to A4, one run."""
    seen = run_pair(tmp_path, request, SCENES, checks)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a computer with one account that offers no way to another one; the way before the accounts.
    assert seen["list"] == [["account", ["*Claude Code", "add a CLI or an account…"]]], seen["list"]
    # Catches: another form than the person icon's, or one that takes New session away.
    assert "clis Claude Code, *Codex, OpenCode, Antigravity, your-cli" in seen["form"]["lines"], seen["form"]
    for step in ("behind", "left"):
        panel_, words = seen[step]
        # Catches: words or a folder lost with a look at the form; an account chosen that nobody added.
        assert (panel_["lines"][:2], words) == ([f"in: {FOLDER}", "with: Claude Code"], WORDS), (step, seen[step])
    assert (panel_["open"], panel_["focus"]) == ("with", "account"), panel_   # catches: the keys left on nothing
    panel_, words = seen["cli"]
    # Catches: the CLI added and not chosen; its list left open over it, or the keys on nothing.
    assert (panel_["lines"][:2], words) == ([f"in: {FOLDER}", "with: Codex"], WORDS), seen["cli"]
    assert panel_["focus"] == "new-first-prompt" and panel_["open"] is None, panel_
    panel_, words = seen["back"]
    # Catches: a login that ends in an empty pane, its New session gone with what was typed.
    assert seen["gone"] is True and (panel_["folder"], words) == (FOLDER, WORDS), seen["back"]
    assert panel_["focus"] == "new-first-prompt" and panel_["open"] is None, panel_
    # Catches: a start on another account than the one just added.
    assert [(one["folder"], one["prompt"], one["source"]) for one in seen["starts"]] == [
        ("/home/user/tools", WORDS, "claude@spare")], seen["starts"]


async def leaves(person, _app) -> dict:
    """A5."""
    page = person.page                                                       # page 1
    await unfolded(person, SHOP); await to_list(page); await person.key("n")
    await press_folder(person, FOLDER); await person.type(WORDS)
    await account(person, "spare"); await press(person, ".term-note [role=button], .term-note .act", "cancel")
    return {"back": await panel(page, KEPT), "new": await page.eval(NEW)}


def test_a_login_that_is_left_gives_new_session_back(tmp_path, request):
    """A5."""
    seen = run_pair(tmp_path, request, SCENES, leaves)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    panel_, words = seen["back"]
    # Catches: New session gone with the login that was left; one that stands on an account that went.
    assert (panel_["folder"], words) == (FOLDER, WORDS) and "with: spare" not in seen["new"]["lines"], seen
