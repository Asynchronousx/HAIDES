"""New session's folder line on the machine's own system: the app from source, started as its window starts it over a
made-up Claude Code, its page in the machine's own Chrome without a window, a home of the check's own on the real disk.
For the lab's machines (macOS, Windows); on the first system it runs as well, with `ADE_TEST_BROWSER` naming a Chrome.

    python -m pytest -q -s tests/native/lab_folder_line.py
"""
import asyncio                                                               # the app's process
import json                                                                  # every value, printed
import os                                                                    # which browser
import sys                                                                   # which system; this interpreter
from pathlib import Path                                                     # folders

from tests.desktop_rig import child_env, own_folders                         # the check's own folders
from tests.e2e.cdp import BROWSER_VARIABLE                                   # which Chrome
from tests.e2e.new_session_page import holds, press_line                    # New session as it is drawn
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.person import AutoPerson                                      # who does it
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_window import until                                      # a page condition
from tests.native.world import PROFILES, claude                              # the made-up program, for every system

ROOT = Path(__file__).resolve().parents[2]                                   # the repository
CHROME = {"darwin": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
          "win32": r"C:\Program Files\Google\Chrome\Application\chrome.exe"}  # where each keeps it
THIRD = sys.platform == "win32"                                              # drives, and `\` between names
EMPTIED = "document.querySelector('.other-folder').select()"                # Ctrl+A marks nothing on macOS
ROWS = "[...document.querySelectorAll('.folder-names .folder-name:not(.cut):not([data-home])')].map((e) => e.dataset.name)"
OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
LOOK = """(() => { const q = (s) => document.querySelector(s), f = q('.other-folder');
  return { holds: f.value, dim: q('.folder-said').dataset.line || '', keys: document.activeElement.className,
    list: !!f.offsetParent, runs: q('.choice-fold[data-row=in] .choice-value').dataset.whole,
    error: q('.new-words').textContent }; })()"""                            # New session as it is drawn


async def typed(person, text: str) -> "tuple[dict, list[str]]":
    """`text` typed in the emptied field: as drawn, with the rows under it."""
    await click(person, ".other-folder")                                     # the keys
    await person.page.eval(EMPTIED); await person.key("Backspace")           # emptied
    await person.type(text); await settle(1.2)                               # read from the real disk
    return await person.page.eval(LOOK), await person.page.eval(ROWS)


async def used(person, seen: dict) -> None:
    """A first start: the keys, the list, the ways out; then a session, whose folder a name behind `~/` finds. Into
    `seen`, step by step, as drawn."""
    page = person.page                                                       # the page
    assert await person.wait_ready()                                         # drawn
    await page.eval(OPEN_NEW)                                                # `+`
    await until(page, "!!document.querySelector('.panel-new .choice-fold')"); await settle(1.5)  # drawn, the home read
    seen["opened"] = [await page.eval(LOOK), await page.eval(ROWS)]          # no folder is known: the home's stand there
    await person.shot("folder-line-opened")                                  # as this system draws it
    await person.key("Enter"); await settle(1.0)                             # on the empty field
    seen["enter"] = await page.eval(LOOK)                                    # why nothing happens
    for text in ("gpu", "/", *(("C:\\", "C:\\Us", "~\\gpu", "\\\\made-up") if THIRD else ("/Us", "C:"))):
        seen[text] = await typed(person, text)                               # each from the beginning
    seen["work"] = await typed(person, "work\\gpu-bench" if THIRD else "work/gpu-bench")  # a folder further down
    await person.key("Enter")                                                # taken
    await holds(page, "p.open === null && p.focus === 'new-first-prompt'")   # the keys are in the prompt
    await person.key("Enter")                                                # started there
    await until(page, "document.getElementById('panel').hidden", 40.0)       # in the pane
    await until(page, "window.__ade.state().panels.folders.length > 0", 40.0)  # listed, its folder among the open ones
    seen["started"] = await page.eval("window.__ade.state().rows.map((r) => r.cwd)")  # where
    await page.eval(OPEN_NEW); await settle(1.5)                             # again: its folder is chosen
    seen["again"] = await page.eval(LOOK)
    await press_line(person, "in"); await settle(1.0)                        # its list
    for text in ("gpu", "~/gpu"): seen[f"{text}, used"] = await typed(person, text)  # the used one; the home's too
    await person.shot("folder-line-used")


