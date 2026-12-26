"""The palette `haides` on screen («Ink and teal flame», the first start's), in headless Chrome at 1440×900 on the fake
app with the scene `whole` (nothing stored: a first start). Every press is a real one; no session is started.

E1. The pushed palette is `haides`; the page's roles as drawn (ground, accent, orange, dim); the terminal's ground and
    cursor; the settings panel lists «Haides», «Haides-light», «Dark», «Light», Haides chosen with its note.
E2. A press on «Dark» applies it (the ground of Monokai) and it is kept after a reload.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_haides_palette.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_settings import TEXTS, click                             # shown texts; a real click
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CHOSEN = ("(e => e && [e.querySelector('.settings-name').innerText, e.querySelector('.settings-sub').innerText])"
          "(document.querySelector('.settings-themes .chosen'))")            # the chosen row's name and note


async def roles(page) -> dict:
    """The four roles the check reads, as the page draws them."""
    return {name: await page.eval(f"{ROLE}({name!r})") for name in ("ground", "accent", "orange", "dim")}


async def checks(person, _app) -> dict:
    """A first start's palette, the theme list, then «Dark» pressed and a reload."""
    page, seen = person.page, {}                                             # the page; what was read
    await unfolded(person)                                                   # the manager at 1440×900
    seen["palette"] = await page.eval("window.__ade.state().settings.values.palette")  # as pushed
    seen["roles"] = await roles(page)                                        # as drawn
    seen["ansi"] = await page.eval("(a => [a.background, a.cursor])(window.__ade.state().settings.ansi)")
    await click(person, ".tb-settings")                                    # the key menu's button
    await unfold(person, "Theme")                                            # the palettes, closed at opening
    seen["rows"] = await until(page, TEXTS.format(".settings-themes .settings-name"))  # the palettes listed
    seen["chosen"] = await page.eval(CHOSEN)                                 # Haides, its note
    await person.shot("haides-01-first-start-settings")
    await click(person, ".settings-themes .settings-row", "Dark\n")          # a press on «Dark»
    seen["dark"] = await until(page, f"(g => g === 'rgb(39, 40, 34)' && g)({ROLE}('ground'))", 10.0)  # applied
    href = await page.eval("location.href")                                  # under the secret
    again = await person.chrome.new_page(href, 1440, 900)                    # a reload, in a page of its own
    assert await person.wait_ready(page=again)                               # booted
    seen["reloaded"] = [await again.eval(f"{ROLE}('ground')"), await again.eval("window.__ade.state().settings."
                                                                                "values.palette")]
    return seen                                                              # for the assertions


def test_haides_is_the_first_starts_palette_and_dark_stays_chosen(tmp_path, request):
    """E1, E2: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches (E1): a first start on another palette, the accent missing, or the terminal on another ground.
    assert seen["palette"] == "haides"
    assert seen["roles"] == {"ground": "rgb(32, 40, 42)", "accent": "rgb(16, 184, 184)",
                             "orange": "rgb(255, 143, 63)", "dim": "rgb(151, 162, 162)"}
    assert seen["ansi"] == ["#20282a", "#10b8b8"]
    # Catches (E1): the identity's palette missing from the list, not first, not chosen, or without its note.
    assert seen["rows"] == ["Haides", "Haides-light", "Dark", "Light"] and seen["chosen"] == ["Haides", "Ink and teal flame"]
    # Catches (E2): a press that applies nothing, or a choice not kept by the backend.
    assert seen["dark"] == "rgb(39, 40, 34)" and seen["reloaded"] == ["rgb(39, 40, 34)", "dark"]
