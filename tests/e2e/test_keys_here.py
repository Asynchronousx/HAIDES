"""Where the keys go, in the accent (direction A, the quiet look): the selected session's row always carries its 2 px
marker in the accent with an aura of its own colour, the brand's mark of the selection; exactly one line takes the
accent where the keys are, as a multiplexer marks its active pane: the line under the tabs while the pane under them
has the keys (the session's terminal or the Shell tab's shell), the drawer's top line while its shell has them, a
field's own line while it is typed in; none in the list. Headless Chrome on the fake app, scene `whole`, the guide attached. No session is
started.

H1. The list has the keys: `#app[data-keys="list"]`, the row's marker and aura, the line `line`.
H2. The terminal has them: `term`, the line in the accent, the marker still lit.
H3. The Shell tab's shell: the line in the accent, also when the keys were asked for before
    it ran; the drawer's shell: `shell`, the line `line`, the marker lit.
H4. The new-session panel open, its prompt typed in: `panel`, the line under the tabs `line` (the prompt's box has
    the line), the marker lit.
H5. With no focus emulation and a second page brought to the front, the attribute and the lit line follow
    `document.activeElement` and stay while the page is behind (never `:focus-within`).
H6. 1440×900: the elements in the accent in the whole document, by name (`look_a_page.ACCENT`): always the top
    bar's mark, the row's marker, the three working rows' dots and the guide's running subagent in the strip; and one
    line: none in the list, the line under the tabs for the terminal, the drawer's top line for its shell, the
    prompt's box in the panel (the strip is under it then).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_keys_here.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import ACCENT, IN, LIT, SHADOW, TO_LIST, TO_TERM, guide_in_list  # the shared probes
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.shell_page import toggled                                     # the drawer opened, closed
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e


SHELL = """import('./js/store.js').then((m) => {{ const s = JSON.parse(JSON.stringify(window.__ade.state()));
  s.shell_tab.running = {running}; m.setState(s); return 1; }})"""            # the tab's shell, running or not yet


async def lit(page, keys: str) -> dict:
    """What is lit once the page says the keys are at `keys`."""
    await asyncio.sleep(0.3)                                                 # drawn
    return await until(page, f"(d => d.keys === {keys!r} && d)({LIT})", 5.0)  # as drawn there


async def checks(person, _app) -> dict:
    """H1-H6 in order; H6 last, with a second page."""
    page, seen = person.page, {}                                             # page 1; what was found
    await person.front()                                                     # in front: focus events are delivered
    await guide_in_list(person)                                              # the list has the keys
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("line", "accent", "purple")}
    seen["list"] = await lit(page, "list"); seen["count-list"] = await page.eval(ACCENT)  # H1, H6
    await page.eval(TO_TERM); await until(page, f"{IN}('#term')")            # the terminal has the keys
    seen["term"] = await lit(page, "term"); seen["count-term"] = await page.eval(ACCENT)  # H2, H6
    await command(page, "tab", {"tab": "shell"}); await page.eval(TO_TERM)    # the Shell tab, the keys into it
    await until(page, f"{IN}('#shell-tab')")                                 # there
    seen["tab"] = await lit(page, "term")                                    # H3
    await page.eval(SHELL.format(running="false")); await page.eval(TO_TERM)  # before its shell runs: the tab's words
    seen["waits"] = await page.eval("document.activeElement.className")      # they have the keys
    await page.eval(SHELL.format(running="true"))                            # the shell runs now
    seen["handed"] = await until(page, "document.activeElement.closest('#shell-tab') && document.activeElement.tagName")
    await command(page, "tab", {"tab": "session"}); await page.eval(TO_TERM)  # back
    await until(page, f"{IN}('#term')")                                      # the session's terminal
    await toggled(person, True)                                              # the drawer, its shell has the keys
    seen["drawer"] = await lit(page, "shell"); seen["count-drawer"] = await page.eval(ACCENT)  # H3, H6
    await toggled(person, False)                                             # closed: the keys back in the session
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")        # the list
    await person.key("n"); await until(page, f"{IN}('#panel')")              # the new-session panel
    seen["panel"] = await lit(page, "panel"); seen["count-panel"] = await page.eval(ACCENT)  # H4, H6
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await person.front(); await page.eval(TO_TERM); await until(page, f"{IN}('#term')")  # the terminal, in front
    seen["front"] = await lit(page, "term")                                  # H5
    other = await person.chrome.new_page("about:blank", 800, 600)            # a second page
    await other.send("Page.bringToFront"); await asyncio.sleep(1.0)          # in front: page 1 behind
    seen["behind"] = [await page.eval("document.hasFocus()"), await page.eval(LIT)]  # H5, as page 1 draws it
    await person.chrome.close_page(other)                                    # gone
    return seen                                                              # for the assertions


def test_the_accent_marks_the_selection_and_where_the_keys_go(tmp_path, request):
    """H1-H6."""
    seen = run_pair(tmp_path, request, ("whole", "shell"), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role, line, accent = seen["roles"], seen["roles"]["line"], seen["roles"]["accent"]  # the roles
    # Catches: no attribute, a marker that follows the keys instead of the selection, or the line lit for the list.
    assert seen["list"] == {"keys": "list", "line": line, "row": SHADOW}     # H1
    # Catches: the line not lit while the terminal has the keys (G7: only the cursor said it).
    assert seen["term"] == {"keys": "term", "line": accent, "row": SHADOW}   # H2
    # Catches: the Shell tab's shell left unlit, or the drawer's shell lighting the line of a pane it is not.
    assert (seen["tab"], seen["drawer"]) == ({"keys": "term", "line": accent, "row": SHADOW},
                                             {"keys": "shell", "line": line, "row": SHADOW})  # H3
    # Catches: the keys lost to the page when the shell starts under the words that had them.
    assert (seen["waits"], seen["handed"]) == ("tab-words", "TEXTAREA")      # H3, asked before the shell runs
    # Catches: the attribute left at the list while a panel has the keys.
    assert seen["panel"] == {"keys": "panel", "line": line, "row": SHADOW}   # H4
    # Catches: the line drawn from `:focus-within` (lost while the window is behind another, as tmux's pane is not).
    assert seen["front"]["line"] == accent and seen["behind"] == [False, {"keys": "term", "line": accent, "row": SHADOW}]
    # Catches: the accent spread to more parts (a second meaning), two lines lit at once, or one lit in the list.
    always = ["bar-mark", "row-dot", "row-dot", "row-dot", "row-marker"]     # H6: the mark, the selection, the work
    assert [sorted(seen[f"count-{k}"]) for k in ("list", "term", "drawer", "panel")] == [
        sorted(always + ["strip-mark"]), sorted(always + ["strip-mark", "tabs-line"]),
        sorted(always + ["strip-mark", "shell-line"]), sorted(always + ["div.new-box"])]
