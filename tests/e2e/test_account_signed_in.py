"""The accounts' list after a sign-in that ended well, in headless Chrome on the fake app with six accounts of five CLIs,
two of them signed out (scene `signed_out`, then `login_ends_well`). No CLI runs: made-up accounts answer.

The person icon, an account that is signed out, its own view, `sign in`; the login in the pane ends; the icon again: the
list says «signed out» of it no more, though its own view was not opened again, and of the other one it still does. With
an account of another CLI, and with the second one of the first CLI. Its own view, opened then, says who is signed in.
Settings, open meanwhile, says the same. A push that changes nothing about an account asks nobody.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_account_signed_in.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, RECORD, SENT, line, opened, own_view, press, shut  # the box under the icon
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import to_list                                 # the keys to the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.signed_out", "tests.fakes.clis.login_ends_well")
GUIDE = "0000000d"                                                           # a row that attaches
NAMES = {"codex": "Codex", "claude@work": "work"}              # an account of another CLI; the second of one
KIND = "(window.__ade.state().terminal || {}).kind"                          # what the pane runs
LACKS = "(window.__ade.state().sources.find((one) => one.id === %s) || {}).lacks ?? null"  # as pushed
ROWS = """[...document.querySelectorAll('.settings-account')].map((e) => e.ariaLabel)"""  # Settings' lines


async def signed_in(person, _app, id: str) -> dict:
    """The way every person takes, then the list as it opens."""
    page, seen, name, lacks = person.page, {}, NAMES[id], LACKS % json.dumps(id)
    await page.eval(RECORD); await unfolded(person, GUIDE)
    seen["before"] = (await opened(person, "row Codex"))["lines"]
    await own_view(person, name, "line sign in"); await settle(0.4)              # its own view: its CLI has answered «out»
    await press(person, "#tb-menu .tb-menu-line", "sign in"); await until(page, f"{KIND} === 'login'", 10.0)
    await until(page, "document.activeElement.classList.contains('xterm-helper-textarea')", 5.0)
    await person.key("Enter"); await until(page, f"{KIND} !== 'login'", 10.0)
    await until(page, f"{lacks} === null", 10.0); await settle(0.4)          # the backend knows
    seen["after"] = (await opened(person, "row Codex"))["lines"]; await person.shot(f"signed-in-{id.replace('@', '-')}")
    seen["asked"] = await page.eval(SENT)
    for zoom in (110, 100):                                                  # two pushes about nobody
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await settle(0.4)
    seen["quiet"] = [one for one in await page.eval(SENT) if one[0] == "account"]
    if await page.eval(f"{BOX} === null"):
        await opened(person, "row Codex")
    seen["own"] = (await own_view(person, name, "line sign out"))["lines"]       # its own view, opened again
    await person.key("Escape"); await person.key("Escape"); await shut(page)
    await to_list(page); await person.key(","); await until(page, f"{ROWS}.length > 5", 5.0); await settle(0.5)
    seen["settings"] = await page.eval(ROWS)
    return seen


@pytest.mark.parametrize("id", list(NAMES))
def test_the_list_forgets_signed_out_once_the_login_ended_well(tmp_path, request, id):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SCENES, lambda person, app: signed_in(person, app, id))
    print(json.dumps(seen, ensure_ascii=False))
    name, [other] = NAMES[id], [NAMES[one] for one in NAMES if one != id]
    assert all(any(one.startswith(f"row {who} | signed out |") for one in seen["before"]) for who in (name, other)), seen["before"]
    # Catches: an older answer of the CLI's that stands over what the backend pushed; one that goes for every account.
    assert not any(one.startswith(f"row {name} | signed out") for one in seen["after"]), seen["after"]
    assert any(one.startswith(f"row {other} | signed out") for one in seen["after"]), seen["after"]
    assert ["account", {"source": id}] in seen["asked"] and seen["quiet"] == [], (seen["asked"], seen["quiet"])
    assert "line sign out" in seen["own"] and "line sign in" not in seen["own"], seen["own"]
    name, other = [f"Claude Code, {one}" if one == "work" else one for one in (name, other)]  # there no CLI stands over it
    assert name in seen["settings"] and f"{other}, signed out" in seen["settings"], seen["settings"]
