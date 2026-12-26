"""The Files rows' menu, its entries and its acts (the person: «the right click on the file tab with the canonical open
file directory, open file, ctrl+click on the file to open the folder directly»), in headless Chrome at 1440×900 on the
fake app with the scenes `files`, `files_sub` and `files_menu`. A right press on a row opens the menu of its kind, its
entries in their fixed order by their exact labels; each entry acts (`REVEALED` and `OPENED` with the right absolute
path, the clipboard's text for both copies and the line that says so, «Open» shows the file); Ctrl+click and
Meta+click show a row in the file manager, a folder without folding; a row of a session started in a sub-folder is
shown by its path in the checkout. No folder is shown and no file opened (the fakes keep the paths).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_files_menu.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, META                                         # the modifier bits
from tests.e2e.files_menu_page import (CHECKOUT, FILE, FILE_MENU, FOLDER_MENU, GHOST_MENU, MENU, PAGE_MENU, SAID, act,
                                       click, esc, press, ready, row, run, told, unfold)  # the shared means
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.files_menu import INNER, SPACED                      # the scene's two entries

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GHOST = "billing/config/legacy.py"                                           # deleted: on no disk
LOADER = "billing/config/loader.py"                                          # a file two folders deep
ALONE = """(k => ({hidden: k.hidden, said: k.hasAttribute('data-said'), drawn: getComputedStyle(k).display,
  words: k.querySelector('.said').textContent}))(document.getElementById('keymenu'))"""  # the line drawn alone


async def kinds(person) -> dict:
    """The menu of each kind of row, read and closed by Esc."""
    seen = {}                                                                # path → entries
    for path in ("README.md", "billing", "leak", GHOST, INNER, SPACED, LOADER):  # a file, a folder, a link out,
        seen[path] = await press(person, path)                               # a ghost, a link in, spaces, deep
        await esc(person)                                                    # closed
    return seen


async def acts(person, app) -> dict:
    """Each entry once, on the kind it belongs to."""
    seen = {}                                                                # what each act did
    seen["reveal_spaced"] = await act(person, app, SPACED, "Show in the file manager")
    seen["default_spaced"] = await act(person, app, SPACED, "Open with the default program")
    seen["default_inner"] = await act(person, app, INNER, "Open with the default program")
    seen["reveal_inner"] = await act(person, app, INNER, "Show in the file manager")
    seen["reveal_folder"] = await act(person, app, "billing", "Show in the file manager")
    seen["reveal_leak"] = await act(person, app, "leak", "Show in the file manager")
    seen["copy"] = await act(person, app, LOADER, "Copy path")
    seen["copy_relative"] = await act(person, app, LOADER, "Copy relative path")
    seen["clipboard"] = await person.page.eval("navigator.clipboard.readText()")  # what it holds after both
    seen["open"] = await act(person, app, "README.md", "Open")
    seen["open"]["file"] = await until(person.page, f"{FILE} === 'README.md' && {FILE}", 5)  # once shown
    return seen


async def ctrl_clicks(person, app) -> dict:
    """Ctrl+click on a file and on a folder, Meta+click on a file, Ctrl+click on a ghost row."""
    page, seen = person.page, {}                                             # the page; what was found
    await command(page, "close-file")                                        # no file shown
    await click(person, "pyproject.toml", CTRL)                              # a file
    seen["file"] = {"lines": await told(app), "shown": await page.eval(FILE)}
    await click(person, "docs", CTRL)                                        # a folder
    await asyncio.sleep(0.4)                                                 # a fold or `ls` would have come
    seen["folder"] = {"lines": await told(app), "listed": await page.eval(
        "'docs' in window.__ade.state().panels.files.listings")}           # never listed: not unfolded
    await click(person, "Makefile", META)                                    # Meta, as Ctrl
    seen["meta"] = {"lines": await told(app), "shown": await page.eval(FILE)}
    await click(person, GHOST, CTRL)                                         # not on disk
    seen["ghost"] = {"said": await until(page, SAID, 5), "lines": await told(app)}
    return seen


async def alone_line(person, app) -> dict:
    """With the key menu hidden by its setting, a copy's words are drawn alone on the line (K0.3)."""
    page = person.page                                                       # page 1
    await command(page, "setting", {"name": "quick_commands", "value": "asked"})  # the person's setting
    await until(page, "window.__ade.state().settings.values.quick_commands === 'asked'")
    await act(person, app, "README.md", "Copy relative path")                # a copy
    seen = await page.eval(ALONE)                                            # the line, drawn alone
    await command(page, "setting", {"name": "quick_commands", "value": "always"})   # back
    return seen


