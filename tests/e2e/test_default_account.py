"""The default account, in headless Chrome at 1440×900 on the fake app with six accounts of five CLIs.

D1. Under the person icon an account's own view has «make it the default» as its first act; pressed, one command, the act
    says «no longer the default» in the same place, and the list says `default`, dim, on that account's line alone. In
    Settings its line says it too.
D2. New session opens with it chosen in the folder of another account's session, and while the list shows another account
    alone; what the person presses there counts for that start; opened again, it is the default one.
D3. By the keys: the act is the first one lit, and Esc after `rename` leaves the keys at `rename`. Taken back, no line
    says it and New session is as before.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_default_account.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.accounts_page import BOX, RECORD, SENT, line, opened, own_view, shut  # the box
from tests.e2e.accounts_page import holds as box_holds                       # the box, once it says something
from tests.e2e.new_session_page import NEW, holds, press_box, press_line     # New session as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a rest
from tests.e2e.sessions_menu_page import to_list                             # the keys to the list
from tests.e2e.test_settings_accounts import panel                           # Settings, its accounts in view
from tests.e2e.test_window import until                                      # a condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FIVE, GUIDE = "tests.fakes.clis.five_accounts", "0000000d"                   # the scene; a session of the usual account
MAKE, LEAVE = "make it the default", "no longer the default"                 # the act, both ways
CHOSEN = "((p.boxes.find((b) => b[0] === 'account') || [, []])[1].find((w) => w.startsWith('*')) || '')"  # on «With»


async def begins(person) -> str:
    """New session opened, its account's line open: the account chosen; the panel is left open."""
    await to_list(person.page); await person.key("n"); await until(person.page, f"!!{NEW}", 5.0)
    await settle(0.6)                                                        # every answer is there: it opens lines itself
    if (await holds(person.page, "p.lines.length > 0"))["open"] != "with":
        await press_line(person, "with")
    await holds(person.page, CHOSEN)
    return await person.page.eval(f"((p) => {CHOSEN})({NEW})")


async def closed(person) -> None:
    """New session closed."""
    if (await person.page.eval(NEW))["open"]: await person.key("Escape"); await settle(0.2)  # its list first
    await person.key("Escape"); await until(person.page, f"!{NEW}", 5.0)


async def chosen(person, _app) -> dict:
    """D1 to D3."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.eval(RECORD)
    seen["before"] = await begins(person); await closed(person)
    await opened(person, "row Codex"); await page.eval(SENT)
    seen["view"] = (await own_view(person, "Codex", "head unknown"))["lines"]
    seen["made"] = (await line(person, MAKE, f"line {LEAVE}"))["lines"]
    seen["sent"] = [one for one in await page.eval(SENT) if one[0] == "account-default"]
    await person.shot("default-01-view")
    seen["list"] = (await line(person, "Codex", "row Codex"))["lines"]; await person.shot("default-02-list")
    await person.key("Escape"); await shut(page)
    seen["settings"] = [one[:2] for one in (await panel(person))["lines"]]; await person.shot("default-03-settings")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden", 5.0)
    seen["new"] = await begins(person); await person.shot("default-04-new")
    await press_box(person, "account", "=claude@work"); await settle(0.4)
    seen["picked"] = " ".join((await page.eval(NEW))["lines"][:2]); await closed(person)  # its list closed
    seen["again"] = await begins(person); await closed(person)
    assert (await command(page, "filter-source", {"source": "claude@work"}))["ok"]
    seen["narrowed"] = await begins(person); await closed(person)
    assert (await command(page, "filter-source", {}))["ok"]
    await opened(person, "row Codex")
    for key in ("ArrowDown",) * 4 + ("ArrowRight", "ArrowRight", "Enter"): await person.key(key)
    await box_holds(page, "head unknown"); seen["lit"] = [(await page.eval(BOX))["lit"]]
    await person.key("ArrowDown"); await person.key("Enter"); await box_holds(page, "name [")
    await person.key("Escape"); await box_holds(page, "line rename"); seen["lit"].append((await page.eval(BOX))["lit"])
    await person.key("ArrowUp"); await person.key("Enter"); await box_holds(page, f"line {MAKE}")
    seen["lit"].append((await page.eval(BOX))["lit"])
    await person.key("Escape"); seen["none"] = (await box_holds(page, "row Codex"))["lines"]
    await person.key("Escape"); await shut(page)
    seen["after"] = await begins(person)
    return seen


def test_one_account_is_the_default_until_it_is_taken_back(tmp_path, request):
    """D1 to D3, one run."""
    seen = run_pair(tmp_path, request, ("whole", FIVE), chosen)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    says = [one for one in seen["list"] if "| default" in one]
    # Catches: an act that is not the first, is sent twice or for another account, or leaves its place.
    assert seen["view"].index(f"line {MAKE}") == seen["made"].index(f"line {LEAVE}") == 3, seen["view"]
    assert seen["sent"] == [["account-default", {"source": "codex", "on": True}]], seen["sent"]
    # Catches: a default that nothing shows, or that two lines say.
    assert says == ["row Codex | default | add | …"] and [one[0] for one in seen["settings"] if one[1] == "default"] == ["Codex"], seen
    # Catches: a folder, or a list narrowed to one account, that goes before it; a pick that does not count, or stays.
    assert "personal" in seen["before"] and "codex" in seen["new"].lower() and "work" in seen["picked"], seen
    assert seen["again"] == seen["narrowed"] == seen["new"], seen
    # Catches: keys that lose their place after a name is left, or a default that cannot be taken back.
    assert seen["lit"] == [[LEAVE], ["rename"], [MAKE]], seen["lit"]
    assert not any("default" in one for one in seen["none"]) and seen["after"] == seen["before"], seen
