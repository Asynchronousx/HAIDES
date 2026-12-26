"""An account that nobody named is told by its number wherever the window says whose something is, in headless Chrome on
the fake app (`unnamed_accounts`: two of Claude Code with no name, Codex, OpenCode). No coding CLI is run.

U1. The second one is «Claude Code 2» in the line over its session, to a reader of its row, over its sessions in the list
    by CLI, and in New session's own value `with`; nowhere by its folder, and nothing of it is an empty dot.
U2. The first one, which bears its CLI's name alone, and Codex, which has no other, have no number.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_account_number.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, press_box, press_line            # the panel, its lines
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command; a pause
from tests.e2e.reader_page import heard                                      # as a reader hears it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SECOND, FIRST, CODEX = "claude@work", "", "codex"                            # their ids
ROW = "window.__ade.state().rows.find((r) => (r.source || '') === %s).key"   # an account's first session
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
HEADS = "[...document.querySelectorAll('#sessions .group-line')].map((e) => e.querySelector('.group-name').textContent)"  # names
WHOSE = "(e => e ? e.title : '')(document.getElementById('whose'))"          # the line over the session


async def named(person, _app) -> dict:
    """Each place, for the three accounts."""
    page, seen = person.page, {}                                             # the page; per account
    await unfolded(person); await page.viewport(1440, 1000)
    for name, source in (("second", SECOND), ("first", FIRST), ("codex", CODEX)):
        key = await page.eval(ROW % json.dumps(source))
        assert (await command(page, "select", {"session": key}))["ok"]; await settle(0.6)
        said = (await heard(page, f"#sessions .row[data-key={json.dumps(key)}]"))[0]  # its row
        seen[name] = {"over": await page.eval(WHOSE), "row": said["name"] + " " + said.get("more", "")}
    await person.shot("account-number-row")
    await page.eval(OPEN); await settle(1.0)
    for name, source in (("second", SECOND), ("first", FIRST), ("codex", CODEX)):
        if (await page.eval(NEW))["open"] != "with":                         # a choice closes its list
            await press_line(person, "with")
        await press_box(person, "account", f"={source}"); await settle(0.4)
        seen[name]["start"] = await page.eval("document.querySelector('#panel .choice-fold[data-row=with] .choice-value').dataset.whole")
    await person.key("Escape")
    assert (await command(page, "setting", {"name": "by_cli", "value": "on"}))["ok"]
    seen["heads"] = await until(page, f"(h => h.length > 1 && h)({HEADS})", 5.0)
    await person.shot("account-number-by-cli")
    return seen


def test_an_account_with_no_name_has_its_number_wherever_it_is_said(tmp_path, request):
    """U1 and U2, one run."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.unnamed_accounts"), named)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: two accounts under one name in any of the places; a folder in a name's place.
    assert (seen["second"]["over"], seen["second"]["start"]) == ("Claude Code 2", "Claude Code 2"), seen["second"]
    assert "Claude Code 2" in seen["second"]["row"] and seen["heads"][:3] == ["Claude Code", "Claude Code 2", "Codex"], seen
    assert "claude-2" not in json.dumps(seen), seen
    # Catches: a number that tells nothing apart.
    assert (seen["first"]["over"], seen["first"]["start"]) == ("Claude Code", "Claude Code"), seen["first"]
    assert "claude code 1" not in json.dumps(seen).lower() and (seen["codex"]["over"], seen["codex"]["start"]) == (
        "Codex", "Codex"), seen