async def run(app_env: dict, pictures: Path, profile: Path, seen: dict) -> None:
    """The app as its window starts it, a person at its page; both end after."""
    pipe = asyncio.subprocess.PIPE                                           # as the window holds it
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "ade", "--shell", cwd=ROOT, env=app_env,
                                               stdin=pipe, stdout=pipe, stderr=pipe)
    try:
        line = (await asyncio.wait_for(app.stdout.readline(), 40)).decode()  # its first line
        assert line.startswith("ADDRESS "), (line, await app.stderr.read())  # served, or why not
        person = AutoPerson(line.split(" ", 1)[1].strip(), pictures, profile)  # at that address
        try:
            await person.start()                                             # the machine's Chrome
            await used(person, seen)
        finally:
            await person.stop()                                              # it ends
    finally:
        app.stdin.close()                                                    # the window closes: the app ends by itself
        await asyncio.wait_for(app.communicate(), 40)                        # its sessions with it


def test_the_folder_line_begins_in_this_system_s_home(tmp_path, monkeypatch):
    own = own_folders(monkeypatch, tmp_path); monkeypatch.undo()             # the app's folders; not the browser's
    home = tmp_path / "home"; tools = home / ".local" / "bin"                # a person's; where their program is
    for name in ("Documents", "gpu-old", "work/gpu-bench", ".hidden"):       # their folders
        (home / name).mkdir(parents=True)
    claude(tools)                                                            # the made-up one
    if sys.platform == "darwin":                                             # an app there gets the login shell's PATH
        for name in PROFILES: (home / name).write_text(f'export PATH="{tools}:$PATH"\n', encoding="utf-8")  # said to it
    env = child_env(own)                                                     # nothing of this process but two
    env["PATH"] = os.pathsep.join((str(tools), env["PATH"]))                 # found first
    if sys.platform in CHROME: monkeypatch.setenv(BROWSER_VARIABLE, CHROME[sys.platform])  # the machine's own
    pictures = ROOT / "out" / "pictures" if (ROOT / "out").is_dir() else tmp_path / "pictures"  # kept by the lab
    seen = {}                                                                # step → as drawn
    try:
        asyncio.run(run(env, pictures, tmp_path / "profile", seen))          # one run
    finally:
        print(json.dumps(seen, ensure_ascii=False, indent=1))                # every value, before any is judged
    begun = {"holds": "", "keys": "other-folder", "list": True, "runs": "which folder?", "error": ""}  # as it begins
    homes = ["Documents", "gpu-old", *(["Library"] if sys.platform == "darwin" else []), "work"]  # no hidden one
    assert seen["opened"] == [{**begun, "dim": seen["opened"][0]["dim"]}, homes]  # the home's folders at once
    assert seen["enter"] == {**begun, "dim": "choose a folder first"}        # said, and nothing started
    assert (seen["gpu"][0]["holds"], seen["gpu"][0]["dim"]) == ("gpu", "~/gpu-old")  # the home's own
    if THIRD:                                                                # drives and shares
        assert seen["C:\\"][0]["holds"] == "C:\\" and "Users" in seen["C:\\"][1]  # the drive's folders
        assert (seen["C:\\Us"][0]["holds"], seen["C:\\Us"][0]["dim"]) == ("C:\\Us", "C:/Users")
        assert (seen["~\\gpu"][0]["holds"], seen["~\\gpu"][0]["dim"]) == ("~\\gpu", "~/gpu-old")  # by hand
        assert seen["\\\\made-up"][0]["holds"] == "\\\\made-up" and seen["/"][0]["holds"] == "/"
    else:                                                                    # the root
        assert seen["/"][0]["holds"] == "/" and {"usr", "tmp"} <= {name.lower() for name in seen["/"][1]}
        assert seen["C:"][0]["dim"] == "no folder matches"                   # a name like any other there
    assert [Path(p).resolve() for p in seen["started"]] == [(home / "work" / "gpu-bench").resolve()]  # one, there
    assert (seen["again"]["keys"], seen["again"]["runs"]) == ("first-prompt", "~/work/gpu-bench")  # its folder chosen
    assert seen["gpu, used"][1] == ["~/work/gpu-bench"]                      # a bare name: where sessions run first
    assert seen["~/gpu, used"][1] == ["~/gpu-old", "~/work/gpu-bench"]       # both, wherever they are
