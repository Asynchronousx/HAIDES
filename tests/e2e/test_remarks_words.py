"""The words and the shown tab, on the fake app with the scene `whole` in headless
Chrome. The settings panel, with the import open, names no product (`VS Code`, `GNOME`) and nothing of
a setting that is gone, «Outside keys». The shown tab: its word in the text's colour and bold, no bar, the pane with
no outline, on Session and on Diff. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_remarks_words.py [--shots DIR]
"""

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.settings_page import into_view, unfold                       # folding rows; a row in view
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
TAB = ("(() => { const t = document.querySelector('.tab.shown .tab-text'), p = document.getElementById('pane'); "
       "const probe = document.createElement('div'); probe.style.color = 'var(--pane-line)'; p.append(probe); "
       "const line = getComputedStyle(probe).color; probe.remove(); const cs = getComputedStyle(t); "
       "return {color: cs.color, line, weight: cs.fontWeight, border: getComputedStyle(p).borderTopWidth, "
       "bar: getComputedStyle(t.parentElement).boxShadow, text: t.innerText}; })()")  # the shown tab, as drawn


async def settings_words(person, seen: dict) -> None:
    """The settings panel with the import open: its words."""
    page = person.page                                                       # the page
    await click(person, ".tb-settings")                                    # the key menu's button
    await until(page, "document.querySelectorAll('.settings-themes .settings-row').length === 4")  # the palettes
    await unfold(person, "Theme", "More")                                    # the palettes; the import
    await into_view(page, ".settings-box-more .settings-import")             # in the panel's view
    await click(person, ".settings-box-more .settings-import")               # `Import a palette…`
    seen["imports"] = await until(page, "(() => { const t = document.querySelector('.settings-imports').innerText; "
                                        "return t.includes('Profile 1') && t; })()")  # the profiles came
    seen["panel"] = await page.eval("document.getElementById('panel').innerText")  # every word of the panel
    seen["hints"] = await page.eval("[...document.querySelectorAll('.settings-imports .settings-btn')]"
                                    ".map((b) => [b.innerText, b.title])")   # the two buttons and their hints
    seen["note-dark"] = await page.eval("[...document.querySelectorAll('.settings-themes .settings-row')].find((r) => "
                                        "r.querySelector('.settings-name').innerText === 'Dark').querySelector('.settings-sub').innerText")
    await person.shot("remarks-words-01-settings")
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('panel').hidden")


async def shown_tab(person, seen: dict) -> None:
    """The shown tab, on Session, then on Diff."""
    page = person.page                                                       # the page
    seen["session"] = await until(page, TAB)                                 # Session shown
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                  # the Diff tab
    seen["diff"] = await until(page, "(s => s.text.startsWith('Diff') && "
                              "!document.getAnimations().some((a) => a instanceof CSSTransition) && s)" f"({TAB})")  # its colour there
    await person.shot("remarks-words-02-diff-tab")
    seen["text"] = await page.eval("(() => { const d = document.createElement('div'); d.style.color = 'var(--text)'; "
                                   "document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    await page.eval(COMMAND.format("tab", '{tab: "session"}'))               # back
async def words_checks(person, app) -> dict:
    """The checks in the order a person meets them."""
    seen = {}                                                                # what was found
    await unfolded(person, "0000000d")                                       # the guide's row: a Diff tab
    await settings_words(person, seen)                                       # the settings' words
    await shown_tab(person, seen)                                            # the shown tab
    return seen                                                              # for the assertions


def test_no_product_names_and_the_shown_tab(tmp_path, request):
    """No product names, no setting that is gone, the shown tab, on the page."""
    seen = run_pair(tmp_path, request, ("whole",), words_checks)             # one run
    # Catches: a product's name on screen (`VS Code`, `GNOME`), or the old switch.
    for word in ("VS Code", "GNOME", "Outside keys"):                        # none of them
        assert word not in seen["panel"], word
    assert seen["imports"].startswith("From your terminal's colour profiles, one click each: Profile 1")
    assert "Or a file: a palette, or an editor's colour theme (JSON)." in seen["imports"]
    assert seen["hints"] == [["palette file", "a palette in this app's own format"],
                             ["theme file", "a colour theme in JSON with a `colors` section; comments allowed"]]
    assert seen["note-dark"] == "Monokai"                                    # the built-in's note
    # Catches: the shown tab in a colour, with an outline round its pane, or with a bar (colour says one thing).
    for tab in ("session", "diff"):                                          # each tab
        shown = seen[tab]                                                    # as drawn
        assert (shown["color"], shown["weight"], shown["border"]) == (seen["text"], "700", "0px"), (tab, shown)
        assert shown["bar"] == "none", (tab, shown)                          # no bar
