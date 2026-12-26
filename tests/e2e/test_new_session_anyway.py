"""New session on an account whose CLI says that nobody is signed in and works all the same, by a key of the person's own
(`js/panel_new`, `start anyway`); in headless Chrome on the fake app, every command recorded.

K1. At the end of the line under the box stands `start anyway`, drawn as `esc close` is. On an account
    that is signed in there is none.
K2. Tab reaches it from the prompt, after the start, and ↑ or Shift+Tab goes back; ↵ on it starts the session there,
    with no login before it.
K3. From then on the account is as any other: `↵ start`, its models, no «signed out» in the list of `with` or in the accounts' list.
K4. Its own view in the accounts' menu says «Used without a sign-in.»; `sign in` there takes that back: once the login
    was left the account is signed out again, and the start has both controls again.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_anyway.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import opened, own_view, press as press_in, shut    # the box under the person icon
from tests.e2e.cdp import SHIFT                                              # the modifier's bit
from tests.e2e.new_session_page import NEW, holds, press_box, press_line, record, sent  # the panel as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENE, SHOP = ("whole", "tests.fakes.clis.codex_out"), "0000000a"            # Codex is signed out; a row to stand on
ACTS = """[...document.querySelectorAll('#panel .panel-new .act')].filter((e) => e.offsetParent)
  .map((e) => [e.textContent, getComputedStyle(e).color])"""                 # the buttons a person sees, with their ink
LACKS = "(window.__ade.state().sources.find((one) => one.id === 'codex').lacks || '')"  # as pushed
KIND = "window.__ade.state().terminal.kind"                                  # what the pane runs
ASKED = ("start", "account-login")                                           # what may go out here


async def on(person, account: str, go: str) -> dict:
    """New session with this account chosen: the panel as drawn, once its start reads `go`."""
    page = person.page
    await to_list(page); await person.key("n"); await until(page, f"!!{NEW}", 5.0)
    await settle(1.0)                                                        # what is known of the folder has come
    if (await page.eval(NEW))["open"] != "with":                             # folded
        await press_line(person, "with")
    await press_box(person, "account", f"={account}")
    return await holds(page, f"p.go === {json.dumps(go)}")


async def checks(person, _app) -> dict:
    """K1 to K4."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await record(page)
    await on(person, "opencode", "↵ start"); seen["in"] = await page.eval(ACTS); await person.key("Escape")
    seen["out"] = [await on(person, "codex", "↵ sign in"), await page.eval(ACTS)]  # K1
    await person.shot("start-anyway-01-panel")
    await page.eval("document.querySelector('#panel .first-prompt').focus()"); await person.type("tidy the tools")
    seen["tabs"] = 0                                                         # K2
    while seen["tabs"] < 6 and "anyway" not in await page.eval("document.activeElement.className"):
        await person.key("Tab"); seen["tabs"] += 1
    walk = []                                                                # where the keys are after each
    for key, bits in (("Tab", SHIFT), ("Tab", 0), ("ArrowUp", 0), ("ArrowDown", 0), ("ArrowDown", 0)):
        await person.key(key, bits); walk.append((await page.eval(NEW))["focus"])
    seen["walk"] = walk
    await person.key("Enter"); await until(page, f"{LACKS} === ''", 10.0)
    seen["started"] = await sent(page, *ASKED, wait=1.5)
    seen["then"] = [await on(person, "codex", "↵ start"), await page.eval(ACTS)]  # K3
    await holds(page, "p.lines.some((one) => one.startsWith('model'))"); await person.key("Escape")
    seen["list"] = (await opened(person, "row Codex | your own key"))["lines"]  # answered
    seen["own"] = (await own_view(person, "Codex", "line sign in"))["lines"]    # K4
    await person.shot("start-anyway-02-account")
    await press_in(person, "#tb-menu .tb-menu-line", "sign in"); await shut(page)
    await until(page, f"{KIND} === 'login'", 10.0)
    await until(page, "document.activeElement.classList.contains('xterm-helper-textarea')", 5.0)
    await person.key("Enter"); await until(page, f"{LACKS} === 'login'", 10.0)
    seen["back"] = [await on(person, "codex", "↵ sign in"), await page.eval(ACTS)]
    return seen                                                              # for the assertions


def test_a_start_with_a_key_of_the_person_s_own_and_no_sign_in(tmp_path, request):
    """K1 to K4, one run."""
    seen = run_pair(tmp_path, request, SCENE, checks)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    words = lambda acts: [text for text, _ in acts]                          # what they read
    # Catches: a control offered where nothing is wrong; none where it is the only way; one drawn as the panel's own act.
    assert words(seen["in"]) == ["esc close", "↵ start"], seen["in"]
    panel, acts = seen["out"]
    assert words(acts) == ["esc close", "↵ sign in", "start anyway"] and acts[0][1] == acts[2][1] != acts[1][1], acts
    assert panel["said"] == "Codex is not signed in: its own login opens first, then the session starts", panel
    # Catches: a control that only the pointer reaches; a login all the same; another account, or a prompt, lost.
    assert 0 < seen["tabs"] < 6 and len(seen["started"]) == 1, seen["started"]
    assert seen["walk"] == ["act start", "act anyway", "act start", "act anyway", "act anyway"], seen["walk"]
    name, args = seen["started"][0]
    assert name == "start" and (args["source"], args["unsigned"], args["prompt"]) == ("codex", True, "tidy the tools"), args
    # Catches: a word asked for again at the next session.
    assert words(seen["then"][1]) == ["esc close", "↵ start"] and "row Codex | your own key | add | …" in seen["list"], seen["then"]
    # Catches: nothing that says how it stands; a word that no sign-in takes back.
    assert "line sign in" in seen["own"] and seen["own"][-1].startswith("note Used without a sign-in. Sign in opens Codex's own "
                                                                         "login in the pane."), seen["own"]
    assert words(seen["back"][1]) == ["esc close", "↵ sign in", "start anyway"], seen["back"]