async def sub_folder(person, app) -> dict:
    """Row 00000003, started in `billing`: its folder row shown and copied by its path in the checkout."""
    await click_row(person, "00000003")                                      # its tree is `billing`'s
    await until(person.page, f"!!document.querySelector({json.dumps(row('config'))})", 15)  # drawn
    return {"reveal": await act(person, app, "config", "Show in the file manager"),
            "relative": await act(person, app, "config", "Copy relative path"),
            "absolute": await act(person, app, "config", "Copy path")}


async def checks(person, app) -> dict:
    """Every value read once, then judged."""
    await ready(person)                                                      # row 00000002, its tree
    await unfold(person, "billing", "billing/config")                        # a ghost and a deep file drawn
    seen = {"kinds": await kinds(person)}                                    # the entries by kind
    await person.shot("files-menu-01-file")
    seen["acts"] = await acts(person, app)                                   # each act
    seen["ctrl"] = await ctrl_clicks(person, app)                            # the modifier clicks
    seen["alone"] = await alone_line(person, app)                            # the message line alone
    seen["sub"] = await sub_folder(person, app)                              # X1: the checkout's path
    seen["menu_after"] = await person.page.eval(MENU)                        # nothing left open
    return seen


def test_the_menu_of_each_kind_and_each_act(tmp_path, request):
    """Every value read once, then judged."""
    seen = run(tmp_path, request, checks)                                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    k, a, c = seen["kinds"], seen["acts"], seen["ctrl"]                      # by part
    # Catches: an entry missing, added, dimmed into the list, reordered or worded otherwise for a kind.
    assert [k["README.md"], k[INNER], k[SPACED]] == [PAGE_MENU] * 3 and k[LOADER] == FILE_MENU  # one line more: a page
    assert [k["billing"], k["leak"]] == [FOLDER_MENU] * 2 and k[GHOST] == GHOST_MENU
    # Catches: a path cut at a space, a link followed by the file manager, a link not followed by the opener.
    assert a["reveal_spaced"]["lines"] == [f"REVEALED {CHECKOUT}/{SPACED}"] and a["reveal_spaced"]["said"] == ""
    assert a["default_spaced"]["lines"] == [f"OPENED {CHECKOUT}/{SPACED}"] and a["default_spaced"]["said"] == ""
    assert a["default_inner"]["lines"] == [f"OPENED {CHECKOUT}/README.md"]
    assert a["reveal_inner"]["lines"] == [f"REVEALED {CHECKOUT}/{INNER}"]
    assert a["reveal_folder"]["lines"] == [f"REVEALED {CHECKOUT}/billing"]
    assert a["reveal_leak"]["lines"] == [f"REVEALED {CHECKOUT}/leak"]       # the link as itself
    # Catches: a copy of the wrong path, a copy not said, or a write refused in the suite's Chrome (K0.2, a click).
    assert a["copy"]["writes"] == [f"{CHECKOUT}/{LOADER}"] and a["copy"]["said"] == "path copied"
    assert a["copy_relative"]["writes"] == [LOADER] and a["copy_relative"]["said"] == "relative path copied"
    assert a["clipboard"] == LOADER                                          # what the clipboard holds
    # Catches: «Open» doing anything but a plain click's act; a menu left open after a choice.
    assert a["open"]["file"] == "README.md" and a["open"]["lines"] == [] and a["open"]["menu"] is None
    # Catches: Ctrl+click opening the file or folding the folder; Meta ignored; a ghost's refusal lost.
    assert c["file"] == {"lines": [f"REVEALED {CHECKOUT}/pyproject.toml"], "shown": None}
    assert c["folder"] == {"lines": [f"REVEALED {CHECKOUT}/docs"], "listed": False}
    assert c["meta"] == {"lines": [f"REVEALED {CHECKOUT}/Makefile"], "shown": None}
    assert c["ghost"] == {"said": f"not shown: {GHOST}: No such file or directory", "lines": []}
    # Catches: a copy said in silence while the person's setting hides the key menu.
    assert seen["alone"] == {"hidden": True, "said": True, "drawn": "grid", "words": "relative path copied"}
    # Catches: a sub-folder session's path joined to its folder twice (`billing/billing/config`).
    s = seen["sub"]                                                          # row 00000003
    assert s["reveal"]["lines"] == [f"REVEALED {CHECKOUT}/billing/config"]
    assert s["relative"]["writes"] == ["config"] and s["absolute"]["writes"] == [f"{CHECKOUT}/billing/config"]
    assert seen["menu_after"] is None                                        # nothing left open
