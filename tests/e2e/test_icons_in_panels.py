"""Every icon and CLI's sign that stands beside words in a panel or a menu is on the middle of those words' capitals, at
most half a pixel off, in a font with as much room over its letters as under them and in one that stands higher, at two
sizes (js/head_caps): New session with each of its lines open, Settings, the history, Help, the accounts, one account's
view, the form that adds one, a session's pages, the lens and the menu of the three dots; and the lines of the session
that leads the others: the box under its sign, the lens' «Leading», its row in Help. In headless Chrome on the fake
app with accounts of five CLIs. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_icons_in_panels.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.capitals_page import HIDDEN, PANEL, dots, menus, off, panels, pressed  # what is opened and measured
from tests.e2e.lead_page import LEAD, ROWS, leads, menu, tells              # the session that leads the others
from tests.e2e.lead_page import SCENES as LEADING                           # the scenes with one that can
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.five_accounts", "tests.fakes.clis.stopping")  # five CLIs, sessions that can hide
GUIDE = "0000000d"                                                           # the session with seven pages
FONTS = ("Hack Nerd Font Mono", "Liberation Mono")                           # the app's own; one that stands higher
WANTED = {"new", "new with", "settings", "history", "help", "accounts", "account", "account form", "pages", "lens"}


@pytest.mark.parametrize("percent", (100, 140))
def test_icons_stand_on_the_words_beside_them_in_every_panel_and_menu(tmp_path, request, percent):
    """One zoom, two fonts, every panel and menu."""
    async def checks(person, _app) -> dict:
        page, seen = person.page, {}
        await unfolded(person, GUIDE); await page.viewport(1440, 900)
        for key in HIDDEN:                                                   # rows for the history
            assert (await command(page, "hide", {"session": key}))["ok"]
        await command(page, "zoom", {"percent": percent})
        for family in FONTS:
            await command(page, "font", {"family": family}); await settle(0.8)
            shot = lambda name, at=family.split()[0].lower(): person.shot(f"capitals-{at}-{percent}-{name.replace(' ', '-')}")
            seen[family] = {**await panels(person, shot), **await menus(person, shot), **await dots(person, shot)}
            await command(page, "widths", {"bar": 360})                      # the bar as before
        return seen
    seen = run_pair(tmp_path, request, SCENES, checks)
    print("MEASURED", percent, json.dumps(seen, ensure_ascii=False))         # every value, before any is judged
    for family, views in seen.items():
        assert WANTED <= {name for name, icons in views.items() if icons}, (family, sorted(views))  # each was drawn
        # Catches: icons left on the line's own middle, 1.75 px under the words in Liberation Mono at 140 %.
        far = [(name, *one) for name, icons in views.items() for one in icons if one[3] is not None and abs(one[3]) > 0.5]
        assert not far, (family, percent, far)


@pytest.mark.parametrize("percent", (100, 140))
def test_the_lines_of_the_session_that_leads_too(tmp_path, request, percent):
    """The box under its sign, the lens' «Leading», the legend's row in Help: one zoom, two fonts."""
    tmp = tmp_path / "app"; tmp.mkdir()                                      # what the scene is told of the orders

    async def checks(person, _app) -> dict:
        page, seen = person.page, {}
        await unfolded(person); await page.viewport(1440, 900)
        await until(page, "window.__ade.state().rows.length > 9", 15.0); one = await page.eval(ROWS)
        await command(page, "zoom", {"percent": percent}); await leads(page, one["lead"])
        tells(tmp, orders=17, given={one["next"]: "working", one["led"][0]: "asks_you", one["led"][1]: "read"})
        await until(page, f"({LEAD} || {{}}).orders === 17", 10.0)
        for family in FONTS:
            await command(page, "font", {"family": family}); await settle(0.8); mine = seen[family] = {}
            await menu(page); mine["lead"] = await off(page, ".popup-menu")
            await person.shot(f"capitals-lead-{family.split()[0].lower()}-{percent}")
            await person.key("Escape"); await settle(0.2)
            await page.eval(PANEL.format("help")); await until(page, "!!document.querySelector('.help-lead')")
            mine["help"] = await off(page, "#panel .help-legend"); await person.key("Escape"); await settle(0.2)
            await pressed(page, "#sessions .filter-ctl"); await settle(0.5)
            mine["lens"] = await off(page, "#sessions .filter-folder"); await person.key("Escape"); await settle(0.2)
        return seen
    seen = run_pair(tmp_path, request, LEADING, checks, tmp)
    print("MEASURED", percent, json.dumps(seen, ensure_ascii=False))         # every value, before any is judged
    for family, views in seen.items():
        # Catches: the lead's icon drawn on another line than its words, or not there at all; its menu is words alone.
        assert "lead" in str(views["lens"]) and "lead" in str(views["help"]) and not views["lead"], (family, views)
        far = [(name, *one) for name, icons in views.items() for one in icons if one[3] is not None and abs(one[3]) > 0.5]
        assert not far, (family, percent, far)
