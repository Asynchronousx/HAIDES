"""The settings panel's browser checks, on the fake app with the scene `settings` (four families, the
fixture's terminal profiles, three files offered for import), in headless Chrome at 1440×900: each palette applied
at once (the root's variables change), an import from a file and from a profile, the font, the size, the corners
(`--radius` on every box), all kept after a reload; the keys switch's row says what the backend answers; Esc closes.
No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_settings.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import os                                                                    # the app's environment
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.settings_page import click, into_view, unfold                 # real presses; a row in view
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
VAR = "getComputedStyle(document.documentElement).getPropertyValue({!r}).trim()"  # a root variable as set
TEXTS = "[...document.querySelectorAll({!r})].filter((e) => e.offsetParent).map((e) => e.innerText.trim())"


async def scene_app(*scenes: str, tmp: "Path | None" = None) -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app --scene …` and read the address it prints; with `tmp`, the app's own folder is
    made there (what a scene's stand-in records is read from it)."""
    args = [arg for scene in scenes for arg in ("--scene", scene)]           # in the order given
    env = None if tmp is None else {**os.environ, "TMPDIR": str(tmp)}        # this process's own, or its folder's place
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO), env=env,
                                               stdout=asyncio.subprocess.PIPE)  # the scenes' fakes
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def root(page) -> dict:
    """The root's variables the checks read, as set now."""
    names = ("--ground", "--text", "--font", "--size", "--radius")           # palette, font, size, corner
    return {name: await page.eval(VAR.format(name)) for name in names}       # each as the page holds it


async def palettes(person, seen: dict) -> None:
    """Open the panel from the key menu; click each built-in palette and read the root after each."""
    page = person.page                                                       # page 1
    await click(person, ".tb-settings")                                    # the key menu's button
    await unfold(person, "Theme", "Font")                                    # their lists, closed at opening
    seen["rows"] = await until(page, TEXTS.format(".settings-themes .settings-name"))  # the palettes listed
    seen["title"] = await page.eval("document.getElementById('pane-title').innerText")  # over the panel
    seen["fonts"] = await until(page, TEXTS.format(".settings-fonts .settings-row"))  # the families listed
    await person.shot("settings-01-opened")
    for name, ground in (("dark", "#272822"), ("light", "#fafafa"), ("dark", "#272822")):  # each in turn
        await click(person, ".settings-themes .settings-row", f"{name.capitalize()}\n")  # by its row, as drawn
        seen[f"ground-{name}"] = await until(page, f"({VAR.format('--ground')} === {ground!r}) && "
                                                   f"{VAR.format('--ground')}")  # applied at once
        seen[f"chosen-{name}"] = await page.eval("document.querySelector('.settings-themes .chosen .settings-name')"
                                                 ".innerText")              # the chosen row inverse
    await person.shot("settings-02-palettes-applied")


async def imports(person, seen: dict) -> None:
    """Open the import; a palette file by its path, then a terminal profile by one click; both listed, not applied;
    the file's palette chosen after (a light one: the kind changes and the panel says so)."""
    page = person.page                                                       # page 1
    await unfold(person, "More")                                             # the import is inside «More»
    await into_view(page, ".settings-box-more .settings-import")             # in the panel's view
    await click(person, ".settings-box-more .settings-import")               # `Import a palette…`
    seen["profiles"] = await until(page, TEXTS.format(".settings-pick"))     # the profiles, one click each
    await into_view(page, ".settings-path .settings-input")                  # in the panel's view
    await click(person, ".settings-path .settings-input")                    # the path's field
    await person.type("/home/user/themes/made-up-dawn.json")                 # a palette file the scene offers
    await click(person, ".settings-path .settings-btn", "palette file")      # its kind
    seen["answer"] = await until(page, "(() => { const a = document.querySelector('.settings-answer').innerText; "
                                       "return a.startsWith('imported') && a; })()")  # the backend's answer
    seen["listed"] = await until(page, f"(() => {{ const r = {TEXTS.format('.settings-themes .settings-name')}; "
                                       "return r.includes('Made-up dawn') && r; })()")  # listed now (as drawn)
    seen["ground-after-import"] = await page.eval(VAR.format("--ground"))    # not applied
    await into_view(page, ".settings-pick", "Profile 1")                     # in the panel's view
    await click(person, ".settings-pick", "Profile 1")                       # one click
    seen["profile"] = await until(page, f"(() => {{ const r = {TEXTS.format('.settings-themes .settings-name')}; "
                                        "return r.includes('Profile 1') && r; })()")  # listed
    await into_view(page, ".settings-themes .settings-row", "Made-up dawn\nimported")  # in the panel's view
    await click(person, ".settings-themes .settings-row", "Made-up dawn\nimported")  # chosen
    seen["ground-dawn"] = await until(page, f"({VAR.format('--ground')} === '#f6f4ee') && {VAR.format('--ground')}")
    seen["kind-note"] = await until(page, "document.querySelector('.settings-kind').innerText")  # restarts needed
    seen["scheme"] = await page.eval("getComputedStyle(document.documentElement).colorScheme")  # the page's own parts
    await person.shot("settings-03-imported-and-applied")


async def font_size_corners(person, seen: dict) -> None:
    """A family by a click; the size one up; the corners round; then the keys switch's row; Esc closes."""
    page = person.page                                                       # page 1
    await into_view(page, ".settings-fonts .settings-row", "Source Code Pro")  # in the panel's view
    await click(person, ".settings-fonts .settings-row", "Source Code Pro")  # drawn in itself
    seen["font"] = await until(page, f"({VAR.format('--font')}).includes('Source Code Pro') && {VAR.format('--font')}")
    await into_view(page, "[aria-label='Larger text']")                      # in the panel's view
    await click(person, "[aria-label='Larger text']")                        # `+`
    seen["size"] = await until(page, f"({VAR.format('--size')} === '14px') && document.querySelector('.settings-size')"
                                     ".innerText")                           # the variable and the value shown
    await into_view(page, ".settings-line .settings-btn", "round")           # inside «More», in view
    await click(person, ".settings-line .settings-btn", "round")             # rounded
    seen["radius"] = await until(page, f"({VAR.format('--radius')} === '6px') && "
                                       "getComputedStyle(document.getElementById('pane')).borderTopLeftRadius")
    await person.shot("settings-04-font-size-corners")
    await person.key("Escape")                                               # `esc close`
    seen["closed"] = await until(page, "document.getElementById('panel').hidden && "
                                       "!document.getElementById('pane').classList.contains('panel-open')")


async def settings_checks(person) -> dict:
    """The panel's checks in the order a person meets them, then a reload: what was seen, as plain values."""
    seen, page = {}, person.page                                             # what was found; page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({name: 'unfold', args: {}})}).then((r) => r.json())")  # the key menu shown
    await until(page, "!document.getElementById('keymenu').hidden")          # unfolded
    await palettes(person, seen)                                             # the built-in palettes
    await imports(person, seen)                                              # a file and a profile
    await font_size_corners(person, seen)                                    # the rest, then Esc
    href = await page.eval("location.href")                                  # under the secret
    again = await person.chrome.new_page(href, 1440, 900)                    # a reload, in a page of its own
    assert await person.wait_ready(page=again)                               # booted
    seen["reloaded"] = await root(again)                                     # what the backend kept and pushed
    return seen                                                              # for the assertions


def test_the_settings_panel(tmp_path, request):
    """Each palette applied at once, an import, the font, the size, the corners, kept after a reload."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app("settings")                               # the scene's fakes
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await settings_checks(person)                             # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    assert seen["rows"] == ["Haides", "Haides-light", "Dark", "Light"] and seen["title"] == "Settings"  # the first letter raised
    assert seen["fonts"] == ["Adwaita Mono", "Hack Nerd Font Mono", "MesloLGS Nerd Font Mono", "Source Code Pro"]
    for name, ground in (("dark", "#272822"), ("light", "#fafafa"), ("dark", "#272822")):  # each palette
        assert (seen[f"ground-{name}"], seen[f"chosen-{name}"]) == (ground, name.capitalize())  # applied, chosen
    assert seen["profiles"][:2] == ["Profile 1", "Profile 3"]                # the fixture's list, in its order
    assert seen["answer"] == "imported «made-up dawn»: choose it above to apply it"  # never applied by itself
    assert seen["listed"] == ["Haides", "Haides-light", "Dark", "Light", "Made-up dawn"] and seen["ground-after-import"] == "#272822"
    assert seen["profile"] == ["Haides", "Haides-light", "Dark", "Light", "Made-up dawn", "Profile 1"]  # one click, listed
    assert seen["ground-dawn"] == "#f6f4ee" and seen["scheme"] == "light"    # the light palette applied
    assert seen["kind-note"] == "sessions started before this change keep their dark theme until they are restarted"
    assert seen["font"] == '"Source Code Pro", monospace' and seen["size"] == "14 px"  # family and size
    assert seen["radius"] == "6px"                                           # every box takes --radius
    assert seen["closed"] is True                                            # Esc closed the panel
    assert seen["reloaded"] == {"--ground": "#f6f4ee", "--text": "#26221c", "--font": '"Source Code Pro", monospace',
                                "--size": "14px", "--radius": "6px"}         # kept: the backend pushed them again
